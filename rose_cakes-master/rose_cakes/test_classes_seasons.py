from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BakingClass, ClassEnquiry, Season


class SeasonTests(TestCase):
    def make(self, **kw):
        today = timezone.localdate()
        data = dict(name='Christmas', start_date=today - timedelta(days=1), end_date=today + timedelta(days=1),
                    banner_title='Plum cakes', accent_color='#1f5c3a')
        data.update(kw)
        return Season.objects.create(**data)

    def test_active_season_shows_banner_and_colour(self):
        self.make()
        html = self.client.get(reverse('homepage')).content.decode()
        self.assertIn('Plum cakes', html)
        self.assertIn('--rose:#1f5c3a', html)

    def test_past_or_disabled_season_hidden(self):
        self.make(start_date=timezone.localdate() - timedelta(days=10), end_date=timezone.localdate() - timedelta(days=2))
        self.make(name='Off', is_enabled=False)
        self.assertIsNone(Season.current())
        self.assertNotIn('season-banner', self.client.get(reverse('homepage')).content.decode())


class ClassEnquiryTests(TestCase):
    def setUp(self):
        self.c = BakingClass.objects.create(title='Sponge basics', summary='Learn sponge cake')
        BakingClass.objects.create(title='Hidden', summary='x', is_published=False)

    def test_list_shows_only_published(self):
        html = self.client.get(reverse('classes')).content.decode()
        self.assertIn('Sponge basics', html)
        self.assertNotIn('Hidden', html)

    @patch('rose_cakes.classes.send_class_enquiry_alert')
    def test_enquiry_saved_and_alerted(self, alert):
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(reverse('classes'), {'baking_class': self.c.id, 'name': 'Anu', 'phone': '9999999999', 'people': 2})
        self.assertEqual(r.status_code, 302)
        e = ClassEnquiry.objects.get()
        self.assertEqual((e.name, e.people, e.baking_class), ('Anu', 2, self.c))
        alert.assert_called_once_with(e)

    def test_missing_phone_rejected(self):
        r = self.client.post(reverse('classes'), {'name': 'Anu', 'people': 1})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ClassEnquiry.objects.count(), 0)
