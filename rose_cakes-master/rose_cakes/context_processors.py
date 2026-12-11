from .models import SiteSettings, Season
from django.conf import settings

def site_settings(request):
    """Context processor to add site settings to all templates"""
    return {'season': Season.current(), 'site_settings': SiteSettings.get_settings(),
            'development_store': settings.DEBUG and getattr(settings, 'ISOLATED_REBUILD', False),
            'cart_count': sum(item['quantity'] for item in request.session.get('cart_v2', {}).values())}
