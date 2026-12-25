from django import forms
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.mail import send_mail
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.http import JsonResponse, Http404
from django.views.decorators.http import require_POST
from functools import wraps
import json
from .models import Cake, Order, OrderItem, Category, Coupon, SpecialOffer, SiteSettings
from .notifications import notify_admin_new_order, notify_user_order_status
from .telegram_alerts import send_new_order_alert
from datetime import timedelta
from django.db import transaction
from django.urls import reverse
from django.template.loader import render_to_string
from difflib import SequenceMatcher
from .capacity import check_day, daily_limit, free_days
from .zone import AREAS, check_pincode
from .cart_service import CART_KEY, read_cart, discount_summary, visible_products
# import razorpay # Removed Razorpay
# import stripe    # Uncomment when installing stripe

def homepage(request):
    featured_cakes = Cake.objects.filter(featured=True)
    special_offers = SpecialOffer.objects.filter(active=True, valid_from__lte=timezone.now(), valid_until__gte=timezone.now())
    site_settings = SiteSettings.get_settings()
    return render(request, 'rose_cakes/homepage.html', {'featured_cakes': featured_cakes, 'special_offers': special_offers, 'site_settings': site_settings})

def valid_category(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        value = request.GET.get('category', '')
        if value and (not value.isascii() or not value.isdecimal() or len(value) > 19 or not 0 < int(value) <= 9223372036854775807):
            return JsonResponse({'error': 'Invalid category.'}, status=400)
        return view(request, *args, **kwargs)
    return wrapped


@valid_category
def catalog(request):
    category_id = request.GET.get('category', '')

    cakes = Cake.objects.all()

    # Filter by category if selected
    if category_id:
        cakes = cakes.filter(category_id=category_id)

    # Sort cakes by category name, then cake name
    cakes = cakes.order_by('category__name', 'name')

    categories = Category.objects.all().order_by('name')

    return render(request, 'rose_cakes/catalog.html', {
        'cakes': cakes,
        'categories': categories,
        'selected_category': category_id
    })

def cake_detail(request, cake_id):
    cake = get_object_or_404(Cake, id=cake_id)
    return render(request, 'rose_cakes/cake_detail.html', {'cake': cake})

@require_POST
def add_to_cart(request, cake_id):
    cake = get_object_or_404(Cake, id=cake_id)
    cart = request.session.get('cart', {})

    if str(cake_id) in cart:
        cart[str(cake_id)] += 1
    else:
        cart[str(cake_id)] = 1

    request.session['cart'] = cart
    
    # If AJAX request, return JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        total_items = sum(cart.values())
        return JsonResponse({
            'success': True,
            'message': f'{cake.name} added to cart!',
            'total_items': total_items
        })
    
    messages.success(request, f'{cake.name} added to cart!')
    return redirect('cart')

@require_POST
def buy_now(request, cake_id):
    cake = get_object_or_404(Cake, id=cake_id)
    # Clear cart and add only this item
    request.session['cart'] = {str(cake_id): 1}
    messages.success(request, f'{cake.name} added to cart. Proceeding to checkout...')
    return redirect('checkout')

@require_POST
def remove_from_cart(request, cake_id):
    cart = request.session.get('cart', {})
    cake = get_object_or_404(Cake, id=cake_id)

    if str(cake_id) in cart:
        if cart[str(cake_id)] > 1:
            cart[str(cake_id)] -= 1
        else:
            del cart[str(cake_id)]

    request.session['cart'] = cart
    messages.success(request, f'{cake.name} removed from cart!')
    return redirect('cart')

def cart(request):
    cart = request.session.get('cart', {})
    cart_items = []
    total = 0
    total_items = 0

    for cake_id, quantity in cart.items():
        cake = get_object_or_404(Cake, id=cake_id)
        subtotal = cake.price * quantity
        total += subtotal
        total_items += quantity
        cart_items.append({
            'cake': cake,
            'quantity': quantity,
            'subtotal': subtotal,
            'total_price': subtotal  # Added for template compatibility
        })

    return render(request, 'rose_cakes/cart.html', {
        'cart': cart_items,  # Changed to 'cart' for template compatibility
        'cart_items': cart_items,
        'total': total,
        'total_items': total_items,
        'total_price': total,  # Added for template compatibility
        'final_total': total
    })

def earliest_pickup_date():
    return (timezone.localtime() + timedelta(hours=24)).date()


MAX_DAYS_AHEAD = 180  # the same as for custom cakes


class CheckoutForm(forms.Form):
    """Checks the customer's details. The page shows each message under its own box and keeps what was typed."""
    pincode = forms.CharField(required=False)
    name = forms.CharField(max_length=100, error_messages={
        'required': 'Please enter your name.', 'max_length': 'Please use a shorter name, up to 100 letters.'})
    email = forms.EmailField(max_length=254, error_messages={
        'required': 'Please enter your email address.', 'invalid': 'Please check your email address, like name@example.com.'})
    whatsapp_number = forms.CharField(required=False)
    pickup_date = forms.DateField(input_formats=['%Y-%m-%d'], error_messages={
        'required': 'Please choose a pickup date.', 'invalid': 'Please choose a pickup date from the calendar.'})

    def clean_pincode(self):
        pincode, error = check_pincode(self.cleaned_data['pincode'])
        if error:
            raise forms.ValidationError(error)
        return pincode

    def clean_whatsapp_number(self):
        number = self.cleaned_data['whatsapp_number']
        if not 10 <= sum(ch in '0123456789' for ch in number) <= 13 or len(number) > 20:
            raise forms.ValidationError('Please enter your full WhatsApp number, like 98470 12345, so we can confirm your order.')
        return number

    def clean_pickup_date(self):
        day = self.cleaned_data['pickup_date']
        if day < earliest_pickup_date():
            raise forms.ValidationError('Cakes are home-made to order: please choose a pickup date at least 24 hours from now.')
        if day > timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD):
            raise forms.ValidationError('Please choose a date within the next 6 months.')
        return day


def checkout(request):
    cart_state = read_cart(request)
    if cart_state['blocked']:
        messages.error(request, 'Review your cart before continuing. Remove unavailable items and accept any changed prices or options.')
        return redirect('cart')
    cart_items = cart_state['cart_items']
    total = cart_state['total']
    summary = discount_summary(total, request.session.get('coupon_code', ''), cart_items)
    if summary['coupon_error']:
        messages.error(request, summary['coupon_error'] + ' Remove or replace it in your cart.')
        return redirect('cart')
    final_total = summary['final_total']
    applied_offer = summary['applied_offer']
    coupon = summary['coupon']

    cakes = sum(item['quantity'] for item in cart_items)
    limit = daily_limit()
    if cakes > limit:
        messages.error(request, f'Every cake is baked by one person, so we can make at most {limit} cakes a day. '
                                f'Please keep up to {limit} cakes in one order, or message us on WhatsApp.')
        return redirect('cart')

    errors = {}
    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        errors = {field: messages_[0] for field, messages_ in form.errors.items()}
    if request.method == 'POST' and not errors:
        details = form.cleaned_data
        pickup_date = details['pickup_date']

        # Lock while checking, so two customers cannot both take the last place.
        with transaction.atomic():
            SiteSettings.objects.select_for_update().order_by('pk').first()
            date_error = check_day(pickup_date, cakes, earliest_pickup_date())
            if not date_error:
                if coupon:
                    coupon.used_count += 1
                    coupon.save(update_fields=['used_count'])

                order = Order.objects.create(
                    customer_name=details['name'],
                    customer_email=details['email'],
                    whatsapp_number=details['whatsapp_number'],
                    pincode=details['pincode'],
                    pickup_date=pickup_date,
                    total_amount=final_total,
                    user=request.user if request.user.is_authenticated else None,
                    coupon=coupon,
                    special_offer=applied_offer,
                    discount_amount=summary['discount_amount'],
                    status='pending' # Await admin acceptance
                )

                for item in cart_items:
                    OrderItem.objects.create(
                        order=order,
                        cake=item['cake'],
                        variant=item['variant'],
                        quantity=item['quantity'],
                        price=item['price'],
                        product_name=item['name'],
                        variant_description=item['options'],
                        cake_message=item['message'],
                    )

        if date_error:
            errors['pickup_date'] = date_error
        else:
            # Notify admin of new order
            try:
                notify_admin_new_order(order)
            except Exception:
                pass
            transaction.on_commit(lambda: send_new_order_alert(order))

            # Guest access is granted only through this server-controlled session.
            if order.user_id is None:
                request.session['guest_order_ids'] = (request.session.get('guest_order_ids', []) + [order.id])[-50:]

            # Clear cart
            request.session['cart'] = {}
            request.session[CART_KEY] = {}
            request.session.pop('coupon_code', None)

            return redirect('order_confirmation', order_id=order.id)

    first_free, full = free_days(earliest_pickup_date(), cakes)
    return render(request, 'rose_cakes/checkout.html', {
        'earliest_pickup': first_free or earliest_pickup_date(),
        'full_days': full,
        'limit': limit,
        'latest_pickup': timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD),
        'errors': errors,
        'first_error': next(iter(errors), ''),
        'areas': AREAS,
        'typed': request.POST,
        'cart_items': cart_items,
        'total': total,
        'final_total': final_total,
        **summary,
    })

def order_confirmation(request, order_id):
    order = get_object_or_404(Order, id=order_id)
    authenticated = request.user.is_authenticated
    owns_order = authenticated and order.user_id == request.user.id
    staff = authenticated and request.user.is_staff
    guest_access = order.user_id is None and order.id in request.session.get('guest_order_ids', [])
    if not (owns_order or staff or guest_access):
        raise Http404

    # Add subtotal to each order item for template display
    for item in order.items.all():
        item.subtotal = item.price * item.quantity

    return render(request, 'rose_cakes/order_confirmation.html', {'order': order})

@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'rose_cakes/order_history.html', {'orders': orders})

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Registration successful!')
            return redirect('homepage')
    else:
        form = UserCreationForm()
    return render(request, 'rose_cakes/register.html', {'form': form})

def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('homepage')
        else:
            messages.error(request, 'Invalid credentials!')
    return render(request, 'rose_cakes/login.html')

@require_POST
def user_logout(request):
    logout(request)
    return redirect('homepage')

@valid_category
def search(request):
    query = request.GET.get('q', '')
    category_id = request.GET.get('category', '')

    cakes = Cake.objects.all()

    if query:
        cakes = cakes.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query)
        )

    if category_id:
        cakes = cakes.filter(category_id=category_id)

    categories = Category.objects.all()

    return render(request, 'rose_cakes/search.html', {
        'cakes': cakes,
        'query': query,
        'categories': categories,
        'selected_category': category_id
    })

@valid_category
def search_suggestions(request):
    q = request.GET.get('q', '').strip()
    category_id = request.GET.get('category') or ''
    suggestions = []
    if q:
        base_qs = visible_products(Cake.objects.all())
        if category_id:
            base_qs = base_qs.filter(category_id=category_id)
        exact_first = list(base_qs.filter(name__istartswith=q)[:5])
        contains_next = list(base_qs.filter(name__icontains=q).exclude(id__in=[c.id for c in exact_first])[:5])
        by_category = list(base_qs.filter(category__name__icontains=q).exclude(id__in=[c.id for c in exact_first + contains_next])[:5])
        combined = exact_first + contains_next + by_category

        if not combined:
            # Fuzzy fallback using simple similarity
            names = list(base_qs.values('id', 'name'))
            scored = []
            for item in names:
                ratio = SequenceMatcher(None, q.lower(), item['name'].lower()).ratio()
                if ratio >= 0.5:
                    scored.append((ratio, item['id'], item['name']))
            scored.sort(reverse=True)
            for _, cid, cname in scored[:5]:
                suggestions.append({
                    'id': cid,
                    'name': cname,
                    'detail_url': reverse('cake_detail', args=[cid])
                })
        else:
            for cake in combined[:5]:
                suggestions.append({
                    'id': cake.id,
                    'name': cake.name,
                    'detail_url': reverse('cake_detail', args=[cake.id])
                })

    return JsonResponse({'suggestions': suggestions})

@valid_category
def search_results(request):
    q = request.GET.get('q', '').strip()
    category_id = request.GET.get('category') or ''
    cakes = visible_products(Cake.objects.all()).annotate(from_price=models.Min('variants__price', filter=Q(variants__available=True)))
    if category_id:
        cakes = cakes.filter(category_id=category_id)
    if q:
        cakes = cakes.filter(
            Q(name__icontains=q) | Q(description__icontains=q) | Q(category__name__icontains=q)
        )
    cakes = cakes.order_by('name')

    html = render_to_string('rose_cakes/partials/search_results.html', {
        'cakes': cakes,
    }, request=request)
    return JsonResponse({'html': html, 'count': cakes.count()})

@require_POST
def apply_coupon(request):
    if request.method == 'POST':
        coupon_code = request.POST.get('coupon_code', '').strip()
        try:
            coupon = Coupon.objects.get(
                code=coupon_code.upper(),
                active=True,
                valid_from__lte=timezone.now(),
                valid_until__gte=timezone.now(),
                used_count__lt=models.F('usage_limit')
            )
            request.session['coupon_code'] = coupon.code
            messages.success(request, f'Coupon {coupon.code} applied! {coupon.discount_percentage}% discount.')
        except Coupon.DoesNotExist:
            messages.error(request, 'Invalid or expired coupon code!')
    return redirect('cart')

def privacy_policy(request):
    return render(request, 'rose_cakes/privacy_policy.html')

def terms_conditions(request):
    return render(request, 'rose_cakes/terms_conditions.html')
