from decimal import Decimal

from .models import Product

CART_SESSION_KEY = 'judy_cart'
FREE_SHIPPING_THRESHOLD = Decimal('120000.00')
FLAT_SHIPPING_RATE = Decimal('8000.00')


class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(CART_SESSION_KEY)
        if cart is None:
            cart = {}
            self.session[CART_SESSION_KEY] = cart
        self.cart = cart

    def save(self):
        self.session[CART_SESSION_KEY] = self.cart
        self.session.modified = True

    def add(self, product, quantity=1, override=False):
        pid = str(product.id)
        qty = max(1, int(quantity))
        if pid not in self.cart:
            self.cart[pid] = {'quantity': 0}

        if override:
            new_qty = qty
        else:
            new_qty = self.cart[pid]['quantity'] + qty

        max_stock = max(0, product.stock)
        if max_stock == 0:
            self.cart.pop(pid, None)
            self.save()
            return 0

        self.cart[pid]['quantity'] = min(new_qty, max_stock)
        self.save()
        return self.cart[pid]['quantity']

    def remove(self, product_id):
        pid = str(product_id)
        if pid in self.cart:
            del self.cart[pid]
            self.save()

    def clear(self):
        self.session[CART_SESSION_KEY] = {}
        self.session.modified = True

    def _products_map(self):
        ids = [int(pid) for pid in self.cart.keys() if pid.isdigit()]
        if not ids:
            return {}
        return {
            p.id: p
            for p in Product.objects.select_related('category').filter(id__in=ids, is_active=True)
        }

    def __iter__(self):
        products_map = self._products_map()
        stale_keys = []
        for pid, data in list(self.cart.items()):
            product = products_map.get(int(pid)) if pid.isdigit() else None
            if not product or product.stock <= 0:
                stale_keys.append(pid)
                continue
            qty = min(int(data.get('quantity', 1)), product.stock)
            if qty != data.get('quantity'):
                self.cart[pid]['quantity'] = qty
                self.session.modified = True
            line_total = product.price * qty
            yield {
                'product': product,
                'quantity': qty,
                'unit_price': product.price,
                'line_total': line_total,
            }
        for key in stale_keys:
            self.cart.pop(key, None)
            self.session.modified = True

    def __len__(self):
        products_map = self._products_map()
        total = 0
        for pid, data in self.cart.items():
            product = products_map.get(int(pid)) if pid.isdigit() else None
            if product and product.stock > 0:
                total += min(int(data.get('quantity', 0)), product.stock)
        return total

    @property
    def subtotal(self):
        return sum((item['line_total'] for item in self), Decimal('0.00'))

    @property
    def shipping_cost(self):
        sub = self.subtotal
        if sub == Decimal('0.00') or sub >= FREE_SHIPPING_THRESHOLD:
            return Decimal('0.00')
        return FLAT_SHIPPING_RATE

    @property
    def free_shipping_remaining(self):
        remaining = FREE_SHIPPING_THRESHOLD - self.subtotal
        return remaining if remaining > Decimal('0.00') else Decimal('0.00')

    @property
    def free_shipping_progress(self):
        if FREE_SHIPPING_THRESHOLD <= 0:
            return 100
        pct = int(min(100, round((self.subtotal / FREE_SHIPPING_THRESHOLD) * 100)))
        return pct

    @property
    def total(self):
        return self.subtotal + self.shipping_cost
