from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from . import telegram_admin as tga
from . import telegram_voice as tgv
from .models import Cake, CakeVariant, Coupon, CustomCakeRequest, Order, OrderItem, SpecialOffer

OWNER = 111
VOICE = {'chat': {'id': OWNER}, 'voice': {'file_id': 'v', 'mime_type': 'audio/ogg'}}


def cb(data, chat=OWNER):
    return {'id': 'x', 'data': data, 'message': {'chat': {'id': chat}, 'message_id': 5}}


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID=str(OWNER), GEMINI_API_KEY='k')
@patch('rose_cakes.telegram_admin.download_file', return_value=b'ogg')
@patch('rose_cakes.telegram_alerts.call')
class VoiceTests(TestCase):
    def setUp(self):
        tga.STATE.clear()
        self.cake = Cake.objects.create(name='Plum cake', description='x', price=Decimal('380'))
        self.v = CakeVariant.objects.create(cake=self.cake, sku='P1', weight=Decimal('1'), price=Decimal('380'))

    def texts(self, call):
        return [c.args[1].get('text', '') for c in call.call_args_list if c.args[0] == 'sendMessage']

    def speak(self, cmd):
        with patch.object(tgv, 'understand', return_value=cmd):
            tga.handle_message(dict(VOICE))

    def test_price_needs_confirm_then_changes(self, call, dl):
        self.speak({'heard': 'plum cake vila 450', 'action': 'price', 'variant_id': self.v.id, 'price': 450})
        self.v.refresh_from_db(); self.assertEqual(self.v.price, Decimal('380'))
        self.assertTrue(any('₹380 → ₹450' in t and 'plum cake vila 450' in t for t in self.texts(call)))
        self.assertEqual(tgv.handle_callback(cb('vyes:0')), 'Done ✅')
        self.v.refresh_from_db(); self.assertEqual(self.v.price, Decimal('450'))

    def test_no_cancels(self, call, dl):
        self.speak({'action': 'hide', 'cake_id': self.cake.id})
        tgv.handle_callback(cb('vno:0'))
        self.cake.refresh_from_db(); self.assertTrue(self.cake.active)

    def test_bad_ids_rejected(self, call, dl):
        self.speak({'action': 'price', 'variant_id': 9999, 'price': 450})
        self.assertNotIn(str(OWNER), tga.STATE)
        self.assertTrue(any("didn't get" in t for t in self.texts(call)))

    def test_accept_order_and_read_only_today(self, call, dl):
        o = Order.objects.create(customer_name='Ann', customer_email='a@x.test', total_amount=500,
                                 pickup_date=timezone.localdate() + timedelta(days=1))
        self.speak({'action': 'accept', 'order_id': o.id}); tgv.handle_callback(cb('vyes:0'))
        o.refresh_from_db(); self.assertEqual(o.status, 'confirmed')
        call.reset_mock()
        self.speak({'action': 'today'})
        rows = call.call_args.args[1]['reply_markup']['inline_keyboard']
        self.assertIn(f'#{o.id}', rows[0][0]['text'])

    def test_orders_of_one_day(self, call, dl):
        day = timezone.localdate() + timedelta(days=1)
        for name, when, status in (('Ann', day, 'confirmed'), ('Later', day + timedelta(days=1), 'pending'), ('No', day, 'cancelled')):
            o = Order.objects.create(customer_name=name, customer_email='a@x.test', total_amount=500, pickup_date=when, status=status)
            OrderItem.objects.create(order=o, cake=self.cake, quantity=2, price=380, product_name='Plum cake')
        self.speak({'heard': 'naale <order>', 'action': 'orders', 'date_from': day.isoformat(), 'date_to': day.isoformat()})
        self.assertEqual(len(self.texts(call)), 1)
        text = self.texts(call)[0]
        self.assertIn('Tomorrow', text); self.assertIn('<b>Ann</b> · 2 × Plum cake', text)
        self.assertIn('naale &lt;order&gt;', text); self.assertIn('2 of 3 cakes', text)
        self.assertNotIn('Later', text); self.assertNotIn('<b>No</b>', text)
        opened = call.call_args.args[1]['reply_markup']['inline_keyboard'][0][0]['callback_data']
        self.assertLessEqual(len(opened), 64)
        call.reset_mock()
        self.assertIn('#', tga.handle_callback(cb(opened)))
        self.assertIn('Ann', call.call_args.args[1]['text'])

    def test_week_bake_all_and_bad_dates(self, call, dl):
        today = timezone.localdate()
        self.speak({'action': 'orders', 'date_from': today.isoformat(), 'date_to': (today + timedelta(days=6)).isoformat()})
        self.speak({'action': 'bake'}); self.speak({'action': 'all'}); self.speak({'action': 'custom'})
        self.assertIn('What to bake', ' '.join(self.texts(call)))
        self.assertIn('All open orders', ' '.join(self.texts(call)))
        for bad in ({}, {'date_from': 'Sunday'}, {'date_from': '2026-12-30', 'date_to': '2026-12-01'}, {'date_from': '2020-01-01', 'date_to': '2030-01-01'}):
            call.reset_mock(); self.speak({'action': 'orders', **bad})
            self.assertIn("didn't get that", self.texts(call)[0])

    def yes(self):
        return tgv.handle_callback(cb('vyes:0'))

    def new_order(self, name='Anu Thomas', days=2, status='pending'):
        return Order.objects.create(customer_name=name, customer_email='a@x.test', total_amount=500, status=status,
                                    pickup_date=timezone.localdate() + timedelta(days=days))

    def test_move_order_needs_yes_and_warns_when_full(self, call, dl):
        o, busy = self.new_order(), self.new_order('Busy', 5, 'confirmed')
        OrderItem.objects.create(order=o, cake=self.cake, quantity=1, price=1)
        OrderItem.objects.create(order=busy, cake=self.cake, quantity=3, price=1)
        old, day = o.pickup_date, timezone.localdate() + timedelta(days=5)
        self.speak({'action': 'move', 'order_id': o.id, 'date_from': day.isoformat()})
        self.assertIn('3 of 3 cakes already booked', self.texts(call)[-1]); self.assertIn('Too many', self.texts(call)[-1])
        o.refresh_from_db(); self.assertEqual(o.pickup_date, old)
        self.assertEqual(self.yes(), 'Done ✅')
        o.refresh_from_db(); self.assertEqual(o.pickup_date, day)
        for bad in ('2020-01-01', None, 'Monday'):
            self.speak({'action': 'move', 'order_id': o.id, 'date_from': bad}); self.assertNotIn(str(OWNER), tga.STATE)

    def test_order_by_customer_name(self, call, dl):
        o = self.new_order(); self.new_order('Anu Old', status='cancelled')
        self.speak({'action': 'accept', 'order_id': None, 'customer': 'anu'})
        self.assertIn(f'Order #{o.id} (Anu Thomas', self.texts(call)[-1]); self.yes()
        o.refresh_from_db(); self.assertEqual(o.status, 'confirmed')
        self.new_order('Anu Joseph'); call.reset_mock()
        self.speak({'action': 'reject', 'customer': 'Anu'})
        self.assertIn('2 open orders', self.texts(call)[0]); self.assertNotIn(str(OWNER), tga.STATE)
        call.reset_mock(); self.speak({'action': 'accept', 'customer': 'Nobody'})
        self.assertIn('0 open orders', self.texts(call)[0]); self.assertNotIn(str(OWNER), tga.STATE)

    def test_custom_cake_by_voice(self, call, dl):
        make = lambda: CustomCakeRequest.objects.create(name='C', whatsapp='9847012345', pickup_date=timezone.localdate() + timedelta(days=4))
        r = make()
        self.speak({'action': 'quote', 'custom_id': r.id, 'price': 1500})
        r.refresh_from_db(); self.assertIsNone(r.quoted_price)
        self.yes(); r.refresh_from_db()
        self.assertEqual((r.status, r.quoted_price), ('quoted', Decimal('1500')))
        self.assertNotIn(str(OWNER), tga.STATE)
        self.speak({'action': 'custom_done', 'custom_id': r.id}); self.yes(); r.refresh_from_db(); self.assertEqual(r.status, 'done')
        r2 = make(); self.speak({'action': 'custom_no', 'custom_id': r2.id}); self.yes(); r2.refresh_from_db(); self.assertEqual(r2.status, 'declined')
        self.speak({'action': 'quote', 'custom_id': r2.id, 'price': 100}); self.assertNotIn(str(OWNER), tga.STATE)

    def test_daily_limit_and_stop_coupon(self, call, dl):
        from .capacity import daily_limit
        self.speak({'action': 'limit', 'number': 2}); self.assertEqual(daily_limit(), 3)
        self.yes(); self.assertEqual(daily_limit(), 2)
        self.speak({'action': 'limit', 'number': 0}); self.assertNotIn(str(OWNER), tga.STATE)
        c = Coupon.objects.create(code='XMAS10', discount_percentage=10, valid_from=timezone.now(), valid_until=timezone.now() + timedelta(days=2))
        self.speak({'action': 'coupon_stop', 'code': 'xmas 10'}); self.yes(); c.refresh_from_db(); self.assertFalse(c.active)

    def buttons(self, call):
        return [b['callback_data'] for c in call.call_args_list for r in (c.args[1].get('reply_markup') or {}).get('inline_keyboard', []) for b in r]

    def test_price_without_size_asks_which_size(self, call, dl):
        half = CakeVariant.objects.create(cake=self.cake, sku='P5', weight=Decimal('0.5'), price=Decimal('200'))
        self.speak({'heard': 'plum 450', 'action': 'price', 'cake_id': self.cake.id, 'price': 450})
        self.assertIn('which size?', self.texts(call)[-1])
        self.assertEqual(self.buttons(call), [f'vsize:{half.id}', f'vsize:{self.v.id}', 'vno:0'])
        self.assertIn('Expired', tgv.handle_callback(cb('vyes:0')))  # an old Yes button must not pick a size
        self.speak({'action': 'price', 'cake_id': self.cake.id, 'price': 450})
        self.assertEqual(tgv.handle_callback(cb(f'vsize:{self.v.id}')), 'Done ✅')
        self.v.refresh_from_db(); half.refresh_from_db()
        self.assertEqual((self.v.price, half.price), (Decimal('450'), Decimal('200')))
        self.assertIn('Expired', tgv.handle_callback(cb(f'vsize:{half.id}')))  # a second tap does nothing
        half.refresh_from_db(); self.assertEqual(half.price, Decimal('200'))

    def test_price_without_amount_asks_then_takes_a_spoken_number(self, call, dl):
        self.speak({'heard': 'change plum price', 'action': 'price', 'cake_id': self.cake.id})
        self.assertIn('New price for Plum cake 1 kg', self.texts(call)[-1])
        self.speak({'heard': '450', 'action': 'unknown', 'price': 450})
        self.v.refresh_from_db(); self.assertEqual(self.v.price, Decimal('380'))  # still asks Yes or No
        self.yes(); self.v.refresh_from_db(); self.assertEqual(self.v.price, Decimal('450'))

    def test_guessed_size_is_not_trusted(self, call, dl):
        half = CakeVariant.objects.create(cake=self.cake, sku='P5', weight=Decimal('0.5'), price=Decimal('200'))
        self.speak({'action': 'price', 'cake_id': self.cake.id, 'variant_id': self.v.id, 'heard': 'പ്ലം കേക്ക് 450', 'price': 450})
        self.assertIn(f'vsize:{half.id}', self.buttons(call))
        call.reset_mock(); self.speak({'action': 'price', 'variant_id': self.v.id, 'heard': 'പ്ലം കേക്ക് ഒരു കിലോ 450', 'price': 450})
        self.assertEqual(self.buttons(call), ['vyes:0', 'vno:0'])

    def test_two_sizes_and_no_amount(self, call, dl):
        half = CakeVariant.objects.create(cake=self.cake, sku='P5', weight=Decimal('0.5'), price=Decimal('200'))
        self.speak({'action': 'price', 'cake_id': self.cake.id})
        self.assertEqual(self.buttons(call), [f'price:{half.id}', f'price:{self.v.id}'])
        tga.handle_callback(cb(f'price:{self.v.id}')); call.reset_mock()
        self.speak({'heard': '450', 'action': 'unknown', 'price': 450})  # size already chosen: do not ask again
        self.assertEqual(self.buttons(call), ['vyes:0', 'vno:0']); self.yes()
        self.v.refresh_from_db(); half.refresh_from_db()
        self.assertEqual((self.v.price, half.price), (Decimal('450'), Decimal('200')))

    def test_no_cake_said_shows_the_cakes(self, call, dl):
        for action in ('price', 'hide'):
            call.reset_mock(); self.speak({'action': action, 'price': 450})
            self.assertIn('Which cake?', self.texts(call)[0]); self.assertNotIn(str(OWNER), tga.STATE)

    def test_number_alone_without_a_question_changes_nothing(self, call, dl):
        self.speak({'action': 'unknown', 'price': 450})
        self.assertIn("didn't get that", self.texts(call)[0]); self.assertNotIn(str(OWNER), tga.STATE)

    def test_custom_cake_price_by_voice_after_the_button(self, call, dl):
        r = CustomCakeRequest.objects.create(name='C', whatsapp='9847012345', pickup_date=timezone.localdate() + timedelta(days=4))
        tga.handle_callback(cb(f'cq:{r.id}'))
        self.speak({'heard': '1500', 'action': 'unknown', 'price': 1500}); self.yes(); r.refresh_from_db()
        self.assertEqual(r.quoted_price, Decimal('1500'))

    def test_offer_and_coupon(self, call, dl):
        self.speak({'action': 'offer_start', 'title': 'Plum week', 'percent': 10, 'days': 7, 'cake_ids': [self.cake.id]})
        tgv.handle_callback(cb('vyes:0'))
        self.assertEqual(list(SpecialOffer.objects.get(title='Plum week').cakes.all()), [self.cake])
        self.speak({'action': 'coupon', 'code': 'xmas 10', 'percent': 10, 'days': 5})
        tgv.handle_callback(cb('vyes:0'))
        self.assertTrue(Coupon.objects.filter(code='XMAS10').exists())

    def test_stranger_and_gemini_failure(self, call, dl):
        self.assertEqual(tgv.handle_callback(cb('vyes:0', chat=999)), 'Not allowed.')
        with patch.object(tgv, 'understand', side_effect=OSError):
            tga.handle_message(dict(VOICE))
        self.assertTrue(any('could not understand' in t for t in self.texts(call)))

    @override_settings(GEMINI_API_KEY='')
    def test_no_key(self, call, dl):
        tga.handle_message(dict(VOICE))
        self.assertTrue(any('not set up' in t for t in self.texts(call)))


class RetryTests(TestCase):
    @override_settings(GEMINI_API_KEY='k')
    @patch('rose_cakes.telegram_voice.time.sleep')
    @patch('rose_cakes.telegram_voice.urllib.request.urlopen')
    def test_retries_when_busy(self, urlopen, sleep):
        import io, json, urllib.error
        ok = io.BytesIO(json.dumps({'candidates': [{'content': {'parts': [{'text': '{"action": "today"}'}]}}]}).encode())
        busy = urllib.error.HTTPError('u', 503, 'busy', {}, None)
        cm = patch.object(ok, '__enter__', return_value=ok)
        urlopen.side_effect = [busy, ok]
        ok.__exit__ = lambda *a: False
        self.assertEqual(tgv.understand(b'x')['action'], 'today')
        self.assertEqual(urlopen.call_count, 2)
        # The second try goes to the backup model, not the busy one.
        self.assertNotEqual(urlopen.call_args_list[0].args[0].full_url, urlopen.call_args_list[1].args[0].full_url)
