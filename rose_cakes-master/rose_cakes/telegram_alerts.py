"""Telegram alerts for new orders, with Accept/Reject buttons for the owner."""
import json
import re
import urllib.parse
import urllib.request

from django.conf import settings
from django.db import transaction

from .models import Order

API = 'https://api.telegram.org/bot{token}/{method}'


def _token():
    return getattr(settings, 'TELEGRAM_BOT_TOKEN', '') or ''


def _chat_id():
    return str(getattr(settings, 'TELEGRAM_CHAT_ID', '') or '')


def call(method, payload=None, timeout=15):
    token = _token()
    if not token:
        return None
    req = urllib.request.Request(
        API.format(token=token, method=method),
        data=json.dumps(payload or {}).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def order_text(order):
    lines = [f"🎂 New order #{order.id}", f"Name: {order.customer_name}",
             f"WhatsApp: {order.whatsapp_number or '-'}", f"Email: {order.customer_email}",
             f"Pickup: {order.pickup_date:%a %d %b %Y}", ""]
    for item in order.items.all():
        name = item.product_name or item.cake.name
        extra = f" ({item.variant_description})" if item.variant_description else ''
        lines.append(f"• {item.quantity} × {name}{extra}")
        if item.cake_message:
            lines.append(f"   Message: {item.cake_message}")
    lines += ["", f"Total: ₹{order.total_amount}"]
    return "\n".join(lines)


def send_new_order_alert(order):
    if not _token() or not _chat_id():
        return
    try:
        call('sendMessage', {
            'chat_id': _chat_id(),
            'text': order_text(order),
            'reply_markup': {'inline_keyboard': [[
                {'text': '✅ Accept', 'callback_data': f'accept:{order.id}'},
                {'text': '❌ Reject', 'callback_data': f'reject:{order.id}'},
            ]]},
        })
    except Exception:
        pass  # an alert failure must never block checkout


def whatsapp_link(order):
    """wa.me link with a ready message to the customer, or None if no usable number."""
    digits = re.sub(r'\D', '', order.whatsapp_number or '')
    if len(digits) == 10:
        digits = '91' + digits
    elif len(digits) == 11 and digits.startswith('0'):
        digits = '91' + digits[1:]
    if len(digits) < 11:
        return None
    if order.status == 'confirmed':
        text = (f"Hi {order.customer_name}, your Rose Cakes order #{order.id} is confirmed. "
                f"Pickup on {order.pickup_date:%a %d %b}. Total ₹{order.total_amount}, pay at pickup. Thank you!")
    else:
        text = (f"Hi {order.customer_name}, sorry, we can't take your Rose Cakes order #{order.id} "
                f"for {order.pickup_date:%a %d %b}. Please message us to choose another date.")
    return f"https://wa.me/{digits}?text={urllib.parse.quote(text)}"


def handle_callback(callback):
    """Apply an Accept/Reject press. Returns the reply text shown to the owner."""
    chat = str(callback.get('message', {}).get('chat', {}).get('id', ''))
    if not _chat_id() or chat != _chat_id():
        return 'Not allowed.'
    try:
        action, raw_id = callback.get('data', '').split(':', 1)
        order_id = int(raw_id)
    except ValueError:
        return 'Unknown button.'
    new_status = {'accept': 'confirmed', 'reject': 'cancelled'}.get(action)
    if not new_status:
        return 'Unknown button.'
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(id=order_id).first()
        if order is None:
            return 'Order not found.'
        if order.status != 'pending':
            return f'Order #{order.id} is already {order.get_status_display()}.'
        order.status = new_status
        order.save(update_fields=['status', 'updated_at'])
    from .notifications import notify_user_order_status
    try:
        notify_user_order_status(order)
    except Exception:
        pass
    callback['_order'] = order
    return f"Order #{order.id} {'ACCEPTED ✅' if action == 'accept' else 'REJECTED ❌'}"


def send_class_enquiry_alert(enquiry):
    if not _token() or not _chat_id():
        return
    text = "\n".join([
        "👩‍🍳 New baking class enquiry",
        f"Class: {enquiry.baking_class or 'Not sure yet'}",
        f"Name: {enquiry.name}",
        f"Phone: {enquiry.phone}",
        f"People: {enquiry.people}",
        f"Message: {enquiry.message or '-'}",
    ])
    try:
        call('sendMessage', {'chat_id': _chat_id(), 'text': text})
    except Exception:
        pass
