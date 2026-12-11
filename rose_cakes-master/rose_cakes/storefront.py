import secrets

from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Min, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .cart_service import (CART_KEY, MAX_QUANTITY, available, discount_summary,
                           matches_quote, quote, read_cart, snapshot, visible_products)
from .models import Cake, CakeVariant, Category, SiteSettings


class CartItemForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=MAX_QUANTITY, initial=1)
    message = forms.CharField(max_length=100, required=False, label='Message on the cake')


def product_list():
    return visible_products(Cake.objects.all()).annotate(
        from_price=Min('variants__price', filter=Q(variants__available=True))
    ).select_related('category')


def homepage(request):
    cakes = product_list().filter(featured=True).order_by('name')[:3]
    from .models import Testimonial
    return render(request, 'rose_cakes/homepage.html', {'featured_cakes': cakes,
                  'testimonials': Testimonial.objects.filter(is_published=True)[:6]})


def catalog(request):
    category = request.GET.get('category', '')
    if category and (not category.isascii() or not category.isdecimal() or len(category) > 19 or not 0 < int(category) <= 9223372036854775807):
        return HttpResponseBadRequest('Invalid category. Return to the menu and choose a category.')
    query = request.GET.get('q', '').strip()[:200]
    on_offer = request.GET.get('offer') == '1'
    all_cakes = product_list()
    cakes = all_cakes
    if category:
        cakes = cakes.filter(category_id=category)
    if on_offer:
        from .context_processors import live_offers
        _, offer_map = live_offers()
        if 'all' not in offer_map:
            cakes = cakes.filter(id__in=[k for k in offer_map if k != 'all'])
    if query:
        for word in query.split()[:5]:
            cakes = cakes.filter(Q(name__icontains=word) | Q(description__icontains=word) | Q(category__name__icontains=word))
    page = Paginator(cakes.order_by('category__name', 'name', 'pk'), 24).get_page(request.GET.get('page'))
    categories = (Category.objects.filter(cake__in=all_cakes.values('pk')).annotate(n=Count('cake', distinct=True))
                  .filter(n__gt=0).order_by('name'))
    context = {'cakes': page, 'page_obj': page, 'categories': categories, 'selected_category': category,
               'query': query, 'on_offer': on_offer, 'total_cakes': all_cakes.count()}
    if request.headers.get('x-live-search') == '1':
        return render(request, 'rose_cakes/partials/catalog_results.html', context)
    return render(request, 'rose_cakes/catalog.html', context)


def detail_response(request, cake, form=None, status=200, selected_variant=''):
    variants = list(cake.variants.all())
    for variant in variants:
        variant.quote_token = quote(variant)
    return render(request, 'rose_cakes/cake_detail.html', {'cake': cake, 'variants': variants,
                  'form': form or CartItemForm(), 'selected_variant': str(selected_variant),
                  'has_available_variants': any(variant.available for variant in variants)}, status=status)


def cake_detail(request, cake_id):
    return detail_response(request, get_object_or_404(visible_products(Cake.objects.all()), pk=cake_id))


def add_item(request, cake_id, destination):
    cake = get_object_or_404(visible_products(Cake.objects.all()), pk=cake_id)
    form = CartItemForm(request.POST)
    variant_id = request.POST.get('variant', '')
    variant = None
    if variant_id.isascii() and variant_id.isdecimal() and len(variant_id) <= 19 and 0 < int(variant_id) <= 9223372036854775807:
        variant = cake.variants.filter(pk=int(variant_id)).first()
    valid = form.is_valid()
    if not variant or not available(variant):
        form.add_error(None, 'Choose an available cake option.')
    elif not matches_quote(request.POST.get(f'quote_{variant.pk}', ''), variant):
        form.add_error(None, 'The price or options changed. Review the details below and add the cake again.')
    if not valid or form.errors:
        return detail_response(request, cake, form, 400, variant_id)
    stored = request.session.get(CART_KEY, {})
    message = form.cleaned_data['message']
    existing = next((key for key, row in stored.items() if row['variant_id'] == variant.pk and row['message'] == message), None)
    quantity = form.cleaned_data['quantity'] + (stored[existing]['quantity'] if existing else 0)
    other_quantity = sum(row['quantity'] for key, row in stored.items() if key != existing
                         and row['variant_id'] == variant.pk and row['message'] == message)
    if quantity + other_quantity > MAX_QUANTITY:
        form.add_error('quantity', f'Your cart can contain at most {MAX_QUANTITY} of this option with the same message.')
        return detail_response(request, cake, form, 400, variant_id)
    # Do not implicitly accept changes on an existing line; the cart has its own review action.
    stored[existing or secrets.token_hex(8)] = {'variant_id': variant.pk, 'quantity': quantity,
        'message': message, 'quote': stored[existing]['quote'] if existing else snapshot(variant)}
    request.session[CART_KEY] = stored
    messages.success(request, f'{cake.name} added to your cart.')
    return redirect(destination)


@require_POST
def add_to_cart(request, cake_id):
    return add_item(request, cake_id, 'cart')


@require_POST
def buy_now(request, cake_id):
    return add_item(request, cake_id, 'checkout')


def cart(request):
    context = read_cart(request)
    context.update(discount_summary(context['total'], request.session.get('coupon_code', ''), context['cart_items']))
    return render(request, 'rose_cakes/cart.html', context)


@require_POST
def update_cart(request, key):
    stored = request.session.get(CART_KEY, {})
    if key not in stored:
        messages.error(request, 'That cart item no longer exists.')
        return redirect('cart')
    form = CartItemForm(request.POST)
    variant = CakeVariant.objects.select_related('cake').filter(pk=stored[key]['variant_id']).first()
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    elif not variant or not available(variant):
        messages.error(request, 'This option is no longer available. Remove it to continue.')
    elif not matches_quote(request.POST.get('quote', ''), variant):
        messages.error(request, 'The price or options changed again. Review the current details before updating.')
    else:
        # Merging messages must not bypass the per-option/message quantity limit.
        other_quantity = sum(row['quantity'] for other_key, row in stored.items()
                             if other_key != key and row['variant_id'] == variant.pk
                             and row['message'] == form.cleaned_data['message'])
        if other_quantity + form.cleaned_data['quantity'] > MAX_QUANTITY:
            messages.error(request, f'Maximum {MAX_QUANTITY} per option and cake message.')
            return redirect('cart')
        stored[key].update(quantity=form.cleaned_data['quantity'], message=form.cleaned_data['message'], quote=snapshot(variant))
        request.session[CART_KEY] = stored
        messages.success(request, 'Cart updated. Current price and options accepted.')
    return redirect('cart')


@require_POST
def remove_cart_item(request, key):
    if key.startswith('legacy-'):
        stored = request.session.get('cart', {})
        stored.pop(key[7:], None)
        request.session['cart'] = stored
    else:
        stored = request.session.get(CART_KEY, {})
        stored.pop(key, None)
        request.session[CART_KEY] = stored
    messages.success(request, 'Item removed from your cart.')
    return redirect('cart')


@require_POST
def apply_coupon(request):
    code = request.POST.get('coupon_code', '').strip().upper()[:20]
    cart_state = read_cart(request)
    summary = discount_summary(cart_state['total'], code, cart_state['cart_items'])
    if summary['coupon_error']:
        messages.error(request, summary['coupon_error'])
    else:
        if code:
            request.session['coupon_code'] = code
            messages.success(request, 'Coupon checked. Your total uses the best available discount.')
        else:
            request.session.pop('coupon_code', None)
            messages.success(request, 'Coupon removed.')
    return redirect('cart')
