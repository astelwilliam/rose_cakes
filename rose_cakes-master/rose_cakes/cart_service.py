"""Session cart with server prices and explicit acceptance of catalogue changes."""
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core import signing
from django.db.models import F
from django.utils import timezone

from .models import CakeVariant, Coupon, SpecialOffer

MAX_QUANTITY = 20
CART_KEY = 'cart_v2'
QUOTE_SALT = 'rose-cakes.variant-quote'


def variant_label(variant):
    # Leave out what is not filled in, so customers never read "Not specified".
    egg = '' if variant.egg_option == 'unspecified' else variant.get_egg_option_display()
    return ' / '.join(x for x in (f'{variant.weight} kg', variant.flavour, egg) if x)


def snapshot(variant):
    return {'id': variant.pk, 'name': variant.cake.name, 'price': str(variant.price), 'options': variant_label(variant)}


def quote(variant):
    return signing.dumps(snapshot(variant), salt=QUOTE_SALT)


def matches_quote(token, variant):
    try:
        return signing.loads(token, salt=QUOTE_SALT) == snapshot(variant)
    except (signing.BadSignature, TypeError, ValueError):
        return False


def visible_products(queryset):
    queryset = queryset.filter(active=True)
    if not (settings.DEBUG and getattr(settings, 'ISOLATED_REBUILD', False)):
        queryset = queryset.filter(is_demo=False)
    return queryset.prefetch_related('variants')


def available(variant):
    return variant.available and variant.cake.active and (
        not variant.cake.is_demo or (settings.DEBUG and getattr(settings, 'ISOLATED_REBUILD', False))
    )


def read_cart(request):
    stored = request.session.get(CART_KEY, {})
    variants = CakeVariant.objects.select_related('cake').in_bulk(
        item['variant_id'] for item in stored.values()
    )
    rows = []
    total = Decimal('0.00')
    for key, item in stored.items():
        variant = variants.get(item['variant_id'])
        previous = item['quote']
        current = snapshot(variant) if variant else previous
        problem = ''
        if not variant or not available(variant):
            problem = 'This option is no longer available. Remove it and choose another cake or option.'
        elif current != previous:
            problem = 'The price or product options changed. Review the current details and accept them to continue.'
        subtotal = Decimal(current['price']) * item['quantity']
        total += subtotal
        rows.append({
            'key': key, 'variant': variant, 'cake': variant.cake if variant else None,
            'name': current['name'], 'options': current['options'], 'price': Decimal(current['price']),
            'previous_price': previous['price'], 'quantity': item['quantity'], 'message': item['message'],
            'subtotal': subtotal, 'problem': problem, 'can_update': bool(variant and available(variant)),
            'changed': current != previous, 'quote_token': quote(variant) if variant else '',
        })
    # Old carts remain visible, but must never silently choose a variant for the customer.
    for cake_id, quantity in request.session.get('cart', {}).items():
        rows.append({'key': f'legacy-{cake_id}', 'name': 'Item from your previous cart',
                     'quantity': quantity, 'problem': 'Choose an explicit option from the menu before adding this cake again.',
                     'can_update': False, 'legacy': True})
    return {'cart_items': rows, 'total': total, 'blocked': not rows or any(row['problem'] for row in rows)}


def offer_base(offer, total, items):
    """Amount an offer applies to: whole cart, or only its chosen cakes."""
    cake_ids = {c.id for c in offer.cakes.all()}
    if not cake_ids:
        return total
    return sum((row['subtotal'] for row in items or [] if row.get('cake') and row['cake'].id in cake_ids),
               Decimal('0.00'))


def discount_summary(total, code='', items=None):
    """One best discount, shared by cart and the existing checkout."""
    now = timezone.now()
    offer, coupon = None, None
    amount = Decimal('0.00')
    for candidate in SpecialOffer.objects.filter(active=True, valid_from__lte=now, valid_until__gte=now).prefetch_related('cakes'):
        base = offer_base(candidate, total, items)
        if not base:
            continue
        value = max(Decimal('0.00'), min(base, candidate.get_discount_amount(base)))
        if value > amount:
            offer, amount = candidate, value
    error = ''
    if code:
        candidate = Coupon.objects.filter(code=code.upper(), active=True, valid_from__lte=now,
                                          valid_until__gte=now, used_count__lt=F('usage_limit')).first()
        if candidate:
            value = max(Decimal('0.00'), min(total, total * candidate.discount_percentage / 100))
            if value >= amount:
                coupon, offer, amount = candidate, None, value
        else:
            error = 'That coupon is invalid, expired or fully used.'
    amount = amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return {'discount_amount': amount, 'final_total': total - amount, 'applied_offer': offer,
            'coupon': coupon, 'coupon_error': error, 'coupon_code': code}
