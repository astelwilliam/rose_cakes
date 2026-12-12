from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .login_guard import client_ip


class LoginGuardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('mom', password='right-pass-123', is_staff=True)

    def fail(self, n, ip='1.2.3.4'):
        for _ in range(n):
            self.client.post(reverse('login'), {'username': 'mom', 'password': 'wrong'}, REMOTE_ADDR=ip)

    def test_locks_after_five_wrong_passwords(self):
        self.fail(5)
        self.client.post(reverse('login'), {'username': 'mom', 'password': 'right-pass-123'})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_four_wrong_then_right_works_and_resets(self):
        self.fail(4)
        self.assertTrue(self.client.login(username='mom', password='right-pass-123'))
        self.client.logout()
        self.fail(4)
        self.assertTrue(self.client.login(username='mom', password='right-pass-123'))

    def test_lock_also_blocks_admin_login(self):
        self.fail(5)
        self.client.post(reverse('admin:login'), {'username': 'mom', 'password': 'right-pass-123', 'next': '/'})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_unlocks_after_window(self):
        self.fail(5)
        cache.clear()
        self.assertTrue(self.client.login(username='mom', password='right-pass-123'))

    def test_username_case_does_not_bypass(self):
        for name in ('MOM', 'Mom', 'mom', 'mOm', 'moM'):
            authenticate(RequestFactory().post('/'), username=name, password='wrong')
        self.assertIsNone(authenticate(RequestFactory().post('/'), username='mom', password='right-pass-123'))

    def test_forwarded_ip_only_when_trusted(self):
        req = RequestFactory().get('/', REMOTE_ADDR='10.0.0.1', HTTP_X_FORWARDED_FOR='5.6.7.8, 10.0.0.1')
        self.assertEqual(client_ip(req), '10.0.0.1')
        with override_settings(TRUST_X_FORWARDED_FOR=True):
            self.assertEqual(client_ip(req), '5.6.7.8')


class AdminPathTests(TestCase):
    def test_admin_url_follows_setting(self):
        from django.conf import settings
        self.assertEqual(reverse('admin:index'), '/' + settings.ADMIN_PATH)
