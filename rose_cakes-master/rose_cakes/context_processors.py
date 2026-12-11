from .models import SiteSettings, Season
from django.conf import settings as dj_settings
from django.conf import settings

def site_settings(request):
    """Context processor to add site settings to all templates"""
    return {'season': Season.current(), 'maps_url': 'https://www.google.com/maps/place/Rose+Cakes/@9.9497168,76.2452862,17z/data=!4m2!3m1!1s0x3b086d643293acb7:0x9b90d4484d788523', 'google_rating': '4.6', 'google_review_count': 11, 'site_settings': SiteSettings.get_settings(),
            'development_store': settings.DEBUG and getattr(settings, 'ISOLATED_REBUILD', False),
            'cart_count': sum(item['quantity'] for item in request.session.get('cart_v2', {}).values())}
