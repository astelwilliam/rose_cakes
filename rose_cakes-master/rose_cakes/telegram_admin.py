"""Owner menu in Telegram (English + Malayalam): orders and cakes, without the admin page."""
import re
import urllib.request
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.core.files.base import ContentFile
from django.db.models import Min
from django.utils import timezone

from . import telegram_alerts as tg
from .models import Cake, CakeVariant, Order

B_TODAY = '📋 Today & tomorrow · ഇന്ന്/നാളെ'
B_WAITING = '⏳ Waiting · കാത്തിരിക്കുന്നവ'
B_FIND = '🔎 Find order · ഓർഡർ തിരയുക'
B_CAKES = '🎂 Cakes · കേക്കുകൾ'
B_ADD = '➕ Add cake · കേക്ക് ചേർക്കുക'
B_CANCEL = '✖️ Cancel · റദ്ദാക്കുക'

MENU = {'keyboard': [[B_TODAY, B_WAITING], [B_FIND, B_CAKES], [B_ADD]], 'resize_keyboard': True, 'is_persistent': True}
CANCEL_KB = {'keyboard': [[B_CANCEL]], 'resize_keyboard': True}

# chat_id -> {'step': ..., ...}; one owner, one bot process, so memory is enough
STATE = {}


def say(chat, text, markup=None):
    payload = {'chat_id': chat, 'text': text}
    if markup:
        payload['reply_markup'] = markup
    tg.call('sendMessage', payload)


def is_owner(chat):
    return bool(tg._chat_id()) and str(chat) == tg._chat_id()


# ---------- orders ----------

def send_order(chat, order):
    say(chat, tg.order_text(order), tg.buttons_for(order))


def send_orders(chat, qs, empty):
    orders = list(qs[:10])
    if not orders:
        say(chat, empty, MENU)
        return
    for o in orders:
        send_order(chat, o)


def today_orders(chat):
    today = timezone.localdate()
    qs = (Order.objects.exclude(status__in=['cancelled', 'picked_up'])
          .filter(pickup_date__lte=today + timedelta(days=1)).order_by('pickup_date', 'id'))
    send_orders(chat, qs, 'No orders for today or tomorrow. · ഇന്നും നാളെയും ഓർഡറുകൾ ഇല്ല.')


def waiting_orders(chat):
    send_orders(chat, Order.objects.filter(status='pending').order_by('created_at'),
                'No orders waiting. · കാത്തിരിക്കുന്ന ഓർഡറുകൾ ഇല്ല.')


def find_order(chat, text):
    m = re.search(r'\d+', text)
    order = Order.objects.filter(id=int(m.group())).first() if m else None
    if order is None:
        say(chat, 'Order not found. Send the order number, like 12. · ഓർഡർ കണ്ടെത്തിയില്ല. നമ്പർ അയക്കൂ, ഉദാ: 12', CANCEL_KB)
        return False
    send_order(chat, order)
    return True


# ---------- cakes ----------

def cake_list(chat):
    cakes = Cake.objects.filter(is_demo=False).order_by('-active', 'name')
    if not cakes:
        say(chat, 'No cakes yet. · കേക്കുകൾ ഇല്ല.', MENU)
        return
    rows = [[{'text': f"{'🟢' if c.active else '⚪'} {c.name}", 'callback_data': f'cake:{c.id}'}] for c in cakes]
    say(chat, 'Tap a cake. 🟢 = on the menu, ⚪ = hidden.\nഒരു കേക്ക് തൊടൂ. 🟢 = മെനുവിൽ ഉണ്ട്, ⚪ = മറച്ചു.',
        {'inline_keyboard': rows})


def cake_text(cake):
    lines = [f"🎂 {cake.name}",
             ('🟢 On the menu · മെനുവിൽ ഉണ്ട്' if cake.active else '⚪ Hidden · മറച്ചിരിക്കുന്നു'), '']
    for v in cake.variants.all():
        lines.append(f"• {v.weight:g} kg — ₹{v.price:g}{'' if v.available else ' (off)'}")
    return '\n'.join(lines)


def cake_buttons(cake):
    rows = [[{'text': f"✏️ ₹ {v.weight:g} kg · വില മാറ്റുക", 'callback_data': f'price:{v.id}'}]
            for v in cake.variants.all()]
    if cake.active:
        rows.append([{'text': '⚪ Hide (sold out) · മറയ്ക്കുക', 'callback_data': f'cakeoff:{cake.id}'}])
    else:
        rows.append([{'text': '🟢 Show on menu · മെനുവിൽ കാണിക്കുക', 'callback_data': f'cakeon:{cake.id}'}])
    return {'inline_keyboard': rows}


def send_cake(chat, cake):
    say(chat, cake_text(cake), cake_buttons(cake))


def refresh_cake_price(cake):
    low = cake.variants.aggregate(m=Min('price'))['m']
    if low is not None:
        cake.price = low
        cake.save(update_fields=['price'])


def parse_money(text):
    try:
        value = Decimal(re.sub(r'[^\d.]', '', text))
    except InvalidOperation:
        return None
    return value if value > 0 else None


def parse_sizes(text):
    """'0.5 450, 1 850' or one per line -> [(Decimal weight, Decimal price)]."""
    out = []
    for part in re.split(r'[,\n]+', text):
        nums = re.findall(r'\d+(?:\.\d+)?', part)
        if len(nums) >= 2:
            w, p = Decimal(nums[0]), Decimal(nums[1])
            if w > 0 and p > 0:
                out.append((w, p))
    return out


def download_photo(photos):
    """Biggest Telegram photo size -> bytes, or None."""
    if not photos:
        return None
    info = tg.call('getFile', {'file_id': photos[-1]['file_id']})
    path = (info or {}).get('result', {}).get('file_path')
    if not path:
        return None
    url = f'https://api.telegram.org/file/bot{tg._token()}/{path}'
    with urllib.request.urlopen(url, timeout=30) as resp:
        return resp.read()


# ---------- entry points ----------

def handle_callback(cb):
    """Cake buttons. Returns reply text if handled, else None."""
    data = cb.get('data', '')
    if not data.split(':', 1)[0] in ('cake', 'cakeon', 'cakeoff', 'price'):
        return None
    chat = cb.get('message', {}).get('chat', {}).get('id')
    if not is_owner(chat):
        return 'Not allowed.'
    kind, raw = data.split(':', 1)
    try:
        obj_id = int(raw)
    except ValueError:
        return 'Unknown button.'
    if kind == 'price':
        v = CakeVariant.objects.select_related('cake').filter(id=obj_id).first()
        if v is None:
            return 'Not found.'
        STATE[str(chat)] = {'step': 'price', 'variant': v.id}
        say(chat, f"New price for {v.cake.name} {v.weight:g} kg? Now ₹{v.price:g}. Send only the number.\n"
                  f"പുതിയ വില അയക്കൂ (ഇപ്പോൾ ₹{v.price:g}). നമ്പർ മാത്രം.", CANCEL_KB)
        return 'Send the new price · പുതിയ വില അയക്കൂ'
    cake = Cake.objects.filter(id=obj_id, is_demo=False).first()
    if cake is None:
        return 'Not found.'
    if kind in ('cakeon', 'cakeoff'):
        cake.active = kind == 'cakeon'
        cake.save(update_fields=['active'])
        msg = cb.get('message') or {}
        if msg.get('message_id'):
            tg.call('editMessageText', {'chat_id': chat, 'message_id': msg['message_id'],
                                        'text': cake_text(cake), 'reply_markup': cake_buttons(cake)})
        return 'Shown ✅ · കാണിക്കുന്നു' if cake.active else 'Hidden ✅ · മറച്ചു'
    send_cake(chat, cake)
    return cake.name


def handle_message(msg):
    """Owner text/photo messages. Returns True if handled."""
    chat = msg.get('chat', {}).get('id')
    if not is_owner(chat):
        return False
    key = str(chat)
    text = (msg.get('text') or msg.get('caption') or '').strip()
    state = STATE.get(key)

    if text in (B_CANCEL, '/cancel', '/menu') or text.startswith('/start'):
        STATE.pop(key, None)
        say(chat, 'Menu · മെനു 👇', MENU)
        return True
    if text == B_TODAY:
        STATE.pop(key, None); today_orders(chat); return True
    if text == B_WAITING:
        STATE.pop(key, None); waiting_orders(chat); return True
    if text == B_CAKES:
        STATE.pop(key, None); cake_list(chat); return True
    if text == B_FIND:
        STATE[key] = {'step': 'find'}
        say(chat, 'Send the order number, like 12. · ഓർഡർ നമ്പർ അയക്കൂ, ഉദാ: 12', CANCEL_KB)
        return True
    if text == B_ADD:
        STATE[key] = {'step': 'add_photo'}
        say(chat, 'Send a photo of the cake 📷 (or type "skip").\nകേക്കിന്റെ ഫോട്ടോ അയക്കൂ 📷 (ഇല്ലെങ്കിൽ "skip").', CANCEL_KB)
        return True

    step = (state or {}).get('step')
    if step == 'find':
        if find_order(chat, text):
            STATE.pop(key, None)
        return True
    if step == 'price':
        price = parse_money(text)
        if price is None:
            say(chat, 'Send only a number, like 450. · നമ്പർ മാത്രം അയക്കൂ, ഉദാ: 450', CANCEL_KB)
            return True
        v = CakeVariant.objects.select_related('cake').get(id=state['variant'])
        v.price = price
        v.save(update_fields=['price'])
        refresh_cake_price(v.cake)
        STATE.pop(key, None)
        say(chat, f"✅ Price changed · വില മാറ്റി: {v.cake.name} {v.weight:g} kg = ₹{price:g}", MENU)
        send_cake(chat, v.cake)
        return True
    if step == 'add_photo':
        photo = None
        if msg.get('photo'):
            try:
                photo = download_photo(msg['photo'])
            except Exception:
                photo = None
            if photo is None:
                say(chat, 'Could not get the photo, try again. · ഫോട്ടോ കിട്ടിയില്ല, വീണ്ടും അയക്കൂ.', CANCEL_KB)
                return True
        elif text.lower() != 'skip':
            say(chat, 'Send a photo, or type "skip". · ഫോട്ടോ അയക്കൂ, അല്ലെങ്കിൽ "skip".', CANCEL_KB)
            return True
        STATE[key] = {'step': 'add_name', 'photo': photo}
        say(chat, 'Cake name? · കേക്കിന്റെ പേര്?', CANCEL_KB)
        return True
    if step == 'add_name':
        if not text:
            say(chat, 'Type the cake name. · പേര് ടൈപ്പ് ചെയ്യൂ.', CANCEL_KB)
            return True
        state.update(step='add_sizes', name=text[:200])
        say(chat, 'Sizes and prices: kg then ₹, comma between.\nExample: 0.5 450, 1 850\n'
                  'വലിപ്പവും വിലയും: kg പിന്നെ ₹. ഉദാ: 0.5 450, 1 850', CANCEL_KB)
        return True
    if step == 'add_sizes':
        sizes = parse_sizes(text)
        if not sizes:
            say(chat, 'Example: 0.5 450, 1 850 · ഉദാ: 0.5 450, 1 850', CANCEL_KB)
            return True
        cake = Cake.objects.create(name=state['name'], description=state['name'], price=min(p for _, p in sizes),
                                   weight=sizes[0][0], active=True, lead_time_hours=24)
        if state.get('photo'):
            cake.image.save(f'cake-{cake.id}.jpg', ContentFile(state['photo']), save=True)
        for w, p in sizes:
            CakeVariant.objects.get_or_create(cake=cake, weight=w, flavour='', egg_option='unspecified',
                                              defaults={'sku': f'RC-{cake.id}-{w}', 'price': p})
        STATE.pop(key, None)
        say(chat, f"✅ Added to the menu · മെനുവിൽ ചേർത്തു: {cake.name}", MENU)
        send_cake(chat, cake)
        return True

    if re.fullmatch(r'#?\d+', text):
        find_order(chat, text)
        return True
    say(chat, 'Use the menu below 👇 · താഴെയുള്ള മെനു ഉപയോഗിക്കൂ', MENU)
    return True
