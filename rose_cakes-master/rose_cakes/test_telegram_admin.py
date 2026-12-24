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
        rows = call.call_args.args[1]['reply_markup']['inline_keyboard']
        self.assertIn(f'#{o.id}', rows[0][0]['text'])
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


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID=str(OWNER))
@patch('rose_cakes.telegram_alerts.call')
class TelegramStep2Tests(TestCase):
    def setUp(self):
        tga.STATE.clear()

    def run_flow(self, button, *texts):
        tga.handle_callback(cb(button))
        for t in texts:
            tga.handle_message(msg(t))

    def test_offer_create_and_stop(self, call):
        from .models import SpecialOffer
        self.run_flow('offernew:0', 'Christmas sale')
        tga.handle_callback(cb('offcakedone:0'))
        for t in ('200', '10', '20'):
            tga.handle_message(msg(t))
        o = SpecialOffer.objects.get(title='Christmas sale')
        self.assertEqual(o.discount_percentage, 10); self.assertTrue(o.is_valid())
        self.assertEqual(timezone.localtime(o.valid_until).date(), timezone.localdate() + timedelta(days=20))
        tga.handle_callback(cb(f'offeroff:{o.id}'))
        o.refresh_from_db(); self.assertFalse(o.active)

    def test_coupon_create_duplicate_and_stop(self, call):
        from .models import Coupon
        self.run_flow('couponnew:0', 'xmas-10', '15', '7')
        c = Coupon.objects.get(code='XMAS10'); self.assertEqual(c.discount_percentage, 15)
        self.run_flow('couponnew:0', 'XMAS10')
        self.assertEqual(tga.STATE[str(OWNER)]['step'], 'coupon_code')
        tga.handle_callback(cb(f'couponoff:{c.id}'))
        c.refresh_from_db(); self.assertFalse(c.active)

    def test_class_post_and_enquiry_done(self, call):
        from .models import BakingClass, ClassEnquiry
        self.run_flow('classnew:0', 'Cupcake workshop', 'Learn 3 cupcakes', '1200', 'skip')
        c = BakingClass.objects.get(title='Cupcake workshop')
        self.assertEqual(c.price, Decimal('1200')); self.assertTrue(c.is_published)
        tga.handle_callback(cb(f'classoff:{c.id}')); c.refresh_from_db(); self.assertFalse(c.is_published)
        e = ClassEnquiry.objects.create(name='Mini', phone='9847012345', baking_class=c)
        tga.handle_callback(cb('enq:0'))
        self.assertTrue(any('Mini' in t for t in [x.args[1].get('text', '') for x in call.call_args_list]))
        tga.handle_callback(cb(f'enqdone:{e.id}')); e.refresh_from_db(); self.assertTrue(e.handled)

    @patch('rose_cakes.telegram_admin.download_file', return_value=b'\xff\xd8jpegdata')
    def test_gallery_photo(self, dl, call):
        from .models import ClassMedia
        tga.handle_callback(cb('gallery:0'))
        tga.handle_message(msg(photo=[{'file_id': 'a'}, {'file_id': 'b'}], caption='Day 1'))
        m = ClassMedia.objects.get(caption='Day 1'); self.assertTrue(m.file.name.endswith('.jpg'))
        dl.assert_called_with('b')
        self.assertEqual(tga.STATE[str(OWNER)]['step'], 'gallery')

    def test_stranger_blocked(self, call):
        self.assertEqual(tga.handle_callback(cb('offernew:0', chat=999)), 'Not allowed.')


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID=str(OWNER))
@patch('rose_cakes.telegram_alerts.call')
class OfferForCakeTests(TestCase):
    def setUp(self):
        tga.STATE.clear()
        self.plum = Cake.objects.create(name='Plum', description='x', price=400)
        self.choc = Cake.objects.create(name='Choc', description='x', price=1000)

    def test_offer_on_one_cake_discounts_only_that_cake(self, call):
        from .cart_service import discount_summary
        from .models import SpecialOffer
        tga.handle_callback(cb('offernew:0'))
        tga.handle_message(msg('Plum week'))
        tga.handle_callback(cb(f'offcake:{self.plum.id}'))
        tga.handle_callback(cb(f'offcake:{self.choc.id}'))
        tga.handle_callback(cb(f'offcake:{self.choc.id}'))  # untick
        tga.handle_callback(cb('offcakedone:0'))
        tga.handle_message(msg('10')); tga.handle_message(msg('5'))
        o = SpecialOffer.objects.get(title='Plum week')
        self.assertEqual(list(o.cakes.all()), [self.plum])
        items = [{'cake': self.plum, 'subtotal': Decimal('400')}, {'cake': self.choc, 'subtotal': Decimal('1000')}]
        s = discount_summary(Decimal('1400'), '', items)
        self.assertEqual(s['discount_amount'], Decimal('40.00'))
        s = discount_summary(Decimal('1000'), '', items[1:])
        self.assertEqual(s['discount_amount'], Decimal('0.00'))


class OfferDisplayTests(TestCase):
    def test_strip_and_badge_only_on_offer_cake(self):
        from .models import SpecialOffer
        now = timezone.now()
        plum = Cake.objects.create(name='Plum', description='x', price=400, featured=True)
        CakeVariant.objects.create(cake=plum, sku='PL', weight=1, price=400)
        choc = Cake.objects.create(name='Choc', description='x', price=900)
        CakeVariant.objects.create(cake=choc, sku='CH', weight=1, price=900)
        o = SpecialOffer.objects.create(title='Plum week', description='x', discount_percentage=10,
                                        valid_from=now - timedelta(hours=1), valid_until=now + timedelta(days=3))
        o.cakes.set([plum])
        html = self.client.get('/catalog/').content.decode()
        self.assertIn('Plum week', html)
        self.assertEqual(html.count('class="offer-badge"'), 1)
        self.assertIn('10% off this cake', self.client.get(f'/cake/{plum.id}/').content.decode())
        self.assertNotIn('offer-note', self.client.get(f'/cake/{choc.id}/').content.decode())


class CatalogSearchTests(TestCase):
    def setUp(self):
        from .models import Category
        self.bday = Category.objects.create(name='Birthday')
        self.xmas = Category.objects.create(name='Christmas')
        Category.objects.create(name='Empty one')
        for name, cat in (('Chocolate truffle', self.bday), ('Plum cake', self.xmas), ('Rich plum cake', self.xmas)):
            c = Cake.objects.create(name=name, description='home made', price=400, category=cat)
            CakeVariant.objects.create(cake=c, sku=name, weight=1, price=400)

    def test_chips_counts_hide_empty_category(self):
        html = self.client.get('/catalog/').content.decode()
        self.assertIn('Christmas <span>2</span>', html)
        self.assertNotIn('Empty one', html)

    def test_word_search_and_category(self):
        r = self.client.get('/catalog/', {'q': 'rich plum'})
        self.assertContains(r, 'Rich plum cake'); self.assertNotContains(r, '>Plum cake<')
        r = self.client.get('/catalog/', {'category': self.bday.id})
        self.assertContains(r, 'Chocolate truffle'); self.assertNotContains(r, 'Rich plum cake</a>')

    def test_live_search_returns_results_only(self):
        r = self.client.get('/catalog/', {'q': 'plum'}, HTTP_X_LIVE_SEARCH='1')
        body = r.content.decode()
        self.assertIn('2 cakes', body); self.assertNotIn('<header', body)

    def test_on_offer_filter(self):
        from .models import SpecialOffer
        now = timezone.now()
        o = SpecialOffer.objects.create(title='Plum week', description='x', discount_percentage=10,
                                        valid_from=now - timedelta(hours=1), valid_until=now + timedelta(days=2))
        o.cakes.set(Cake.objects.filter(name='Plum cake'))
        r = self.client.get('/catalog/', {'offer': '1'})
        self.assertContains(r, '1 cake'); self.assertContains(r, 'Plum cake')


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID=str(OWNER))
@patch('rose_cakes.telegram_alerts.call')
class TelegramCategoryTests(TestCase):
    def setUp(self):
        tga.STATE.clear()
        self.cake = Cake.objects.create(name='Avengers', description='x', price=500)

    def test_set_existing_and_new_category(self, call):
        from .models import Category
        bday = Category.objects.create(name='Birthday')
        tga.handle_callback(cb(f'setcat:{self.cake.id}-{bday.id}'))
        self.cake.refresh_from_db(); self.assertEqual(self.cake.category, bday)
        tga.handle_callback(cb(f'catnew:{self.cake.id}'))
        tga.handle_message(msg('Theme cakes'))
        self.cake.refresh_from_db(); self.assertEqual(self.cake.category.name, 'Theme cakes')
        self.assertEqual(tga.handle_callback(cb(f'setcat:{self.cake.id}-{bday.id}', chat=999)), 'Not allowed.')
