import io
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from . import telegram_admin as tga
from . import telegram_custom as tc
from .models import CustomCakePhoto, CustomCakeRequest

MEDIA = tempfile.mkdtemp()


def jpg(name='a.jpg', size=(800, 600)):
    b = io.BytesIO()
    Image.new('RGB', size, (200, 100, 120)).save(b, 'JPEG')
    return SimpleUploadedFile(name, b.getvalue(), content_type='image/jpeg')


def form_data(**kw):
    d = {'pincode': '682001', 'occasion': 'birthday', 'pickup_date': (timezone.localdate() + timedelta(days=5)).isoformat(),
         'size': '1', 'flavour': 'Chocolate', 'cake_message': 'Happy 5th Ammu', 'budget': '1500',
         'details': 'Pink and gold', 'name': 'Anu', 'whatsapp': '98765 43210', 'website': ''}
    d.update(kw)
    return d


@override_settings(MEDIA_ROOT=MEDIA, TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID='42')
class CustomCakeTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        tga.STATE.clear()

    def post(self, files=None, **kw):
        data = form_data(**kw)
        data['photos'] = files if files is not None else [jpg()]
        with mock.patch.object(tc, 'send_custom_request_alert') as alert, self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(reverse('custom_cake'), data)
        return r, alert

    def test_page_loads(self):
        r = self.client.get(reverse('custom_cake'))
        self.assertContains(r, 'Your own cake design')
        self.assertContains(r, 'enctype="multipart/form-data"')

    def test_request_saved_with_photos_and_alert(self):
        r, alert = self.post(files=[jpg('a.jpg'), jpg('b.png', (3000, 2000))])
        self.assertContains(r, 'Thank you, Anu')
        req = CustomCakeRequest.objects.get()
        self.assertEqual(req.photos.count(), 2)
        im = Image.open(req.photos.first().image.path)
        self.assertLessEqual(max(im.size), 1600)
        alert.assert_called_once()

    def test_needs_photo(self):
        r, _ = self.post(files=[])
        self.assertContains(r, 'at least one photo')
        self.assertFalse(CustomCakeRequest.objects.exists())

    def test_max_three_photos(self):
        r, _ = self.post(files=[jpg(), jpg(), jpg(), jpg()])
        self.assertContains(r, 'at most 3 photos')

    def test_not_an_image(self):
        bad = SimpleUploadedFile('x.jpg', b'not an image', content_type='image/jpeg')
        r, _ = self.post(files=[bad])
        self.assertFalse(CustomCakeRequest.objects.exists())

    def test_date_at_least_three_days(self):
        r, _ = self.post(pickup_date=(timezone.localdate() + timedelta(days=1)).isoformat())
        self.assertContains(r, 'at least 3 days')

    def test_bad_whatsapp(self):
        r, _ = self.post(whatsapp='123')
        self.assertContains(r, 'valid WhatsApp number')

    def test_honeypot(self):
        self.post(website='http://spam')
        self.assertFalse(CustomCakeRequest.objects.exists())

    def test_daily_limit_per_phone(self):
        for _ in range(3):
            self.post()
        self.post()
        self.assertEqual(CustomCakeRequest.objects.count(), 3)

    def make(self):
        req = CustomCakeRequest.objects.create(name='Anu', whatsapp='9876543210', pickup_date=timezone.localdate() + timedelta(days=5))
        CustomCakePhoto.objects.create(request=req, image=jpg())
        return req

    def test_alert_sends_photos_then_details(self):
        req = self.make()
        with mock.patch.object(tc, '_post_files') as up, mock.patch.object(tc.tg, 'call') as call:
            tc.send_custom_request_alert(req)
        self.assertEqual(up.call_args[0][0], 'sendMediaGroup')
        payload = call.call_args[0][1]
        self.assertIn('CUSTOM CAKE #', payload['text'])
        datas = [b.get('callback_data') for row in payload['reply_markup']['inline_keyboard'] for b in row]
        self.assertIn(f'cq:{req.id}', datas)
        self.assertIn(f'cno:{req.id}', datas)

    def cb(self, data):
        return {'data': data, 'message': {'chat': {'id': 42}, 'message_id': 7}}

    def test_quote_flow(self):
        req = self.make()
        with mock.patch.object(tc.tg, 'call') as call:
            tga.handle_callback(self.cb(f'cq:{req.id}'))
            self.assertEqual(tga.STATE['42']['step'], 'cq_price')
            tga.handle_message({'chat': {'id': 42}, 'text': '1,800'})
        req.refresh_from_db()
        self.assertEqual(req.status, 'quoted')
        self.assertEqual(req.quoted_price, 1800)
        self.assertNotIn('42', tga.STATE)
        sent = [c[0][1] for c in call.call_args_list]
        link = sent[-1]['reply_markup']['inline_keyboard'][0][0]['url']
        self.assertTrue(link.startswith('https://wa.me/919876543210?text='))
        self.assertIn('1800', link)

    def test_bad_price_asks_again(self):
        req = self.make()
        with mock.patch.object(tc.tg, 'call'):
            tga.handle_callback(self.cb(f'cq:{req.id}'))
            tga.handle_message({'chat': {'id': 42}, 'text': 'abc'})
        self.assertEqual(tga.STATE['42']['step'], 'cq_price')

    def test_decline(self):
        req = self.make()
        with mock.patch.object(tc.tg, 'call'):
            tga.handle_callback(self.cb(f'cno:{req.id}'))
        req.refresh_from_db()
        self.assertEqual(req.status, 'declined')

    def test_stranger_cannot_press(self):
        req = self.make()
        with mock.patch.object(tc.tg, 'call'):
            r = tga.handle_callback({'data': f'cno:{req.id}', 'message': {'chat': {'id': 99}}})
        self.assertEqual(r, 'Not allowed.')
        req.refresh_from_db()
        self.assertEqual(req.status, 'new')

    def test_summary_counts_new(self):
        self.make()
        from .telegram_alerts import daily_summary_text
        self.assertIn('Custom to answer', daily_summary_text())

    def test_purge_after_60_days(self):
        req = self.make()
        path = req.photos.first().image.path
        CustomCakeRequest.objects.filter(id=req.id).update(created_at=timezone.now() - timedelta(days=61))
        self.assertEqual(tc.purge_old_photos(), 1)
        req.refresh_from_db()
        self.assertTrue(req.photos_deleted)
        self.assertEqual(req.photos.count(), 0)
        import os
        self.assertFalse(os.path.exists(path))

    def test_links_on_home_and_menu(self):
        for url in ('/', reverse('catalog')):
            self.assertContains(self.client.get(url), reverse('custom_cake'))


@override_settings(TELEGRAM_BOT_TOKEN='t', TELEGRAM_CHAT_ID='111', GEMINI_API_KEY='k')
class MalayalamTests(TestCase):
    """The owner reads what the customer typed in Malayalam."""
    def make(self, **kw):
        return CustomCakeRequest.objects.create(**{'name': 'Anu', 'whatsapp': '9847012345', 'flavour': 'Chocolate',
                                                   'details': 'Pink <roses>', 'pickup_date': timezone.localdate() + timedelta(days=5), **kw})

    def alert(self, req, **tr):
        with mock.patch.object(tc.tg, 'call') as call, mock.patch('rose_cakes.telegram_voice.translate', **tr) as t:
            tc.send_custom_request_alert(req)
        return call.call_args.args[1]['text'], t

    def test_malayalam_with_original_below(self):
        req = self.make()
        text, t = self.alert(req, return_value={'details': 'പിങ്ക് <റോസ്>', 'flavour': 'ചോക്ലേറ്റ്'})
        self.assertIn('💭 <b>പിങ്ക് &lt;റോസ്&gt;</b>\n<i>“Pink &lt;roses&gt;”</i>', text)
        self.assertIn('<b>ചോക്ലേറ്റ്</b> (Chocolate)', text)
        self.assertEqual(t.call_args.args[0], {'details': 'Pink <roses>', 'flavour': 'Chocolate'})  # no name or number
        req.refresh_from_db()
        _, t = self.alert(req)
        t.assert_not_called()  # saved, so not asked twice

    def test_google_down_still_sends_the_request(self):
        req = self.make()
        text, _ = self.alert(req, side_effect=OSError('busy'))
        self.assertIn('💭 Pink &lt;roses&gt;', text)
        text, _ = self.alert(req, return_value={'details': 'പിങ്ക്'})  # next time it works
        self.assertIn('പിങ്ക്', text)

    def test_malayalam_or_empty_needs_no_translation(self):
        _, t = self.alert(self.make(flavour='', details='പിങ്ക് റോസാപ്പൂക്കൾ വേണം'))
        t.assert_not_called()

    def test_no_key(self):
        with override_settings(GEMINI_API_KEY=''):
            text, t = self.alert(self.make())
        t.assert_not_called(); self.assertIn('Pink', text)
