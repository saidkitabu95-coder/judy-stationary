from .cart import FREE_SHIPPING_THRESHOLD, Cart
from .models import Category


def shop_context(request):
    cart = Cart(request)
    return {
        'nav_categories': Category.objects.all()[:6],
        'cart_count': len(cart),
        'cart_subtotal': cart.subtotal,
        'free_shipping_threshold': FREE_SHIPPING_THRESHOLD,
    }
