"""robots.txt and sitemap.xml for search engines."""
from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.utils.html import escape

from .cart_service import visible_products
from .models import Cake


def robots_txt(request):
    if settings.DEBUG:
        body = 'User-agent: *\nDisallow: /\n'
    else:
        body = ('User-agent: *\nDisallow: /cart/\nDisallow: /checkout/\nDisallow: /login/\n'
                'Disallow: /register/\nDisallow: /order-history/\nDisallow: /store-admin/\n'
                f'Disallow: /{settings.ADMIN_PATH}\n'
                f'Sitemap: {request.build_absolute_uri(reverse("sitemap"))}\n')
    return HttpResponse(body, content_type='text/plain')


def sitemap_xml(request):
    urls = [reverse('homepage'), reverse('catalog'), reverse('classes'),
            reverse('terms_conditions'), reverse('privacy_policy')]
    urls += [reverse('cake_detail', args=[c.id]) for c in visible_products(Cake.objects.all())]
    items = ''.join(f'<url><loc>{escape(request.build_absolute_uri(u))}</loc></url>' for u in urls)
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>')
    return HttpResponse(xml, content_type='application/xml')
