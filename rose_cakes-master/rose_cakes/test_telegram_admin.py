from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from . import telegram_admin as tga
from .models import Cake, CakeVariant, Order

OWNER = 111


def msg(text=None, chat=OWNER, **extra):
    m = {'chat': {'id': chat}, **extra}
    if text is not None:
        m['text'] = text
    return m


def cb(data, chat=OWNER):
    return {'id': 'x', 'data': data, 'message': {'chat': {'id': chat}, 'message_id': 5}}


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID=str(OWNER))
@patch('rose_cakes.telegram_alerts.call')
class TelegramAdminTests(TestCase):
    def setUp(self):
        tga.STATE.clear()
        self.cake = Cake.objects.create(name='Plum cake', description='x', price=Decimal('380'))
        self.v = CakeVariant.objects.create(cake=self.cake, sku='P-1', weight=Decimal('1'), price=Decimal('380'))

    def sent(self, call):
        return [c.args[1]['text'] for c in call.call_args_list if c.args[0] == 'sendMessage']

    def test_stranger_ignored(self, call):
        self.assertFalse(tga.handle_message(msg(tga.B_CAKES, chat=999)))
        self.assertEqual(tga.handle_callback(cb(f'cakeoff:{self.cake.id}', chat=999)), 'Not allowed.')
        self.cake.refresh_from_db(); self.assertTrue(self.cake.active)

    def test_today_and_find(self, call):
        o = Order.objects.create(customer_name='Ann', customer_email='a@x.test', total_amount=500,
                                 pickup_date=timezone.localdate() + timedelta(days=1))
        tga.handle_message(msg(tga.B_TODAY))
        self.assertTrue(any(f'#{o.id}' in t for t in self.sent(call)))
        call.reset_mock()
        tga.handle_message(msg(tga.B_FIND)); tga.handle_message(msg(str(o.id)))
        self.assertTrue(any('Ann' in t for t in self.sent(call)))

    def test_hide_show_and_price(self, call):
        self.assertIn('Hidden', tga.handle_callback(cb(f'cakeoff:{self.cake.id}')))
        self.cake.refresh_from_db(); self.assertFalse(self.cake.active)
        tga.handle_callback(cb(f'cakeon:{self.cake.id}'))
        tga.handle_callback(cb(f'price:{self.v.id}'))
        tga.handle_message(msg('abc'))
        tga.handle_message(msg('₹420'))
        self.v.refresh_from_db(); self.cake.refresh_from_db()
        self.assertEqual(self.v.price, Decimal('420')); self.assertEqual(self.cake.price, Decimal('420'))
        self.assertTrue(self.cake.active)

    def test_add_cake_without_photo(self, call):
        for t in (tga.B_ADD, 'skip', 'Red velvet', '0.5 450, 1 850'):
            tga.handle_message(msg(t))
        cake = Cake.objects.get(name='Red velvet')
        self.assertEqual([(v.weight, v.price) for v in cake.variants.all()],
                         [(Decimal('0.50'), Decimal('450.00')), (Decimal('1.00'), Decimal('850.00'))])
        self.assertEqual(cake.price, Decimal('450')); self.assertTrue(cake.active)

    def test_cancel_clears_flow(self, call):
        tga.handle_message(msg(tga.B_ADD)); tga.handle_message(msg(tga.B_CANCEL))
        self.assertNotIn(str(OWNER), tga.STATE)
