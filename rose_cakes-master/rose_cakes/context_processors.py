from .models import SiteSettings, Season
from django.conf import settings as dj_settings
from django.conf import settings

def live_offers():
    """Running % offers and the best % per cake id ('all' = every cake)."""
    from django.utils import timezone
    from .models import SpecialOffer
    now = timezone.now()
    offers = list(SpecialOffer.objects.filter(active=True, valid_from__lte=now, valid_until__gte=now,
                                              discount_percentage__gt=0).prefetch_related('cakes').order_by('valid_until'))
    best = {}
    for o in offers:
        keys = [c.id for c in o.cakes.all()] or ['all']
        for k in keys:
            best[k] = max(best.get(k, 0), o.discount_percentage)
    return offers, best


def site_settings(request):
    """Context processor to add site settings to all templates"""
    offers, offer_map = live_offers()
    return {'live_offers': offers, 'offer_map': offer_map, 'season': Season.current(), 'maps_url': 'https://www.google.com/maps/place/Rose+Cakes/@9.9497168,76.2452862,17z/data=!4m2!3m1!1s0x3b086d643293acb7:0x9b90d4484d788523', 'google_rating': '4.6', 'google_review_count': 11, 'site_settings': SiteSettings.get_settings(),
            'development_store': settings.DEBUG and getattr(settings, 'ISOLATED_REBUILD', False),
            'cart_count': sum(item['quantity'] for item in request.session.get('cart_v2', {}).values())}
