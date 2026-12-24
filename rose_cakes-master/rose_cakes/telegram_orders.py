"""Many orders, one message: a short list with a button per order, and a 'what to bake' total."""
from collections import OrderedDict
from datetime import datetime, timedelta

from django.utils import timezone

from . import telegram_alerts as tg
from .capacity import booked, daily_limit
from .models import Order

CALLBACKS = ('ol', 'oo', 'obake')  # list page, open one order, baking list
PER_PAGE = 8
ICON = {'pending': '🕐', 'confirmed': '✅', 'processing': '👩‍🍳', 'ready_for_pickup': '📦', 'picked_up': '🎉'}
VIEWS = {'w': '⏳ <b>Waiting for your answer</b> · മറുപടി നൽകൂ',
         't': '📋 <b>Today &amp; tomorrow</b> · ഇന്ന്/നാളെ',
         'a': '🗂 <b>All open orders</b> · എല്ലാ ഓർഡറുകളും'}


def day_view(start, end):
    """View key for chosen days, short enough for a Telegram button: 'd20261226-20261227'."""
    return f'd{start:%Y%m%d}-{end:%Y%m%d}'


def view_days(view):
    """(start, end) for a day view, or None for the fixed lists. Raises ValueError for anything else."""
    if view in VIEWS:
        return None
    if not view.startswith('d'):
        raise ValueError(view)
    start, end = (datetime.strptime(x, '%Y%m%d').date() for x in view[1:].split('-'))
    return start, end


def title(view):
    days = view_days(view)
    if not days:
        return VIEWS[view]
    start, end = days
    today = timezone.localdate()
    word = {today: 'Today · ഇന്ന് · ', today + timedelta(days=1): 'Tomorrow · നാളെ · '}.get(start, '')
    return f"📅 <b>{word}{start:%a %d %b}</b>" if start == end else f"📅 <b>{start:%a %d %b} – {end:%a %d %b}</b>"


def orders_for(view):
    days = view_days(view)
    if days:
        return Order.objects.exclude(status='cancelled').filter(pickup_date__range=days).order_by('pickup_date', 'id')
    qs = Order.objects.exclude(status__in=['cancelled', 'picked_up'])
    if view == 'w':
        qs = qs.filter(status='pending')
    elif view == 't':
        qs = qs.filter(pickup_date__lte=timezone.localdate() + timedelta(days=1))
    return qs.order_by('pickup_date', 'id')


def list_message(view, page=0):
    """(text, buttons) for one page of a list."""
    qs = orders_for(view)
    total = qs.count()
    pages = max(1, -(-total // PER_PAGE))
    page = min(max(page, 0), pages - 1)
    lines = [f"{title(view)}: <b>{total}</b>"]
    shown = qs.prefetch_related('items__cake')[page * PER_PAGE:(page + 1) * PER_PAGE]
    days = view_days(view)
    if days:  # say what was ordered, so she need not open each one
        if days[0] == days[1]:
            lines.append(f"🧁 {booked(*days).get(days[0], 0)} of {daily_limit()} cakes booked · ബുക്ക് ചെയ്തത്")
        for o in shown:
            cakes = ', '.join(f"{i.quantity} × {tg.esc(i.product_name or i.cake.name)}"
                              + (f" {tg.esc(_options(i.variant_description))}" if _options(i.variant_description) else '')
                              for i in o.items.all())
            lines.append(f"{ICON.get(o.status, '')} <b>{tg.esc(o.customer_name)}</b> · {cakes}")
    if total:
        lines += [tg.LINE, 'Tap an order to open it · തുറക്കാൻ അമർത്തുക']
        if view != 'w':
            lines.append('🕐 waiting   ✅ accepted   📦 ready')
    else:
        lines.append('Nothing here now 👍 · ഇപ്പോൾ ഒന്നുമില്ല')
    if pages > 1:
        lines.append(f"Page {page + 1} of {pages}")
    rows = [[{'text': f"{ICON.get(o.status, '')} {o.pickup_date:%a %d %b} · {o.customer_name[:18]} · {tg.rs(o.total_amount)} · #{o.id}",
              'callback_data': f'oo:{view}:{page}:{o.id}'}] for o in shown]
    move = []
    if page > 0:
        move.append({'text': '◀️ Before', 'callback_data': f'ol:{view}:{page - 1}'})
    if page < pages - 1:
        move.append({'text': 'More ▶️', 'callback_data': f'ol:{view}:{page + 1}'})
    if move:
        rows.append(move)
    last = [{'text': '🧁 What to bake · ഉണ്ടാക്കാൻ', 'callback_data': 'obake:0'}]
    if view != 'a':
        last.append({'text': '🗂 All · എല്ലാം', 'callback_data': 'ol:a:0'})
    rows.append(last)
    return '\n'.join(lines), {'inline_keyboard': rows}


def _options(text):
    """'1.00 kg / Flavour not specified / Not specified' -> '1.00 kg'"""
    return ' · '.join(p.strip() for p in (text or '').split('/') if p.strip() and 'not specified' not in p.lower())


def bake_message():
    """Accepted orders added up per pickup day, so she sees '3 × Plum cake' and not three orders."""
    lines = ['🧁 <b>What to bake</b> · ഉണ്ടാക്കേണ്ടവ', 'Accepted orders only · സ്വീകരിച്ചവ മാത്രം']
    days = OrderedDict()
    qs = (Order.objects.filter(status__in=['confirmed', 'processing']).order_by('pickup_date', 'id')
          .prefetch_related('items__cake'))
    for o in qs:
        day = days.setdefault(o.pickup_date, {'orders': 0, 'cakes': OrderedDict(), 'notes': []})
        day['orders'] += 1
        for it in o.items.all():
            name = ' · '.join(x for x in (it.product_name or it.cake.name, _options(it.variant_description)) if x)
            day['cakes'][name] = day['cakes'].get(name, 0) + it.quantity
            if it.cake_message:
                day['notes'].append(f"     ✍️ #{o.id} “{tg.esc(it.cake_message)}”")
    if not days:
        lines += [tg.LINE, 'Nothing to bake now 👍 · ഇപ്പോൾ ഒന്നുമില്ല']
    body = []
    for d, v in days.items():
        body += [tg.LINE, f"📅 <b>{d:%a %d %b}</b> · {v['orders']} order{'s' if v['orders'] > 1 else ''}"]
        body += [f"<b>{n} ×</b> {tg.esc(name)}" for name, n in v['cakes'].items()] + v['notes']
    for line in body:
        if sum(len(x) + 1 for x in lines) + len(line) > 3800:  # Telegram's limit is 4096
            lines.append('… more on later days')
            break
        lines.append(line)
    return '\n'.join(lines), {'inline_keyboard': [[{'text': '🗂 All orders · എല്ലാം', 'callback_data': 'ol:a:0'}]]}


def send(chat, message):
    text, markup = message
    tg.call('sendMessage', {'chat_id': chat, 'text': text, 'reply_markup': markup})


def _edit(cb, text, markup):
    msg = cb.get('message') or {}
    try:
        tg.call('editMessageText', {'chat_id': msg['chat']['id'], 'message_id': msg['message_id'],
                                    'text': text, 'reply_markup': markup})
    except Exception:
        pass  # Telegram refuses an edit that changes nothing


def back_row(message):
    """If this order was opened from a list, the row that leads back to it (and to the next waiting order)."""
    for row in ((message or {}).get('reply_markup') or {}).get('inline_keyboard', []):
        for b in row:
            if b.get('callback_data', '').startswith('ol:'):
                return nav_row(*b['callback_data'].split(':')[1:3])
    return None


def nav_row(view, page, current=None):
    row = [{'text': '⬅️ List · ലിസ്റ്റ്', 'callback_data': f'ol:{view}:{page}'}]
    if view == 'w':
        nxt = orders_for('w').exclude(id=current)
        nxt = nxt.filter(id__gt=current).order_by('id').first() or nxt.first() if current else nxt.first()
        if nxt:
            row.append({'text': f'Next · അടുത്തത് #{nxt.id} ➡️', 'callback_data': f'oo:w:{page}:{nxt.id}'})
    return row


def handle_callback(cb):
    """Returns the reply text."""
    chat = cb.get('message', {}).get('chat', {}).get('id')
    if not tg._chat_id() or str(chat) != tg._chat_id():
        return 'Not allowed.'
    kind, *args = cb.get('data', '').split(':')
    if kind == 'obake':
        _edit(cb, *bake_message())
        return '🧁'
    try:
        view, nums = args[0], [int(x) for x in args[1:]]
        view_days(view)
        if len(nums) != (1 if kind == 'ol' else 2):
            raise ValueError
    except (IndexError, ValueError):
        return 'Unknown button.'
    if kind == 'ol':
        _edit(cb, *list_message(view, nums[0]))
        return '📋'
    order = Order.objects.filter(id=nums[1]).first()
    if order is None:
        return 'Order not found.'
    markup = tg.buttons_for(order)
    markup['inline_keyboard'].append(nav_row(view, nums[0], order.id))
    _edit(cb, tg.order_text(order), markup)
    return f'#{order.id}'
