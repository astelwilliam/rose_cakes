"""Telegram alerts for the owner (English + Malayalam), with buttons to move an order along."""
import json
import re
import urllib.parse
import urllib.request

from django.conf import settings
from django.db import transaction
from datetime import timedelta

from django.utils import timezone

from .models import Order
from .zone import place

API = 'https://api.telegram.org/bot{token}/{method}'

# button action -> (allowed current statuses, new status, reply text)
ACTIONS = {
    'accept': (('pending',), 'confirmed', 'ACCEPTED ✅ സ്വീകരിച്ചു'),
    'reject': (('pending',), 'cancelled', 'REJECTED ❌ നിരസിച്ചു'),
    'ready': (('confirmed', 'processing'), 'ready_for_pickup', 'READY 🎂 തയ്യാർ'),
    'done': (('ready_for_pickup',), 'picked_up', 'PICKED UP 📦 കൈപ്പറ്റി'),
}


def _token():
    return getattr(settings, 'TELEGRAM_BOT_TOKEN', '') or ''


def _chat_id():
    return str(getattr(settings, 'TELEGRAM_CHAT_ID', '') or '')


def call(method, payload=None, timeout=15):
    token = _token()
    if not token:
        return None
    payload = dict(payload or {})
    if '<b>' in str(payload.get('text', '')) or '<b>' in str(payload.get('caption', '')):
        payload.setdefault('parse_mode', 'HTML')
    req = urllib.request.Request(
        API.format(token=token, method=method),
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


LINE = '────────────────'


def esc(v):
    import html
    return html.escape(str(v), quote=False)


def rs(n):
    """₹1880 instead of ₹1880.00."""
    from decimal import Decimal
    return f"₹{Decimal(str(n)).normalize():f}"


STATUS_LINE = {
    'pending': '🕐 <b>Waiting for you</b> · മറുപടി നൽകൂ',
    'confirmed': '✅ <b>Accepted</b> · സ്വീകരിച്ചു',
    'processing': '👩‍🍳 <b>Baking</b> · ഉണ്ടാക്കുന്നു',
    'ready_for_pickup': '📦 <b>Ready for pickup</b> · തയ്യാർ',
    'picked_up': '🎉 <b>Picked up</b> · കൈപ്പറ്റി',
    'cancelled': '❌ <b>Cancelled</b> · റദ്ദാക്കി',
}


def order_text(order):
    lines = [f"🎂 <b>NEW ORDER #{order.id}</b> · പുതിയ ഓർഡർ", LINE,
             f"👤 <b>{esc(order.customer_name)}</b> · {esc(order.whatsapp_number or '-')}",
             f"📅 Pickup <b>{order.pickup_date:%a %d %b}</b> · എടുക്കൽ"]
    if order.pincode:
        lines.append(f"📍 {esc(place(order.pincode))}")
    lines.append(LINE)
    for item in order.items.all():
        name = item.product_name or item.cake.name
        extra = f" · {esc(item.variant_description)}" if item.variant_description else ''
        lines.append(f"<b>{item.quantity} × {esc(name)}</b>{extra}")
        if item.cake_message:
            lines.append(f"     ✍️ “{esc(item.cake_message)}”")
    lines.append(LINE)
    if order.discount_amount:
        lines.append(f"Price {rs(order.total_amount + order.discount_amount)}")
        if order.special_offer_id:
            lines.append(f"🎁 {esc(order.special_offer.title)} · ഓഫർ")
        if order.coupon_id:
            lines.append(f"🏷️ Coupon {esc(order.coupon.code)} ({order.coupon.discount_percentage:g}%) · കൂപ്പൺ")
        lines.append(f"Discount −{rs(order.discount_amount)} · കിഴിവ്")
    lines += [f"💰 <b>Total {rs(order.total_amount)}</b> · pay at pickup", LINE,
              STATUS_LINE.get(order.status, esc(order.get_status_display()))]
    return "\n".join(lines)


def whatsapp_link(order):
    """wa.me link with a ready message to the customer, or None if no usable number."""
    digits = re.sub(r'\D', '', order.whatsapp_number or '')
    if len(digits) == 10:
        digits = '91' + digits
    elif len(digits) == 11 and digits.startswith('0'):
        digits = '91' + digits[1:]
    if len(digits) < 11:
        return None
    day = f"{order.pickup_date:%a %d %b}"
    texts = {
        'confirmed': (f"Hi {order.customer_name}, your Rose Cakes order #{order.id} is confirmed. "
                      f"Pickup on {day}. Total ₹{order.total_amount}, pay at pickup. Thank you!\n"
                      f"നിങ്ങളുടെ ഓർഡർ സ്ഥിരീകരിച്ചു. {day} എടുക്കാം. നന്ദി!"),
        'cancelled': (f"Hi {order.customer_name}, sorry, we can't take your Rose Cakes order #{order.id} "
                      f"for {day}. Please message us to choose another date.\n"
                      f"ക്ഷമിക്കണം, ഈ ദിവസം ഓർഡർ എടുക്കാൻ കഴിയില്ല. മറ്റൊരു ദിവസം തിരഞ്ഞെടുക്കാൻ മെസ്സേജ് ചെയ്യൂ."),
        'ready_for_pickup': (f"Hi {order.customer_name}, your Rose Cakes order #{order.id} is ready for pickup! "
                             f"Total ₹{order.total_amount}.\nനിങ്ങളുടെ കേക്ക് തയ്യാറാണ്, വന്ന് എടുക്കാം!"),
    }
    text = texts.get(order.status)
    if not text:
        return None
    return f"https://wa.me/{digits}?text={urllib.parse.quote(text)}"


def buttons_for(order):
    """Inline keyboard for the order's current status."""
    rows = []
    if order.status == 'pending':
        rows.append([{'text': '✅ Accept · സ്വീകരിക്കുക', 'callback_data': f'accept:{order.id}'},
                     {'text': '❌ Reject · നിരസിക്കുക', 'callback_data': f'reject:{order.id}'}])
    link = whatsapp_link(order)
    if link:
        rows.append([{'text': '💬 WhatsApp', 'url': link}])
    if order.status in ('confirmed', 'processing'):
        rows.append([{'text': '🎂 Ready · തയ്യാർ', 'callback_data': f'ready:{order.id}'}])
    elif order.status == 'ready_for_pickup':
        rows.append([{'text': '📦 Picked up · കൈപ്പറ്റി', 'callback_data': f'done:{order.id}'}])
    return {'inline_keyboard': rows}


def send_new_order_alert(order):
    if not _token() or not _chat_id():
        return
    try:
        call('sendMessage', {'chat_id': _chat_id(), 'text': order_text(order),
                             'reply_markup': buttons_for(order)})
    except Exception:
        pass  # an alert failure must never block checkout


def handle_callback(callback):
    """Apply a button press. Returns the reply text; stores the updated order in callback['_order']."""
    chat = str(callback.get('message', {}).get('chat', {}).get('id', ''))
    if not _chat_id() or chat != _chat_id():
        return 'Not allowed.'
    try:
        action, raw_id = callback.get('data', '').split(':', 1)
        order_id = int(raw_id)
    except ValueError:
        return 'Unknown button.'
    if action not in ACTIONS:
        return 'Unknown button.'
    allowed, new_status, reply = ACTIONS[action]
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(id=order_id).first()
        if order is None:
            return 'Order not found.'
        if order.status not in allowed:
            return f'Order #{order.id} is already {order.get_status_display()}.'
        order.status = new_status
        order.save(update_fields=['status', 'updated_at'])
    from .notifications import notify_user_order_status
    try:
        notify_user_order_status(order)
    except Exception:
        pass
    callback['_order'] = order
    return f"Order #{order.id} {reply}"


def send_admin_status_alert(order, by=''):
    """Tell the owner's Telegram that an order was changed in the admin page."""
    if not _token() or not _chat_id():
        return
    who = f" by {by}" if by else ''
    text = f"✏️ <b>Changed in admin{esc(who)}</b> · അഡ്മിനിൽ മാറ്റി\n\n{order_text(order)}"
    try:
        call('sendMessage', {'chat_id': _chat_id(), 'text': text, 'reply_markup': buttons_for(order)})
    except Exception:
        pass


def daily_summary_text(today=None):
    today = today or timezone.localdate()
    qs = Order.objects.exclude(status__in=['cancelled', 'picked_up'])
    pending = qs.filter(status='pending').count()
    to_bake = qs.filter(status__in=['confirmed', 'processing'], pickup_date__lte=today + timedelta(days=1))
    ready = qs.filter(status='ready_for_pickup').count()
    lines = ["☀️ <b>Good morning</b> · സുപ്രഭാതം", f"{today:%a %d %b}", LINE,
             f"🕐 Waiting for answer · മറുപടി: <b>{pending}</b>",
             f"🎂 Bake today/tomorrow · ഉണ്ടാക്കാൻ: <b>{to_bake.count()}</b>"]
    for o in to_bake.order_by('pickup_date')[:10]:
        lines.append(f"     #{o.id} {esc(o.customer_name)} · {o.pickup_date:%a %d}")
    lines.append(f"📦 Ready for pickup · തയ്യാർ: <b>{ready}</b>")
    from .models import CustomCakeRequest
    custom_new = CustomCakeRequest.objects.filter(status='new').count()
    if custom_new:
        lines.append(f"🎨 Custom to answer · കസ്റ്റം: <b>{custom_new}</b>")
    return "\n".join(lines)


def send_class_enquiry_alert(enquiry):
    if not _token() or not _chat_id():
        return
    text = "\n".join([
        "👩‍🍳 New baking class enquiry · പുതിയ ക്ലാസ് അന്വേഷണം",
        f"Class · ക്ലാസ്: {enquiry.baking_class or 'Not sure yet'}",
        f"Name · പേര്: {enquiry.name}",
        f"Phone · ഫോൺ: {enquiry.phone}",
        f"People · ആളുകൾ: {enquiry.people}",
        f"Message · സന്ദേശം: {enquiry.message or '-'}",
    ])
    try:
        call('sendMessage', {'chat_id': _chat_id(), 'text': text})
    except Exception:
        pass
