from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .cart import Cart
from .forms import (
    CheckoutForm,
    ContactForm,
    NewsletterForm,
    ReviewForm,
    SignupForm,
    StyledLoginForm,
)
from .models import (
    Category,
    NewsletterSubscriber,
    Order,
    OrderItem,
    Product,
)


def _is_ajax(request):
    return request.headers.get('x-requested-with') == 'XMLHttpRequest'


def home(request):
    categories = Category.objects.annotate(product_count=Count('products', filter=Q(products__is_active=True)))
    bestsellers = (
        Product.objects.select_related('category')
        .filter(is_active=True, is_bestseller=True)
        .order_by('-is_featured', '-created_at')[:4]
    )
    new_arrivals = (
        Product.objects.select_related('category')
        .filter(is_active=True, is_new=True)
        .order_by('-created_at')[:4]
    )
    featured_product = (
        Product.objects.select_related('category')
        .filter(is_active=True, is_featured=True)
        .first()
    )
    context = {
        'categories': categories,
        'bestsellers': bestsellers,
        'new_arrivals': new_arrivals,
        'featured_product': featured_product,
        'newsletter_form': NewsletterForm(),
    }
    return render(request, 'shop/home.html', context)


def product_list(request):
    products = (
        Product.objects.select_related('category')
        .annotate(avg_rating=Avg('reviews__rating'), review_count=Count('reviews'))
        .filter(is_active=True)
    )
    categories = Category.objects.annotate(
        product_count=Count('products', filter=Q(products__is_active=True))
    )

    active_category = None
    category_slug = request.GET.get('category', '').strip()
    if category_slug:
        active_category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=active_category)

    query = request.GET.get('q', '').strip()
    if query:
        products = products.filter(
            Q(name__icontains=query)
            | Q(subtitle__icontains=query)
            | Q(description__icontains=query)
            | Q(paper_spec__icontains=query)
            | Q(category__name__icontains=query)
            | Q(sku__icontains=query)
        )

    tag = request.GET.get('tag', '').strip()
    if tag == 'new':
        products = products.filter(is_new=True)
    elif tag == 'bestseller':
        products = products.filter(is_bestseller=True)
    elif tag == 'sale':
        products = products.filter(compare_at_price__isnull=False)

    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    if min_price:
        try:
            products = products.filter(price__gte=float(min_price))
        except ValueError:
            pass
    if max_price:
        try:
            products = products.filter(price__lte=float(max_price))
        except ValueError:
            pass

    sort = request.GET.get('sort', 'featured').strip()
    sort_map = {
        'featured': ('-is_featured', '-is_bestseller', '-created_at'),
        'price_asc': ('price', 'name'),
        'price_desc': ('-price', 'name'),
        'newest': ('-created_at',),
        'name': ('name',),
    }
    products = products.order_by(*sort_map.get(sort, sort_map['featured']))

    paginator = Paginator(products, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'products': page_obj.object_list,
        'total_count': paginator.count,
        'categories': categories,
        'active_category': active_category,
        'query': query,
        'tag': tag,
        'sort': sort,
        'min_price': min_price,
        'max_price': max_price,
    }
    return render(request, 'shop/product_list.html', context)


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category'),
        slug=slug,
        is_active=True,
    )
    reviews = product.reviews.all()
    review_form = ReviewForm()

    if request.method == 'POST' and request.POST.get('action') == 'review':
        review_form = ReviewForm(request.POST)
        if review_form.is_valid():
            review = review_form.save(commit=False)
            review.product = product
            review.save()
            messages.success(request, 'Thank you! Your note has been published.')
            return redirect('shop:product_detail', slug=product.slug)

    related_products = (
        Product.objects.select_related('category')
        .filter(is_active=True, category=product.category)
        .exclude(pk=product.pk)[:4]
    )
    if len(related_products) < 4:
        extra = (
            Product.objects.select_related('category')
            .filter(is_active=True)
            .exclude(pk=product.pk)
            .exclude(pk__in=[p.pk for p in related_products])[: 4 - len(related_products)]
        )
        related_products = list(related_products) + list(extra)

    rating_avg = reviews.aggregate(avg=Avg('rating'))['avg'] or 0

    context = {
        'product': product,
        'reviews': reviews,
        'review_count': reviews.count(),
        'rating_avg': round(rating_avg, 1),
        'review_form': review_form,
        'related_products': related_products,
    }
    return render(request, 'shop/product_detail.html', context)


def cart_detail(request):
    cart = Cart(request)
    items = list(cart)
    suggestions = (
        Product.objects.select_related('category')
        .filter(is_active=True, stock__gt=0)
        .exclude(id__in=[item['product'].id for item in items])
        .order_by('-is_bestseller', 'price')[:4]
    )
    context = {
        'cart_items': items,
        'cart': cart,
        'suggestions': suggestions,
    }
    return render(request, 'shop/cart.html', context)


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    cart = Cart(request)
    try:
        quantity = max(1, int(request.POST.get('quantity', 1)))
    except (TypeError, ValueError):
        quantity = 1

    if product.stock <= 0:
        msg = f'"{product.name}" is currently out of stock.'
        if _is_ajax(request):
            return JsonResponse({'ok': False, 'message': msg, 'cart_count': len(cart)}, status=400)
        messages.warning(request, msg)
        return redirect(request.META.get('HTTP_REFERER') or product.get_absolute_url())

    added_qty = cart.add(product, quantity=quantity)
    msg = f'Added {product.name} to your bag.'

    if _is_ajax(request):
        return JsonResponse({
            'ok': True,
            'message': msg,
            'item_qty': added_qty,
            'cart_count': len(cart),
            'cart_subtotal': str(cart.subtotal),
        })

    messages.success(request, msg)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or 'shop:cart_detail'
    return redirect(next_url)


@require_POST
def cart_update(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    cart = Cart(request)
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        quantity = 1

    if quantity <= 0:
        cart.remove(product.id)
        messages.info(request, f'Removed {product.name} from your bag.')
    else:
        actual = cart.add(product, quantity=quantity, override=True)
        if actual < quantity:
            messages.info(request, f'Adjusted {product.name} to available stock ({actual}).')
        else:
            messages.success(request, f'Updated quantity for {product.name}.')
    return redirect('shop:cart_detail')


@require_POST
def cart_remove(request, product_id):
    cart = Cart(request)
    cart.remove(product_id)
    messages.info(request, 'Item removed from your bag.')
    return redirect('shop:cart_detail')


@require_POST
def cart_clear(request):
    cart = Cart(request)
    cart.clear()
    messages.info(request, 'Your shopping bag has been cleared.')
    return redirect('shop:cart_detail')


def checkout(request):
    cart = Cart(request)
    items = list(cart)
    if not items:
        messages.info(request, 'Your shopping bag is empty. Add a few treasures first.')
        return redirect('shop:product_list')

    initial = {}
    if request.user.is_authenticated:
        initial = {
            'full_name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
        }

    form = CheckoutForm(request.POST or None, initial=initial)

    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            order = form.save(commit=False)
            if request.user.is_authenticated:
                order.user = request.user
            order.subtotal = cart.subtotal
            order.shipping_cost = cart.shipping_cost
            order.total = cart.total
            order.status = 'confirmed'
            order.save()

            for item in items:
                product = Product.objects.select_for_update().get(pk=item['product'].pk)
                if product.stock < item['quantity']:
                    messages.error(
                        request,
                        f'Sorry, only {product.stock} left of "{product.name}". Please review your bag.',
                    )
                    transaction.set_rollback(True)
                    return redirect('shop:cart_detail')

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.name,
                    sku=product.sku,
                    unit_price=product.price,
                    quantity=item['quantity'],
                    line_total=product.price * item['quantity'],
                )
                product.stock -= item['quantity']
                product.save(update_fields=['stock'])

        allowed = request.session.get('recent_orders', [])
        allowed.append(order.order_number)
        request.session['recent_orders'] = allowed[-10:]
        cart.clear()
        messages.success(request, f'Thank you! Order {order.order_number} is confirmed.')
        return redirect('shop:order_confirmation', order_number=order.order_number)

    context = {
        'form': form,
        'cart_items': items,
        'cart': cart,
    }
    return render(request, 'shop/checkout.html', context)


def order_confirmation(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product'),
        order_number=order_number.upper(),
    )
    allowed_orders = request.session.get('recent_orders', [])
    is_owner = request.user.is_authenticated and (order.user == request.user or request.user.is_staff)
    if not is_owner and order.order_number not in allowed_orders:
        messages.info(request, 'Please verify your email address to view this order.')
        return redirect('shop:order_track')

    return render(request, 'shop/order_confirmation.html', {'order': order})


def order_track(request):
    order = None
    searched = False
    order_number = request.GET.get('order_number', '').strip().upper()
    email = request.GET.get('email', '').strip().lower()

    if order_number or email:
        searched = True
        if order_number and email:
            order = (
                Order.objects.prefetch_related('items')
                .filter(order_number=order_number, email__iexact=email)
                .first()
            )
            if order:
                allowed = request.session.get('recent_orders', [])
                if order.order_number not in allowed:
                    allowed.append(order.order_number)
                    request.session['recent_orders'] = allowed[-10:]

    return render(
        request,
        'shop/order_track.html',
        {
            'order': order,
            'searched': searched,
            'order_number': order_number,
            'email': email,
        },
    )


def about(request):
    return render(request, 'shop/about.html')


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Your note arrived safely! Our studio replies within 1 business day.')
        return redirect('shop:contact')
    return render(request, 'shop/contact.html', {'form': form})


@require_POST
def newsletter_subscribe(request):
    form = NewsletterForm(request.POST)
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or 'shop:home'
    if form.is_valid():
        email = form.cleaned_data['email'].lower()
        _, created = NewsletterSubscriber.objects.get_or_create(email=email)
        if created:
            messages.success(request, 'Welcome to the Judy Stationery letter club!')
        else:
            messages.info(request, "You're already on our studio dispatch list.")
    else:
        messages.warning(request, 'Please enter a valid email address.')
    return redirect(next_url)


def register_view(request):
    if request.user.is_authenticated:
        return redirect('shop:account')
    form = SignupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Welcome to Judy Stationery, {user.first_name or user.username}!')
        return redirect('shop:account')
    return render(request, 'shop/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('shop:account')
    form = StyledLoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.get_user()
        login(request, user)
        messages.success(request, f'Welcome back, {user.first_name or user.username}.')
        next_url = request.GET.get('next') or request.POST.get('next') or 'shop:account'
        return redirect(next_url)
    return render(request, 'shop/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('shop:home')


@login_required
def account_view(request):
    orders = (
        Order.objects.filter(Q(user=request.user) | Q(email__iexact=request.user.email))
        .prefetch_related('items')
        .distinct()
    )
    return render(request, 'shop/account.html', {'orders': orders})
