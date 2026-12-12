from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Cake, Category, CakeVariant


class PolishTests(TestCase):
    def setUp(self):
        cat = Category.objects.create(name='Birthday')
        self.cake = Cake.objects.create(name='Plum test cake', description='Rich Kerala plum cake.', category=cat, price=500, active=True)
        CakeVariant.objects.create(cake=self.cake, weight=1, price=500, available=True)

    def test_pages_have_description_and_share_tags(self):
        for url in ('/', reverse('catalog'), reverse('classes')):
            html = self.client.get(url).content.decode()
            self.assertIn('<meta name="description"', html)
            self.assertIn('property="og:title"', html)

    def test_cake_page_description_uses_cake(self):
        html = self.client.get(reverse('cake_detail', args=[self.cake.id])).content.decode()
        self.assertIn('content="Plum test cake: Rich Kerala plum cake.', html)

    @override_settings(DEBUG=False)
    def test_friendly_404(self):
        r = self.client.get('/no-such-page/')
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, 'This page is not on the menu', status_code=404)

    def test_500_template_is_standalone(self):
        from django.template.loader import get_template
        self.assertIn('Something went wrong', get_template('500.html').render({}))

    def test_robots_blocks_everything_in_dev(self):
        self.assertContains(self.client.get('/robots.txt'), 'Disallow: /')

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
    def test_robots_and_sitemap_live(self):
        robots = self.client.get('/robots.txt').content.decode()
        self.assertIn('Disallow: /cart/', robots)
        self.assertIn('Sitemap: http://testserver/sitemap.xml', robots)
        sm = self.client.get('/sitemap.xml').content.decode()
        self.assertIn('<loc>http://testserver/catalog/</loc>', sm)

    def test_login_has_forgot_password_help(self):
        self.assertContains(self.client.get(reverse('login')), 'Forgot your password?')
