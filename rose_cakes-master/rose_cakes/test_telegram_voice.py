from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from . import telegram_admin as tga
from . import telegram_voice as tgv
from .models import Cake, CakeVariant, Coupon, Order, SpecialOffer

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
        self.assertTrue(any(f'#{o.id}' in t for t in self.texts(call)))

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
