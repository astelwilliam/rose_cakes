from django.core.exceptions import ValidationError
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .cart_service import quote
from .models import Cake, CakeVariant, Category, Coupon, Order, SpecialOffer


class StorefrontTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name='Celebration')
        cls.cake = Cake.objects.create(name='Chocolate cake', description='Synthetic test cake', category=cls.category, price='999.00', featured=True)
        cls.half = CakeVariant.objects.create(cake=cls.cake, sku='TEST-HALF', weight='0.50', price='250.25', flavour='Chocolate')
        cls.full = CakeVariant.objects.create(cake=cls.cake, sku='TEST-FULL', weight='1.00', price='500.00', flavour='Chocolate', egg_option='eggless')

    def add(self, variant=None, quantity=1, message='', **kwargs):
        variant = variant or self.half
        data = {'variant': variant.pk, f'quote_{variant.pk}': quote(variant), 'quantity': quantity, 'message': message}
        data.update(kwargs)
        return self.client.post(reverse('add_to_cart', args=[variant.cake_id]), data)

    def key(self):
        return next(iter(self.client.session['cart_v2']))

    def test_catalogue_uses_available_variant_price_and_hides_inactive(self):
        self.half.available = False
        self.half.save()
        response = self.client.get(reverse('catalog'))
        self.assertContains(response, 'kg ₹500<')
        self.assertNotContains(response, '₹999.00')
        self.cake.active = False
        self.cake.save()
        for route in ('homepage', 'catalog', 'search', 'search_results', 'search_suggestions'):
            self.assertNotContains(self.client.get(reverse(route), {'q': 'Chocolate'}), 'Chocolate cake')
        self.assertEqual(self.client.get(reverse('cake_detail', args=[self.cake.pk])).status_code, 404)

    def test_search_empty_category_and_pagination(self):
        response = self.client.get(reverse('catalog'), {'q': 'chocolate', 'category': self.category.pk})
        self.assertContains(response, 'Chocolate cake')
        self.assertContains(self.client.get(reverse('catalog'), {'q': 'not-present'}), 'No cakes found')
        for index in range(25):
            Cake.objects.create(name=f'Extra {index:02}', description='Test', price=1)
        self.assertEqual(len(self.client.get(reverse('catalog')).context['cakes']), 24)
        self.assertEqual(len(self.client.get(reverse('catalog'), {'page': 2}).context['cakes']), 2)
        self.assertEqual(self.client.get(reverse('catalog'), {'page': 'bad'}).status_code, 200)

    def test_explicit_variant_quantity_and_message_validation(self):
        self.assertEqual(self.client.post(reverse('add_to_cart', args=[self.cake.pk]), {'quantity': 1}).status_code, 400)
        for quantity in ('0', '-1', '21', 'x', '1.5'):
            self.assertEqual(self.add(quantity=quantity).status_code, 400)
        self.assertEqual(self.add(message='x' * 101).status_code, 400)
        self.assertEqual(self.add(**{f'quote_{self.half.pk}': 'tampered'}).status_code, 400)
        self.assertNotIn('cart_v2', self.client.session)

    def test_variant_belongs_to_selected_cake(self):
        other = Cake.objects.create(name='Other', description='Test', price=1)
        data = {'variant': self.half.pk, f'quote_{self.half.pk}': quote(self.half), 'quantity': 1}
        self.assertEqual(self.client.post(reverse('add_to_cart', args=[other.pk]), data).status_code, 400)

    def test_distinct_variants_and_messages_survive_navigation(self):
        self.add(quantity=2, message='Happy birthday')
        self.add(self.full, message='Congratulations')
        self.add(message='Another message')
        self.client.get(reverse('catalog'))
        response = self.client.get(reverse('cart'))
        self.assertEqual(len(response.context['cart_items']), 3)
        self.assertEqual(response.context['total'], Decimal('1250.75'))
        self.assertContains(response, 'Happy birthday')
        self.assertContains(response, 'Eggless')

    def test_cumulative_quantity_limit(self):
        self.add(quantity=20)
        self.assertEqual(self.add().status_code, 400)
        self.assertEqual(self.client.session['cart_v2'][self.key()]['quantity'], 20)

    def test_editing_message_cannot_bypass_cumulative_limit(self):
        self.add(quantity=10, message='One')
        self.add(quantity=10, message='Two')
        second_key = list(self.client.session['cart_v2'])[1]
        self.client.post(reverse('update_cart', args=[second_key]), {'quantity': 10, 'message': 'One', 'quote': quote(self.half)})
        self.assertEqual(self.add(message='One').status_code, 400)
        self.client.post(reverse('update_cart', args=[second_key]), {'quantity': 11, 'message': 'One', 'quote': quote(self.half)})
        self.assertEqual(self.client.session['cart_v2'][second_key]['quantity'], 10)

    def test_invalid_update_keeps_existing_quantity_and_message(self):
        self.add(message='Keep')
        for quantity in ('-1', '21', 'bad'):
            self.client.post(reverse('update_cart', args=[self.key()]), {'quantity': quantity, 'message': 'Changed', 'quote': quote(self.half)})
            self.assertEqual(self.client.session['cart_v2'][self.key()]['message'], 'Keep')
            self.assertEqual(self.client.session['cart_v2'][self.key()]['quantity'], 1)

    def test_stale_product_page_does_not_silently_accept_new_price(self):
        token = quote(self.half)
        CakeVariant.objects.filter(pk=self.half.pk).update(price='280.00')
        response = self.add(**{f'quote_{self.half.pk}': token})
        self.assertContains(response, 'price or options changed', status_code=400)
        self.assertNotIn('cart_v2', self.client.session)

    def test_buy_now_preserves_existing_items(self):
        self.add()
        data = {'variant': self.full.pk, f'quote_{self.full.pk}': quote(self.full), 'quantity': 1}
        self.assertRedirects(self.client.post(reverse('buy_now', args=[self.cake.pk]), data), reverse('checkout'))
        self.assertEqual(len(self.client.session['cart_v2']), 2)

    def test_price_change_requires_explicit_acceptance_and_rejects_old_quote(self):
        self.add()
        old_quote = quote(self.half)
        self.half.price = Decimal('275.50')
        self.half.save()
        response = self.client.get(reverse('cart'))
        self.assertTrue(response.context['blocked'])
        self.assertContains(response, 'Previously ₹250.25')
        self.assertRedirects(self.client.post(reverse('checkout'), {}), reverse('cart'))
        self.assertFalse(Order.objects.exists())
        self.client.post(reverse('update_cart', args=[self.key()]), {'quantity': 1, 'quote': old_quote})
        self.assertTrue(self.client.get(reverse('cart')).context['blocked'])
        self.client.post(reverse('update_cart', args=[self.key()]), {'quantity': 2, 'message': 'Updated', 'quote': quote(self.half)})
        response = self.client.get(reverse('cart'))
        self.assertFalse(response.context['blocked'])
        self.assertEqual(response.context['total'], Decimal('551.00'))

    def test_changed_option_requires_review_even_when_price_unchanged(self):
        self.add()
        self.half.egg_option = 'with_egg'
        self.half.save()
        self.assertTrue(self.client.get(reverse('cart')).context['blocked'])

    def test_removed_variant_can_be_removed_without_404(self):
        self.add()
        key = self.key()
        self.half.delete()
        self.assertContains(self.client.get(reverse('cart')), 'no longer available')
        self.assertRedirects(self.client.post(reverse('remove_cart_item', args=[key])), reverse('cart'))
        self.assertContains(self.client.get(reverse('cart')), 'Your cake box is empty')

    def test_unavailable_and_inactive_items_block_checkout(self):
        self.add()
        self.half.available = False
        self.half.save()
        self.assertEqual(self.add().status_code, 400)
        self.assertRedirects(self.client.get(reverse('checkout')), reverse('cart'))
        self.half.available = True
        self.half.save()
        self.cake.active = False
        self.cake.save()
        self.assertTrue(self.client.get(reverse('cart')).context['blocked'])

    def test_legacy_cart_requires_explicit_reselection(self):
        session = self.client.session
        session['cart'] = {str(self.cake.pk): 3}
        session.save()
        self.assertContains(self.client.get(reverse('cart')), 'Choose an explicit option')
        self.assertRedirects(self.client.get(reverse('checkout')), reverse('cart'))
        self.client.post(reverse('remove_cart_item', args=[f'legacy-{self.cake.pk}']))
        self.assertEqual(self.client.session['cart'], {})

    def test_cart_mutations_require_post_and_csrf(self):
        self.add()
        for name in ('update_cart', 'remove_cart_item'):
            url = reverse(name, args=[self.key()])
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertEqual(Client(enforce_csrf_checks=True).post(url, {}).status_code, 403)

    def test_login_preserves_cart(self):
        user = User.objects.create_user('cart-user', password='test-only-password')
        self.add(message='Keep me')
        self.client.post(reverse('login'), {'username': user.username, 'password': 'test-only-password'})
        self.assertContains(self.client.get(reverse('cart')), 'Keep me')

    def test_single_best_discount_and_expiry_feedback(self):
        self.add(quantity=2)
        now = timezone.now()
        coupon = Coupon.objects.create(code='SAVE10', discount_percentage=10, valid_from=now-timedelta(days=1), valid_until=now+timedelta(days=1))
        SpecialOffer.objects.create(title='Test offer', description='Synthetic', discount_percentage=20, valid_from=now-timedelta(days=1), valid_until=now+timedelta(days=1))
        self.client.post(reverse('apply_coupon'), {'coupon_code': 'SAVE10'})
        response = self.client.get(reverse('cart'))
        self.assertEqual(response.context['final_total'], Decimal('400.40'))
        self.assertEqual(self.client.get(reverse('checkout')).context['final_total'], Decimal('400.40'))
        coupon.active = False
        coupon.save()
        self.assertContains(self.client.get(reverse('cart')), 'invalid, expired')
        self.assertRedirects(self.client.get(reverse('checkout')), reverse('cart'))

    @patch('rose_cakes.views.notify_admin_new_order')
    def test_checkout_preserves_variant_price_options_and_message(self, notify):
        self.add(quantity=2, message='Happy birthday')
        response = self.client.post(reverse('checkout'), {'name': 'Test Guest', 'email': 'guest@example.test', 'whatsapp_number': '9847012345', 'pincode': '682001', 'pickup_date': (timezone.localdate()+timedelta(days=3)).isoformat()})
        order = Order.objects.get()
        item = order.items.get()
        self.assertEqual(order.total_amount, Decimal('500.50'))
        self.assertEqual(item.variant_id, self.half.pk)
        self.assertEqual(item.cake_message, 'Happy birthday')
        self.assertEqual(item.price, Decimal('250.25'))
        self.cake.name = 'Renamed'
        self.cake.save()
        self.assertContains(self.client.get(response.url), 'Chocolate cake')
        self.assertEqual(Client().get(response.url).status_code, 404)


class DemoCatalogueTests(TestCase):
    @override_settings(DEBUG=True, ISOLATED_REBUILD=True)
    def test_repeatable_fixtures_and_production_exclusion(self):
        call_command('seed_demo_catalogue', stdout=StringIO())
        call_command('seed_demo_catalogue', stdout=StringIO())
        self.assertEqual(Cake.objects.filter(is_demo=True).count(), 3)
        self.assertEqual(CakeVariant.objects.count(), 6)
        self.assertContains(self.client.get(reverse('catalog')), 'Vanilla &amp; rose')
        cake = Cake.objects.first()
        with override_settings(DEBUG=False):
            # HTTPS avoids the production redirect middleware.
            self.assertNotContains(self.client.get(reverse('catalog'), secure=True), cake.name)
            self.assertEqual(self.client.get(reverse('cake_detail', args=[cake.pk]), secure=True).status_code, 404)
            with self.assertRaises(CommandError):
                call_command('seed_demo_catalogue', stdout=StringIO())

    @override_settings(DEBUG=True, ISOLATED_REBUILD=False)
    def test_seed_rejected_in_legacy_environment(self):
        with self.assertRaises(CommandError):
            call_command('seed_demo_catalogue', stdout=StringIO())
        self.assertFalse(Cake.objects.exists())


class CouponRulesTests(TestCase):
    """The admin page must refuse coupons and offers that make no sense."""
    def coupon(self, **kw):
        now = timezone.now()
        c = Coupon(**{'code': 'xmas 10', 'discount_percentage': 10, 'valid_from': now, 'valid_until': now + timedelta(days=5), **kw})
        c.full_clean()
        c.save()
        return c

    def test_small_letters_work_at_checkout(self):
        from .cart_service import discount_summary
        self.assertEqual(self.coupon().code, 'XMAS10')
        self.assertEqual(discount_summary(Decimal('400'), 'xmas10')['discount_amount'], Decimal('40.00'))
        with self.assertRaises(ValidationError):
            self.coupon(code='Xmas10')  # already there

    def test_wrong_values_refused(self):
        now = timezone.now()
        for field, kw in (('valid_until', {'valid_until': now - timedelta(days=8)}),
                          ('valid_until', {'valid_from': now - timedelta(days=9), 'valid_until': now - timedelta(days=8)}),
                          ('discount_percentage', {'discount_percentage': 150}), ('discount_percentage', {'discount_percentage': -20}),
                          ('discount_percentage', {'discount_percentage': 0}), ('usage_limit', {'usage_limit': 0})):
            with self.subTest(kw), self.assertRaises(ValidationError) as e:
                self.coupon(**kw)
            self.assertIn(field, e.exception.message_dict)

    def test_old_coupon_can_still_be_switched_off(self):
        c = self.coupon()
        Coupon.objects.filter(pk=c.pk).update(valid_from=timezone.now() - timedelta(days=9), valid_until=timezone.now() - timedelta(days=2))
        c.refresh_from_db(); c.active = False; c.full_clean()

    def test_usage_limit_stops_the_coupon(self):
        from .cart_service import discount_summary
        c = self.coupon(usage_limit=1)
        self.assertFalse(discount_summary(Decimal('400'), 'XMAS10')['coupon_error'])
        Coupon.objects.filter(pk=c.pk).update(used_count=1)
        self.assertTrue(discount_summary(Decimal('400'), 'XMAS10')['coupon_error'])

    def test_offer_dates_and_percent(self):
        now = timezone.now()
        good = {'title': 'T', 'description': 'd', 'discount_percentage': 0, 'discount_amount': 50, 'valid_from': now, 'valid_until': now + timedelta(days=2)}
        SpecialOffer(**good).full_clean()
        for kw in ({'valid_until': now - timedelta(days=1)}, {'discount_percentage': 150}):
            with self.subTest(kw), self.assertRaises(ValidationError):
                SpecialOffer(**{**good, **kw}).full_clean()
