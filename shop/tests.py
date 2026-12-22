from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, NewsletterSubscriber, Order, Product, Review


class JudyStationeryShopTests(TestCase):
    def setUp(self):
        self.notebooks = Category.objects.create(
            name='Notebooks',
            slug='notebooks',
            description='Clothbound journals.',
        )
        self.pens = Category.objects.create(
            name='Pens & Ink',
            slug='pens-ink',
            description='Brass pens and inks.',
        )
        self.journal = Product.objects.create(
            category=self.notebooks,
            name='Terracotta Linen Journal',
            slug='terracotta-linen-journal',
            subtitle='Lay-flat A5 hardcover notebook',
            description='Archival 120 gsm cream paper.',
            paper_spec='120 gsm ivory',
            sku='JS-NB-001',
            price=Decimal('65000.00'),
            compare_at_price=Decimal('80000.00'),
            stock=10,
            is_featured=True,
            is_bestseller=True,
        )
        self.pen = Product.objects.create(
            category=self.pens,
            name='Brushed Brass Fountain Pen',
            slug='brushed-brass-fountain-pen',
            subtitle='Weighted solid brass pen',
            description='Fine steel nib with converter.',
            paper_spec='Fine 0.5mm nib',
            sku='JS-PN-001',
            price=Decimal('135000.00'),
            stock=5,
            is_new=True,
        )

    def test_homepage_and_catalog_render(self):
        resp = self.client.get(reverse('shop:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Judy')
        self.assertContains(resp, 'Zanzibar')
        self.assertContains(resp, 'TSh 65,000')
        self.assertContains(resp, 'Terracotta Linen Journal')

        resp = self.client.get(reverse('shop:product_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Brushed Brass Fountain Pen')

        resp = self.client.get(reverse('shop:product_list'), {'category': 'notebooks'})
        self.assertContains(resp, 'Terracotta Linen Journal')
        self.assertNotContains(resp, 'Brushed Brass Fountain Pen')

        resp = self.client.get(reverse('shop:product_list'), {'q': 'brass'})
        self.assertContains(resp, 'Brushed Brass Fountain Pen')
        self.assertNotContains(resp, 'Terracotta Linen Journal')

    def test_cart_ajax_and_shipping_math(self):
        resp = self.client.post(
            reverse('shop:cart_add', args=[self.journal.id]),
            {'quantity': 1},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['cart_count'], 1)
        self.assertEqual(resp.json()['cart_subtotal'], '65000.00')

        # Under TSh 120,000 threshold => TSh 8,000 delivery
        cart_resp = self.client.get(reverse('shop:cart_detail'))
        self.assertContains(cart_resp, 'TSh 8,000')

        # Add 1 more journal (TSh 130,000 total => free delivery)
        self.client.post(reverse('shop:cart_update', args=[self.journal.id]), {'quantity': 2})
        cart_resp = self.client.get(reverse('shop:cart_detail'))
        self.assertContains(cart_resp, 'unlocked free delivery')

    def test_checkout_creates_order_and_decrements_stock(self):
        self.client.post(reverse('shop:cart_add', args=[self.pen.id]), {'quantity': 2})
        resp = self.client.post(
            reverse('shop:checkout'),
            {
                'full_name': 'Amina Hassan',
                'email': 'amina@example.co.tz',
                'phone': '+255 777 123 456',
                'address': 'Kenyatta Road, Stone Town',
                'city': 'Zanzibar City',
                'postal_code': '71101',
                'country': 'Tanzania',
                'payment_method': 'mobile_money',
                'notes': 'Deliver near Shangani post office!',
            },
        )
        order = Order.objects.get()
        self.assertEqual(order.total, Decimal('270000.00'))
        self.assertEqual(order.shipping_cost, Decimal('0.00'))
        self.assertEqual(order.items.count(), 1)
        self.pen.refresh_from_db()
        self.assertEqual(self.pen.stock, 3)
        self.assertRedirects(resp, reverse('shop:order_confirmation', args=[order.order_number]))

        # Guest tracking works
        track_resp = self.client.get(
            reverse('shop:order_track'),
            {'order_number': order.order_number, 'email': 'amina@example.co.tz'},
        )
        self.assertContains(track_resp, order.order_number)

    def test_review_and_newsletter_and_contact(self):
        resp = self.client.post(
            reverse('shop:product_detail', args=[self.journal.slug]),
            {
                'action': 'review',
                'author_name': 'Elena',
                'rating': 5,
                'comment': 'Beautiful paper!',
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Review.objects.count(), 1)

        self.client.post(reverse('shop:newsletter_subscribe'), {'email': 'reader@example.com'})
        self.assertTrue(NewsletterSubscriber.objects.filter(email='reader@example.com').exists())

        resp = self.client.post(
            reverse('shop:contact'),
            {
                'name': 'Sam',
                'email': 'sam@example.com',
                'subject': 'Hello',
                'message': 'Love your journals.',
            },
        )
        self.assertRedirects(resp, reverse('shop:contact'))

    def test_account_pages(self):
        user = User.objects.create_user(username='judyfan', email='fan@example.com', password='strongpassword123')
        self.client.force_login(user)
        resp = self.client.get(reverse('shop:account'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'judyfan')
