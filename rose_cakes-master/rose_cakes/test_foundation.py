from datetime import timedelta
from unittest.mock import patch
import os
import runpy
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Cake, CakeVariant, Order, SiteSettings
from .cart_service import quote


class FoundationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user('owner')
        cls.other = User.objects.create_user('other')
        cls.staff = User.objects.create_user('staff', is_staff=True)
        cls.cake = Cake.objects.create(name='Test cake', description='Synthetic', price='100.00')
        cls.variant = CakeVariant.objects.create(cake=cls.cake, sku='FOUNDATION', weight='1.00', price='100.00')
        cls.order = Order.objects.create(customer_name='Test', customer_email='test@example.com', user=cls.owner, total_amount='100.00')

    def test_policy_pages(self):
        self.assertContains(self.client.get(reverse('terms_conditions')), 'Pickup only')
        self.assertContains(self.client.get(reverse('privacy_policy')), 'We do not sell your details')
        for name in ('privacy_policy', 'terms_conditions'):
            self.assertNotContains(self.client.get(reverse(name)), 'pending owner approval')

    def test_invalid_filters(self):
        for name in ('catalog', 'search', 'search_results', 'search_suggestions'):
            for value in ('abc', '-1', '1.5', '9' * 80):
                with self.subTest(name=name, value=value):
                    self.assertEqual(self.client.get(reverse(name), {'category': value, 'q': 'cake'}).status_code, 400)

    def test_valid_filters(self):
        for name in ('catalog', 'search', 'search_results', 'search_suggestions'):
            self.assertEqual(self.client.get(reverse(name), {'category': '1', 'q': 'cake'}).status_code, 200)

    def test_login_redirect(self):
        response = self.client.get(reverse('order_history'))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith('/login/?next='))

    def test_private_orders(self):
        url = reverse('order_confirmation', args=[self.order.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 200)

    @patch('rose_cakes.views.notify_admin_new_order')
    def test_guest_access(self, notify):
        self.client.post(reverse('add_to_cart', args=[self.cake.pk]), self.cart_data())
        response = self.client.post(reverse('checkout'), {'name': 'Guest', 'email': 'guest@example.com', 'whatsapp_number': '9847012345', 'pincode': '682001', 'pickup_date': (timezone.localdate() + timedelta(days=3)).isoformat()})
        self.assertEqual(response.status_code, 302)
        self.assertIn('/order-confirmation/', response.url)
        self.assertEqual(self.client.get(response.url).status_code, 200)
        self.assertEqual(Client().get(response.url).status_code, 404)

    def test_post_and_csrf_required(self):
        urls = [reverse(name, args=[self.cake.pk]) for name in ('add_to_cart', 'buy_now', 'remove_from_cart')]
        urls += [reverse('logout'), reverse('apply_coupon')]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)
                self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)

    def test_post_cart_logout(self):
        self.client.post(reverse('add_to_cart', args=[self.cake.pk]), self.cart_data())
        key = next(iter(self.client.session['cart_v2']))
        self.assertEqual(self.client.session['cart_v2'][key]['quantity'], 1)
        self.client.post(reverse('remove_cart_item', args=[key]))
        self.assertEqual(self.client.session['cart_v2'], {})
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse('homepage')), 'action="/logout/"')
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_csrf_form_submission(self):
        client = Client(enforce_csrf_checks=True)
        client.get(reverse('cake_detail', args=[self.cake.pk]))
        response = client.post(reverse('add_to_cart', args=[self.cake.pk]), {**self.cart_data(), 'csrfmiddlewaretoken': client.cookies['csrftoken'].value})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(next(iter(client.session['cart_v2'].values()))['quantity'], 1)

    def cart_data(self):
        return {'variant': self.variant.pk, f'quote_{self.variant.pk}': quote(self.variant), 'quantity': 1, 'message': ''}

    def test_production_configuration_requires_secret(self):
        path = Path(__file__).resolve().parent.parent / 'cake_store' / 'settings.py'
        with patch.dict(os.environ, {'DJANGO_DEBUG': 'false', 'DJANGO_SECRET_KEY': ''}):
            with self.assertRaises(ImproperlyConfigured):
                runpy.run_path(str(path))
        with patch.dict(os.environ, {'DJANGO_DEBUG': 'false', 'DJANGO_SECRET_KEY': 'synthetic-test-key'}):
            config = runpy.run_path(str(path))
            self.assertFalse(config['DEBUG'])
            self.assertTrue(config['SESSION_COOKIE_SECURE'])
            self.assertTrue(config['CSRF_COOKIE_SECURE'])
            self.assertTrue(config['SECURE_SSL_REDIRECT'])

    def test_blank_coupon(self):
        self.assertRedirects(self.client.post(reverse('apply_coupon')), reverse('cart'))
        self.assertNotIn('coupon_code', self.client.session)

    def test_staff_required(self):
        for name in ('dashboard', 'store_settings'):
            url = reverse('store_admin_app:' + name)
            self.assertEqual(self.client.get(url).status_code, 302)
            self.client.force_login(self.other)
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url, {'site_name': 'Unauthorized'}).status_code, 403)
            self.client.logout()

    def test_settings_validation(self):
        self.client.force_login(self.staff)
        url = reverse('store_admin_app:store_settings')
        self.assertEqual(self.client.post(url, {'site_name': 'Test bakery', 'email': 'contact@example.com', 'phone': '123', 'address': 'Test address'}).status_code, 302)
        obj = SiteSettings.objects.get(pk=1)
        self.assertEqual(obj.site_name, 'Test bakery')
        self.assertEqual(obj.email, 'contact@example.com')
        self.assertContains(self.client.get(url), 'Test bakery')
        self.assertEqual(self.client.post(url, {'site_name': 'Changed', 'email': 'bad-email'}).status_code, 400)
        obj.refresh_from_db()
        self.assertEqual(obj.site_name, 'Test bakery')
