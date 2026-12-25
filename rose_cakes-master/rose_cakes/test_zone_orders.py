"""Pincode area check, and handling many orders from one Telegram message."""
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import telegram_admin as tga
from . import telegram_alerts as tg
from . import telegram_orders as tgo
from .cart_service import quote
from .models import Cake, CakeVariant, CustomCakeRequest, Order, OrderItem
from .telegram_updates import handle_update
from .zone import check_pincode
from . import capacity
from .models import SiteSettings


class ZoneTests(TestCase):
    def setUp(self):
        self.cake = Cake.objects.create(name='Plum cake', description='x', price=Decimal('400'))
        self.v = CakeVariant.objects.create(cake=self.cake, sku='P-1', weight=Decimal('1'), price=Decimal('400'))
        self.v.refresh_from_db()
        self.client.post(reverse('add_to_cart', args=[self.cake.pk]),
                         {'variant': self.v.pk, f'quote_{self.v.pk}': quote(self.v), 'quantity': 1, 'message': ''})

    def order(self, pin):
        data = {'name': 'Anu', 'email': 'a@x.test', 'whatsapp_number': '9847012345',
                'pickup_date': (timezone.localdate() + timedelta(days=3)).isoformat()}
        if pin is not None:
            data['pincode'] = pin
        with mock.patch('rose_cakes.views.notify_admin_new_order'), mock.patch('rose_cakes.views.send_new_order_alert'):
            return self.client.post(reverse('checkout'), data)

    def test_rules(self):
        for pin in ('682001', '682 017', '682508'):
            self.assertEqual(check_pincode(pin)[1], '')
        for pin in ('682030', '682024', '682301', '683104', '683514', '688534', '683101', '560001'):
            self.assertIn('45 minutes', check_pincode(pin)[1])
        for pin in ('', None, 'abc', '6820', '68200199', '012345'):
            self.assertIn('6-digit', check_pincode(pin)[1])

    def test_inside_zone_order_goes_through(self):
        self.assertEqual(self.order('682 001').status_code, 302)
        self.assertEqual(Order.objects.get().pincode, '682001')

    def test_outside_zone_makes_no_order_and_keeps_details_and_cart(self):
        r = self.order('560001')
        self.assertContains(r, 'within about 45 minutes of Fort Kochi')
        self.assertContains(r, 'value="Anu"')
        self.assertFalse(Order.objects.exists())
        self.assertEqual(len(self.client.session['cart_v2']), 1)
        self.assertEqual(self.order('682001').status_code, 302)

    def test_missing_pincode_makes_no_order(self):
        self.assertContains(self.order(None), '6-digit pincode')
        self.assertFalse(Order.objects.exists())

    def send(self, **changes):
        data = {'pincode': '682001', 'name': 'Anu', 'email': 'a@x.test', 'whatsapp_number': '9847012345',
                'pickup_date': (timezone.localdate() + timedelta(days=3)).isoformat(), **changes}
        with mock.patch('rose_cakes.views.notify_admin_new_order'), mock.patch('rose_cakes.views.send_new_order_alert'):
            return self.client.post(reverse('checkout'), data)

    def test_wrong_details_make_no_order_and_keep_what_was_typed(self):
        today = timezone.localdate()
        for field, value, words in (
                ('whatsapp_number', '98470', 'full WhatsApp number'), ('whatsapp_number', '', 'full WhatsApp number'),
                ('whatsapp_number', '9' * 40, 'full WhatsApp number'), ('whatsapp_number', '98470 1234\x005', 'Null characters'),
                ('name', '   ', 'enter your name'), ('name', 'x' * 101, 'shorter name'),
                ('email', 'not-an-email', 'check your email'), ('email', '', 'enter your email'),
                ('pickup_date', 'abc', 'from the calendar'), ('pickup_date', '', 'choose a pickup date'),
                ('pickup_date', today.isoformat(), 'at least 24 hours'),
                ('pickup_date', (today + timedelta(days=181)).isoformat(), 'within the next 6 months')):
            with self.subTest(field=field, value=value[:20]):
                r = self.send(**{field: value})
                self.assertContains(r, words)
                self.assertEqual(list(r.context['errors']), [field])
                self.assertContains(r, 'value="Anu"' if field != 'name' else 'value="a@x.test"')
                self.assertContains(r, ' autofocus>', count=1)
                self.assertFalse(Order.objects.exists())
        self.assertEqual(len(self.client.session['cart_v2']), 1)

    def test_several_mistakes_are_shown_together(self):
        r = self.send(whatsapp_number='1', name=' ', email='x')
        self.assertEqual(list(r.context['errors']), ['name', 'email', 'whatsapp_number'])
        self.assertEqual(r.context['first_error'], 'name')

    def test_good_details_are_saved_clean(self):
        self.assertEqual(self.send(name='  Anu  ', whatsapp_number=' +91 98470 12345 ',
                                   pickup_date=(timezone.localdate() + timedelta(days=180)).isoformat()).status_code, 302)
        o = Order.objects.get()
        self.assertEqual((o.customer_name, o.whatsapp_number), ('Anu', '+91 98470 12345'))

    def test_custom_request_outside_zone(self):
        r = self.client.post(reverse('custom_cake'), {'pincode': '695001', 'name': 'Anu'})
        self.assertContains(r, 'within about 45 minutes of Fort Kochi.')
        self.assertIn('pincode', r.context['form'].errors)
        self.assertFalse(CustomCakeRequest.objects.exists())


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID='42')
@mock.patch('rose_cakes.telegram_alerts.call')
class ManyOrdersTests(TestCase):
    def setUp(self):
        self.cake = Cake.objects.create(name='Plum cake', description='x', price=Decimal('400'))

    def make(self, n, status='pending', days=1, **kw):
        out = []
        for i in range(n):
            o = Order.objects.create(customer_name=f'Customer {i}', customer_email='a@x.test', total_amount=400, status=status,
                                     whatsapp_number='9847012345', pickup_date=timezone.localdate() + timedelta(days=days), **kw)
            OrderItem.objects.create(order=o, cake=self.cake, quantity=1, price=400, product_name='Plum cake',
                                     variant_description='1.00 kg / Flavour not specified', cake_message='Hi <3' if i == 0 else '')
            out.append(o)
        return out

    def press(self, data, call, chat=42, markup=None):
        call.reset_mock()
        handle_update({'callback_query': {'id': 'x', 'data': data, 'message': {
            'message_id': 7, 'chat': {'id': chat}, 'reply_markup': markup or {}}}})
        edits = [c.args[1] for c in call.call_args_list if c.args[0] == 'editMessageText']
        return edits[-1] if edits else None

    def buttons(self, payload):
        return [b for row in payload['reply_markup']['inline_keyboard'] for b in row]

    def test_ten_orders_are_one_message_with_pages(self, call):
        orders = self.make(10)
        tga.handle_message({'chat': {'id': 42}, 'text': tga.B_WAITING})
        self.assertEqual(call.call_count, 1)
        first = [b['callback_data'] for b in self.buttons(call.call_args.args[1]) if b['callback_data'].startswith('oo:')]
        second = self.press('ol:w:1', call)
        rest = [b['callback_data'] for b in self.buttons(second) if b['callback_data'].startswith('oo:')]
        self.assertEqual({d.split(':')[3] for d in first + rest}, {str(o.id) for o in orders})

    def test_open_accept_next(self, call):
        a, b = self.make(2)
        opened = self.press(f'oo:w:0:{a.id}', call)
        self.assertIn('Customer 0', opened['text'])
        self.assertIn(f'accept:{a.id}', [x.get('callback_data') for x in self.buttons(opened)])
        done = self.press(f'accept:{a.id}', call, markup=opened['reply_markup'])
        a.refresh_from_db()
        self.assertEqual(a.status, 'confirmed')
        data = [x.get('callback_data') for x in self.buttons(done)]
        self.assertIn('ol:w:0', data)
        self.assertIn(f'oo:w:0:{b.id}', data)

    def test_normal_alert_has_no_list_buttons(self, call):
        a, = self.make(1)
        done = self.press(f'accept:{a.id}', call, markup=tg.buttons_for(a))
        self.assertFalse([x for x in self.buttons(done) if x.get('callback_data', '').startswith(('ol:', 'oo:'))])

    def test_bake_list_adds_up_accepted_only(self, call):
        self.make(3, 'confirmed'); self.make(5, 'pending')
        text, _ = tgo.bake_message()
        self.assertIn('<b>3 ×</b> Plum cake · 1.00 kg', text)
        self.assertIn('Hi &lt;3', text)
        self.assertNotIn('not specified', text)

    def test_bake_list_stays_under_telegram_limit(self, call):
        for d in range(1, 40):
            self.make(3, 'confirmed', days=d)
        self.assertLess(len(tgo.bake_message()[0]), 4096)

    def test_strangers_and_bad_buttons(self, call):
        a, = self.make(1)
        self.assertIsNone(self.press(f'oo:w:0:{a.id}', call, chat=9))
        for bad in ('oo:w:0', 'ol:z:0', 'ol:w:x', 'oo:w:0:999999', 'ol'):
            self.assertIsNone(self.press(bad, call))
        self.assertIsNotNone(self.press('ol:w:99', call))

    def test_order_text_shows_place(self, call):
        a, = self.make(1, pincode='682017')
        self.assertIn('📍 Kaloor · 682017', tg.order_text(a))
        old, = self.make(1)
        self.assertNotIn('📍', tg.order_text(old))


class DailyLimitTests(TestCase):
    """At most 3 cakes per pickup day."""
    def setUp(self):
        self.cake = Cake.objects.create(name='Plum cake', description='x', price=Decimal('400'))
        self.v = CakeVariant.objects.create(cake=self.cake, sku='P-1', weight=Decimal('1'), price=Decimal('400'))
        self.v.refresh_from_db()
        self.day = timezone.localdate() + timedelta(days=3)

    def book(self, n, day=None, status='confirmed'):
        o = Order.objects.create(customer_name='B', customer_email='b@x.test', total_amount=1, status=status, pickup_date=day or self.day)
        OrderItem.objects.create(order=o, cake=self.cake, quantity=n, price=1)
        return o

    def order(self, quantity, day=None):
        self.client.post(reverse('add_to_cart', args=[self.cake.pk]),
                         {'variant': self.v.pk, f'quote_{self.v.pk}': quote(self.v), 'quantity': quantity, 'message': ''})
        with mock.patch('rose_cakes.views.notify_admin_new_order'), mock.patch('rose_cakes.views.send_new_order_alert'):
            return self.client.post(reverse('checkout'), {
                'pincode': '682001', 'name': 'Anu', 'email': 'a@x.test', 'whatsapp_number': '9847012345',
                'pickup_date': (day or self.day).isoformat()})

    def test_third_cake_ok_fourth_refused_with_next_day(self):
        self.book(2)
        self.assertEqual(self.order(1).status_code, 302)
        before = Order.objects.count()
        r = self.order(1)
        self.assertContains(r, 'is fully booked')
        self.assertContains(r, f'The next free day is {self.day + timedelta(days=1):%a %d %b}')
        self.assertContains(r, 'value="Anu"')
        self.assertEqual(Order.objects.count(), before)
        self.assertEqual(self.order(1, self.day + timedelta(days=1)).status_code, 302)

    def test_partly_full_day(self):
        self.book(2, status='pending')
        self.assertContains(self.order(2), 'has room for only 1 more cake.')

    def test_rejected_order_frees_the_day(self):
        o = self.book(3)
        self.assertTrue(capacity.check_day(self.day, 1, self.day))
        o.status = 'cancelled'; o.save()
        self.assertEqual(capacity.check_day(self.day, 1, self.day), '')

    def test_more_than_a_day_can_hold(self):
        self.assertRedirects(self.order(4), reverse('cart'))
        self.assertFalse(Order.objects.exists())

    def test_checkout_page_shows_full_days(self):
        tomorrow = (timezone.localtime() + timedelta(hours=24)).date()
        self.book(3, tomorrow)
        self.client.post(reverse('add_to_cart', args=[self.cake.pk]),
                         {'variant': self.v.pk, f'quote_{self.v.pk}': quote(self.v), 'quantity': 1, 'message': ''})
        r = self.client.get(reverse('checkout'))
        self.assertContains(r, 'Already full:')
        self.assertEqual(r.context['earliest_pickup'], tomorrow + timedelta(days=1))
        self.assertNotContains(r, 'ot specified')

    def custom(self, status):
        return CustomCakeRequest.objects.create(name='C', whatsapp='9847012345', pickup_date=self.day, status=status)

    def test_custom_cakes_share_the_limit(self):
        self.book(2); self.custom('new'); self.custom('declined')
        self.assertEqual(capacity.check_day(self.day, 1, self.day), '')
        self.custom('quoted')
        self.assertIn('fully booked', capacity.check_day(self.day, 1, self.day))
        r = self.client.post(reverse('custom_cake'), {'pickup_date': self.day.isoformat()})
        self.assertIn('fully booked', r.context['form'].errors['pickup_date'][0])

    def test_limit_can_be_changed(self):
        self.book(3)
        SiteSettings.objects.create(max_cakes_per_day=5)
        self.assertEqual(self.order(2).status_code, 302)
        self.assertTrue(capacity.check_day(self.day, 1, self.day))


class LastPlaceTests(TransactionTestCase):
    def test_two_customers_at_once_cannot_overbook(self):
        from threading import Barrier, Thread
        from django.db import connection
        SiteSettings.objects.create()
        cake = Cake.objects.create(name='Plum cake', description='x', price=Decimal('400'))
        v = CakeVariant.objects.create(cake=cake, sku='P-1', weight=Decimal('1'), price=Decimal('400'))
        v.refresh_from_db()
        day = timezone.localdate() + timedelta(days=3)
        clients = [Client() for _ in range(6)]
        for c in clients:
            c.post(reverse('add_to_cart', args=[cake.pk]), {'variant': v.pk, f'quote_{v.pk}': quote(v), 'quantity': 1, 'message': ''})
        gate, codes = Barrier(6), []

        def go(c):
            try:
                gate.wait()
                codes.append(c.post(reverse('checkout'), {'pincode': '682001', 'name': 'A', 'email': 'a@x.test',
                             'whatsapp_number': '9847012345', 'pickup_date': day.isoformat()}).status_code)
            finally:
                connection.close()
        with mock.patch('rose_cakes.views.notify_admin_new_order'), mock.patch('rose_cakes.views.send_new_order_alert'):
            threads = [Thread(target=go, args=(c,)) for c in clients]
            [t.start() for t in threads]; [t.join() for t in threads]
        self.assertEqual(sorted(codes), [200, 200, 200, 302, 302, 302])
        self.assertEqual(Order.objects.count(), 3)
