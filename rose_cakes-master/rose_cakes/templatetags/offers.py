from django import template

register = template.Library()


@register.filter
def offer_pct(cake, offer_map):
    """Best running % off for this cake (its own offer or an all-cakes offer), or None."""
    if not offer_map:
        return None
    best = max(offer_map.get(cake.id, 0), offer_map.get('all', 0))
    return best or None


@register.filter
def num(value):
    """0.50 -> 0.5, 750.00 -> 750"""
    from decimal import Decimal
    return f"{Decimal(str(value)).normalize():f}"


@register.filter
def ends_text(when):
    """Offer end time -> 'Ends today' / 'Ends tomorrow' / 'Ends in 5 days'."""
    from django.utils import timezone
    days = (timezone.localtime(when).date() - timezone.localdate()).days
    if days <= 0:
        return 'Ends today!'
    if days == 1:
        return 'Ends tomorrow'
    return f'Ends in {days} days'
