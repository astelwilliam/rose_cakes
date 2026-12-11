from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Order
from . import telegram_alerts as tg
from .views import earliest_pickup_date


def make_order(status='pending'):
    return Order.objects.create(customer_name='Test', customer_email='t@example.test',
                                pickup_date=timezone.localdate() + timedelta(days=2),
                                total_amount=Decimal('500.00'), status=status)


@override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='111')
class TelegramAlertTests(TestCase):
    def cb(self, data, chat=111):
        return {'id': 'x', 'data': data, 'message': {'chat': {'id': chat}}}

    @patch('rose_cakes.telegram_alerts.call')
    def test_alert_has_accept_reject_buttons(self, call):
        order = make_order()
        tg.send_new_order_alert(order)
        method, payload = call.call_args[0]
        self.assertEqual(method, 'sendMessage')
        self.assertEqual(payload['chat_id'], '111')
        buttons = payload['reply_markup']['inline_keyboard'][0]
        self.assertEqual([b['callback_data'] for b in buttons], [f'accept:{order.id}', f'reject:{order.id}'])

    @patch('rose_cakes.notifications.notify_user_order_status')
    def test_accept_and_reject(self, notify):
        a, r = make_order(), make_order()
        self.assertIn('ACCEPTED', tg.handle_callback(self.cb(f'accept:{a.id}')))
        self.assertIn('REJECTED', tg.handle_callback(self.cb(f'reject:{r.id}')))
        a.refresh_from_db(); r.refresh_from_db()
        self.assertEqual((a.status, r.status), ('confirmed', 'cancelled'))

    def test_second_press_does_not_change_decided_order(self):
        order = make_order(status='confirmed')
        self.assertIn('already', tg.handle_callback(self.cb(f'reject:{order.id}')))
        order.refresh_from_db()
        self.assertEqual(order.status, 'confirmed')

    def test_other_chat_is_refused(self):
        order = make_order()
        self.assertEqual(tg.handle_callback(self.cb(f'accept:{order.id}', chat=999)), 'Not allowed.')
        order.refresh_from_db()
        self.assertEqual(order.status, 'pending')

    @override_settings(TELEGRAM_BOT_TOKEN='')
    @patch('rose_cakes.telegram_alerts.call')
    def test_no_token_sends_nothing(self, call):
        tg.send_new_order_alert(make_order())
        call.assert_not_called()

    @patch('rose_cakes.telegram_alerts.call', side_effect=OSError)
    def test_network_failure_is_swallowed(self, call):
        tg.send_new_order_alert(make_order())


class PickupLeadTimeTests(TestCase):
    def test_earliest_is_24_hours_ahead(self):
        self.assertEqual(earliest_pickup_date(), (timezone.localtime() + timedelta(hours=24)).date())

    def test_today_pickup_rejected(self):
        session = self.client.session
        session['rose_cart_v2'] = {}
        session.save()
        before = Order.objects.count()
        self.client.post(reverse('checkout'), {'name': 'G', 'email': 'g@example.test',
                                               'pickup_date': timezone.localdate().isoformat()})
        self.assertEqual(Order.objects.count(), before)


class WhatsAppLinkTests(TestCase):
    def test_indian_number_gets_country_code_and_message(self):
        o = make_order(status='confirmed'); o.whatsapp_number = '98470 12345'
        link = tg.whatsapp_link(o)
        self.assertTrue(link.startswith('https://wa.me/919847012345?text='))
        self.assertIn('confirmed', link)

    def test_rejected_message_and_missing_number(self):
        o = make_order(status='cancelled'); o.whatsapp_number = '+91 98470 12345'
        self.assertIn('another%20date', tg.whatsapp_link(o))
        o.whatsapp_number = ''
        self.assertIsNone(tg.whatsapp_link(o))


@override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='111')
class OrderStepTests(TestCase):
    def cb(self, data):
        return {'id': 'x', 'data': data, 'message': {'chat': {'id': 111}}}

    @patch('rose_cakes.notifications.notify_user_order_status')
    def test_accept_ready_pickedup_flow_and_buttons(self, notify):
        o = make_order(); o.whatsapp_number = '9847012345'; o.save()
        tg.handle_callback(self.cb(f'accept:{o.id}')); o.refresh_from_db()
        datas = [b.get('callback_data') for row in tg.buttons_for(o)['inline_keyboard'] for b in row]
        self.assertIn(f'ready:{o.id}', datas)
        self.assertIn('READY', tg.handle_callback(self.cb(f'ready:{o.id}'))); o.refresh_from_db()
        self.assertEqual(o.status, 'ready_for_pickup')
        self.assertIn('ready%20for%20pickup', tg.whatsapp_link(o))
        self.assertIn('PICKED UP', tg.handle_callback(self.cb(f'done:{o.id}'))); o.refresh_from_db()
        self.assertEqual(o.status, 'picked_up')
        self.assertEqual(tg.buttons_for(o)['inline_keyboard'], [])

    def test_ready_not_allowed_before_accept(self):
        o = make_order()
        self.assertIn('already', tg.handle_callback(self.cb(f'ready:{o.id}')))

    def test_summary_counts(self):
        make_order(); make_order(status='confirmed')
        text = tg.daily_summary_text()
        self.assertIn('Waiting for answer', text)
        self.assertIn('മറുപടി', text)


@override_settings(TELEGRAM_BOT_TOKEN='test-token', TELEGRAM_CHAT_ID='111')
class AdminAlertTests(TestCase):
    @patch('rose_cakes.telegram_alerts.call')
    def test_admin_action_sends_telegram(self, call):
        from django.contrib.auth.models import User
        User.objects.create_superuser('boss', 'b@example.com', 'pw-test-123')
        self.client.login(username='boss', password='pw-test-123')
        o = make_order(status='confirmed')
        self.client.post('/admin/rose_cakes/order/', {'action': 'mark_ready_for_pickup', '_selected_action': [o.id]})
        texts = [c.args[1]['text'] for c in call.call_args_list if c.args[0] == 'sendMessage']
        self.assertTrue(any('Changed in admin by boss' in t for t in texts))


class OrderTextDiscountTests(TestCase):
    def test_coupon_offer_discount_shown_in_both_languages(self):
        from decimal import Decimal
        from datetime import timedelta
        from django.utils import timezone
        from rose_cakes.models import Coupon, SpecialOffer
        now = timezone.now()
        c = Coupon.objects.create(code='XMAS10', discount_percentage=10, valid_from=now, valid_until=now + timedelta(days=5))
        so = SpecialOffer.objects.create(title='Christmas sale', description='x', discount_percentage=5, valid_from=now, valid_until=now + timedelta(days=5))
        o = make_order(); o.coupon = c; o.special_offer = so; o.discount_amount = Decimal('50'); o.save()
        t = tg.order_text(o)
        for bit in ('Coupon · കൂപ്പൺ: XMAS10 (10%)', 'Offer · ഓഫർ: Christmas sale', 'Discount · കിഴിവ്: −₹50', 'കിഴിവിന് മുമ്പ്'):
            self.assertIn(bit, t)
