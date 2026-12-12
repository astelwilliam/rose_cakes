"""Owner menu in Telegram (English + Malayalam): orders and cakes, without the admin page."""
import re
import urllib.request
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.core.files.base import ContentFile
from django.db.models import Min
from django.utils import timezone

from . import telegram_alerts as tg
from .models import BakingClass, Cake, Category, CakeVariant, ClassEnquiry, ClassMedia, Coupon, Order, SpecialOffer

B_TODAY = '📋 Today & tomorrow · ഇന്ന്/നാളെ'
B_WAITING = '⏳ Waiting · കാത്തിരിക്കുന്നവ'
B_FIND = '🔎 Find order · ഓർഡർ തിരയുക'
B_CAKES = '🎂 Cakes · കേക്കുകൾ'
B_ADD = '➕ Add cake · കേക്ക് ചേർക്കുക'
B_OFFERS = '🎁 Offers · ഓഫറുകൾ'
B_COUPONS = '🏷️ Coupons · കൂപ്പണുകൾ'
B_CLASSES = '👩‍🍳 Classes · ക്ലാസുകൾ'
B_CANCEL = '✖️ Cancel · റദ്ദാക്കുക'
B_CUSTOM = '🎨 Custom cakes · കസ്റ്റം കേക്കുകൾ'

MENU = {'keyboard': [[B_TODAY, B_WAITING], [B_FIND, B_CAKES], [B_ADD, B_OFFERS], [B_COUPONS, B_CLASSES], [B_CUSTOM]], 'resize_keyboard': True, 'is_persistent': True}
CANCEL_KB = {'keyboard': [[B_CANCEL]], 'resize_keyboard': True}

# chat_id -> {'step': ..., ...}; one owner, one bot process, so memory is enough
STATE = {}


def fmt(n):
    """450.00 -> 450, 0.50 -> 0.5"""
    d = Decimal(str(n)).normalize()
    return f"{d:f}"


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
    lines = [f"🎂 {cake.name}", f"📂 {cake.category.name if cake.category else 'No category · വിഭാഗം ഇല്ല'}",
             ('🟢 On the menu · മെനുവിൽ ഉണ്ട്' if cake.active else '⚪ Hidden · മറച്ചിരിക്കുന്നു'), '']
    for v in cake.variants.all():
        lines.append(f"• {fmt(v.weight)} kg — ₹{fmt(v.price)}{'' if v.available else ' (off)'}")
    return '\n'.join(lines)


def cake_buttons(cake):
    rows = [[{'text': f"✏️ ₹ {fmt(v.weight)} kg · വില മാറ്റുക", 'callback_data': f'price:{v.id}'}]
            for v in cake.variants.all()]
    rows.append([{'text': f"📂 Category · വിഭാഗം: {cake.category.name if cake.category else '—'}",
                  'callback_data': f'catpick:{cake.id}'}])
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
    return download_file(photos[-1]['file_id']) if photos else None


def download_file(file_id):
    """Telegram file (bots may fetch up to 20 MB) -> bytes, or None."""
    info = tg.call('getFile', {'file_id': file_id})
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
    from . import telegram_custom
    if data.split(':', 1)[0] in telegram_custom.CALLBACKS:
        return telegram_custom.handle_callback(cb, STATE)
    if data.split(':', 1)[0] in ('catpick', 'setcat', 'catnew'):
        return category_callback(cb)
    if data.split(':', 1)[0] in STEP2_CALLBACKS:
        return step2_callback(cb)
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
        say(chat, f"New price for {v.cake.name} {fmt(v.weight)} kg? Now ₹{fmt(v.price)}. Send only the number.\n"
                  f"പുതിയ വില അയക്കൂ (ഇപ്പോൾ ₹{fmt(v.price)}). നമ്പർ മാത്രം.", CANCEL_KB)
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
    if msg.get('voice') or msg.get('audio'):
        from .telegram_voice import handle_voice
        STATE.pop(key, None)
        handle_voice(chat, msg)
        return True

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

    if text == B_OFFERS:
        STATE.pop(key, None); offer_list(chat); return True
    if text == B_COUPONS:
        STATE.pop(key, None); coupon_list(chat); return True
    if text == B_CLASSES:
        STATE.pop(key, None); class_menu(chat); return True
    if text == B_CUSTOM:
        from .telegram_custom import list_requests
        STATE.pop(key, None); list_requests(chat); return True

    step = (state or {}).get('step')
    if step == 'cq_price':
        from .telegram_custom import handle_price
        return handle_price(chat, STATE, text, MENU)
    if step and step.split('_')[0] in ('offer', 'coupon', 'class', 'gallery'):
        step2_message(chat, key, state, msg, text)
        return True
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
        say(chat, f"✅ Price changed · വില മാറ്റി: {v.cake.name} {fmt(v.weight)} kg = ₹{fmt(price)}", MENU)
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
        send_category_picker(chat, cake)
        return True
    if step == 'cat_new':
        name = text.strip()[:100]
        if not name:
            say(chat, 'Type the category name. · വിഭാഗത്തിന്റെ പേര് ടൈപ്പ് ചെയ്യൂ.', CANCEL_KB)
            return True
        cat = Category.objects.filter(name__iexact=name).first() or Category.objects.create(name=name)
        cake = Cake.objects.get(id=state['cake'])
        cake.category = cat
        cake.save(update_fields=['category'])
        STATE.pop(key, None)
        say(chat, f"✅ {cake.name} → 📂 {cat.name}", MENU)
        return True

    if re.fullmatch(r'#?\d+', text):
        find_order(chat, text)
        return True
    say(chat, 'Use the menu below 👇 · താഴെയുള്ള മെനു ഉപയോഗിക്കൂ', MENU)
    return True


# ---------- step 2: offers, coupons, classes ----------

STEP2_CALLBACKS = ('offcake', 'offcakeall', 'offcakedone', 'offernew', 'offeroff', 'couponnew', 'couponoff', 'enq', 'enqdone',
                   'classnew', 'classlist', 'classon', 'classoff', 'gallery')
SKIP = 'skip'


def ends_in(days):
    end = timezone.localdate() + timedelta(days=days)
    return timezone.make_aware(timezone.datetime.combine(end, timezone.datetime.max.time()))


def parse_int(text, low=1, high=100000):
    m = re.search(r'\d+', text)
    if not m:
        return None
    n = int(m.group())
    return n if low <= n <= high else None


def wa_link(phone):
    digits = re.sub(r'\D', '', phone or '')
    if len(digits) == 10:
        digits = '91' + digits
    elif len(digits) == 11 and digits.startswith('0'):
        digits = '91' + digits[1:]
    return f'https://wa.me/{digits}' if len(digits) >= 11 else None


def offer_list(chat):
    now = timezone.now()
    offers = SpecialOffer.objects.filter(active=True, valid_until__gte=now).order_by('valid_until')
    rows = [[{'text': f"⏹ Stop · നിർത്തുക: {o.title}", 'callback_data': f'offeroff:{o.id}'}] for o in offers]
    rows.append([{'text': '➕ New offer · പുതിയ ഓഫർ', 'callback_data': 'offernew:0'}])
    lines = ['🎁 Running offers · നടക്കുന്ന ഓഫറുകൾ'] + [
        f"• {o.title}: {fmt(o.discount_percentage)}% off · {offer_cakes_label(o)} · "
        f"till {timezone.localtime(o.valid_until):%d %b}"
        for o in offers] if offers else ['No offers running. · ഓഫറുകൾ ഇല്ല.']
    say(chat, '\n'.join(lines), {'inline_keyboard': rows})


def offer_cakes_label(offer):
    names = [c.name for c in offer.cakes.all()]
    return ', '.join(names) if names else 'all cakes · എല്ലാ കേക്കും'


def cake_picker(picks):
    rows = [[{'text': f"{'✅' if c.id in picks else '⬜'} {c.name}", 'callback_data': f'offcake:{c.id}'}]
            for c in Cake.objects.filter(is_demo=False, active=True).order_by('name')]
    rows.append([{'text': '🎂 All cakes · എല്ലാ കേക്കും', 'callback_data': 'offcakeall:0'}])
    rows.append([{'text': '➡️ Next · അടുത്തത്', 'callback_data': 'offcakedone:0'}])
    return {'inline_keyboard': rows}


PICK_TEXT = ('Which cakes? Tap to tick, then Next. Nothing ticked = all cakes.\n'
             'ഏതൊക്കെ കേക്കുകൾ? ടിക് ചെയ്ത് Next അമർത്തൂ. ഒന്നും ടിക് ഇല്ലെങ്കിൽ = എല്ലാ കേക്കും.')


def coupon_list(chat):
    coupons = Coupon.objects.filter(active=True, valid_until__gte=timezone.now()).order_by('valid_until')
    rows = [[{'text': f"⏹ Stop · നിർത്തുക: {c.code}", 'callback_data': f'couponoff:{c.id}'}] for c in coupons]
    rows.append([{'text': '➕ New coupon · പുതിയ കൂപ്പൺ', 'callback_data': 'couponnew:0'}])
    lines = ['🏷️ Active coupons · സജീവ കൂപ്പണുകൾ'] + [
        f"• {c.code}: {fmt(c.discount_percentage)}% off · used {c.used_count}/{c.usage_limit} · "
        f"till {timezone.localtime(c.valid_until):%d %b}" for c in coupons] if coupons else ['No coupons. · കൂപ്പണുകൾ ഇല്ല.']
    say(chat, '\n'.join(lines), {'inline_keyboard': rows})


def class_menu(chat):
    waiting = ClassEnquiry.objects.filter(handled=False).count()
    say(chat, '👩‍🍳 Baking classes · ബേക്കിംഗ് ക്ലാസുകൾ', {'inline_keyboard': [
        [{'text': f'📨 Enquiries · അന്വേഷണങ്ങൾ ({waiting})', 'callback_data': 'enq:0'}],
        [{'text': '📚 Classes · ക്ലാസുകൾ', 'callback_data': 'classlist:0'}],
        [{'text': '➕ Post a class · ക്ലാസ് ചേർക്കുക', 'callback_data': 'classnew:0'}],
        [{'text': '📷 Add gallery photo/video · ഫോട്ടോ/വീഡിയോ ചേർക്കുക', 'callback_data': 'gallery:0'}],
    ]})


def enquiry_text(e):
    return '\n'.join([f"📨 {e.name} · {e.phone}",
                      f"Class · ക്ലാസ്: {e.baking_class or 'Not sure yet'}",
                      f"People · ആളുകൾ: {e.people}",
                      f"Message · സന്ദേശം: {e.message or '-'}",
                      f"{timezone.localtime(e.created_at):%d %b %I:%M %p}"])


def enquiry_buttons(e):
    rows = []
    link = wa_link(e.phone)
    if link:
        rows.append([{'text': '💬 WhatsApp', 'url': link}])
    if not e.handled:
        rows.append([{'text': '✅ Done · കഴിഞ്ഞു', 'callback_data': f'enqdone:{e.id}'}])
    return {'inline_keyboard': rows}


def class_buttons(c):
    if c.is_published:
        return {'inline_keyboard': [[{'text': '⚪ Hide · മറയ്ക്കുക', 'callback_data': f'classoff:{c.id}'}]]}
    return {'inline_keyboard': [[{'text': '🟢 Show · കാണിക്കുക', 'callback_data': f'classon:{c.id}'}]]}


def class_text(c):
    price = f"₹{fmt(c.price)}" if c.price is not None else '-'
    return (f"{'🟢' if c.is_published else '⚪'} {c.title}\n{c.summary}\n"
            f"Price · ഫീസ്: {price}" + (f" · {c.duration}" if c.duration else ''))


def step2_callback(cb):
    chat = cb.get('message', {}).get('chat', {}).get('id')
    if not is_owner(chat):
        return 'Not allowed.'
    key = str(chat)
    kind, raw = cb.get('data', '').split(':', 1)
    try:
        obj_id = int(raw)
    except ValueError:
        return 'Unknown button.'
    if kind in ('offcake', 'offcakeall', 'offcakedone'):
        state = STATE.get(key) or {}
        if state.get('step') != 'offer_cakes':
            return 'Start a new offer first. · ആദ്യം പുതിയ ഓഫർ തുടങ്ങൂ.'
        picks = state.setdefault('cakes', [])
        if kind == 'offcake':
            picks.remove(obj_id) if obj_id in picks else picks.append(obj_id)
        elif kind == 'offcakeall':
            picks.clear()
        msg = cb.get('message') or {}
        if kind == 'offcakedone' or kind == 'offcakeall':
            state['step'] = 'offer_percent'
            names = ', '.join(Cake.objects.filter(id__in=picks).values_list('name', flat=True)) or 'all cakes · എല്ലാ കേക്കും'
            say(chat, f"Cakes · കേക്കുകൾ: {names}\n\n{ASK_PERCENT}", CANCEL_KB)
            return 'OK'
        if msg.get('message_id'):
            tg.call('editMessageReplyMarkup', {'chat_id': chat, 'message_id': msg['message_id'],
                                               'reply_markup': cake_picker(picks)})
        return '✅' if obj_id in picks else '⬜'
    if kind == 'offernew':
        STATE[key] = {'step': 'offer_title'}
        say(chat, 'Offer name? Example: Christmas sale\nഓഫറിന്റെ പേര്? ഉദാ: Christmas sale', CANCEL_KB)
        return 'New offer'
    if kind == 'couponnew':
        STATE[key] = {'step': 'coupon_code'}
        say(chat, 'Coupon code? Letters/numbers, example: XMAS10\nകൂപ്പൺ കോഡ്? ഉദാ: XMAS10', CANCEL_KB)
        return 'New coupon'
    if kind == 'classnew':
        STATE[key] = {'step': 'class_title'}
        say(chat, 'Class name? Example: Cupcake workshop\nക്ലാസിന്റെ പേര്?', CANCEL_KB)
        return 'New class'
    if kind == 'gallery':
        STATE[key] = {'step': 'gallery'}
        say(chat, 'Send photos or videos (under 20 MB). Tap Cancel when finished.\n'
                  'ഫോട്ടോ/വീഡിയോ അയക്കൂ (20 MB-ൽ താഴെ). കഴിഞ്ഞാൽ Cancel അമർത്തൂ.', CANCEL_KB)
        return 'Send photos'
    if kind == 'offeroff':
        n = SpecialOffer.objects.filter(id=obj_id).update(active=False)
        offer_list(chat)
        return 'Stopped ✅ · നിർത്തി' if n else 'Not found.'
    if kind == 'couponoff':
        n = Coupon.objects.filter(id=obj_id).update(active=False)
        coupon_list(chat)
        return 'Stopped ✅ · നിർത്തി' if n else 'Not found.'
    if kind == 'enq':
        items = list(ClassEnquiry.objects.filter(handled=False).select_related('baking_class').order_by('-created_at')[:10])
        if not items:
            say(chat, 'No new enquiries. · പുതിയ അന്വേഷണങ്ങൾ ഇല്ല.', MENU)
        for e in items:
            say(chat, enquiry_text(e), enquiry_buttons(e))
        return 'Enquiries'
    if kind == 'enqdone':
        e = ClassEnquiry.objects.filter(id=obj_id).first()
        if e is None:
            return 'Not found.'
        e.handled = True
        e.save(update_fields=['handled'])
        msg = cb.get('message') or {}
        if msg.get('message_id'):
            tg.call('editMessageText', {'chat_id': chat, 'message_id': msg['message_id'],
                                        'text': enquiry_text(e) + '\n\n✅ Done · കഴിഞ്ഞു', 'reply_markup': enquiry_buttons(e)})
        return 'Done ✅'
    if kind == 'classlist':
        classes = list(BakingClass.objects.order_by('-created_at')[:10])
        if not classes:
            say(chat, 'No classes yet. · ക്ലാസുകൾ ഇല്ല.', MENU)
        for c in classes:
            say(chat, class_text(c), class_buttons(c))
        return 'Classes'
    if kind in ('classon', 'classoff'):
        c = BakingClass.objects.filter(id=obj_id).first()
        if c is None:
            return 'Not found.'
        c.is_published = kind == 'classon'
        c.save(update_fields=['is_published'])
        msg = cb.get('message') or {}
        if msg.get('message_id'):
            tg.call('editMessageText', {'chat_id': chat, 'message_id': msg['message_id'],
                                        'text': class_text(c), 'reply_markup': class_buttons(c)})
        return 'Shown ✅' if c.is_published else 'Hidden ✅'
    return 'Unknown button.'


ASK_PERCENT = 'How much % off? Example: 10\nഎത്ര % കിഴിവ്? ഉദാ: 10'
ASK_DAYS = 'For how many days? Example: 20\nഎത്ര ദിവസത്തേക്ക്? ഉദാ: 20'


def step2_message(chat, key, state, msg, text):
    step = state['step']
    if step == 'offer_title':
        if not text:
            return say(chat, 'Type the offer name. · പേര് ടൈപ്പ് ചെയ്യൂ.', CANCEL_KB)
        state.update(step='offer_cakes', title=text[:200], cakes=[])
        return say(chat, PICK_TEXT, cake_picker([]))
    if step == 'offer_cakes':
        return say(chat, 'Tick cakes above, then tap ➡️ Next. · മുകളിൽ ടിക് ചെയ്ത് Next അമർത്തൂ.', CANCEL_KB)
    if step in ('offer_percent', 'coupon_percent'):
        pct = parse_int(text, 1, 90)
        if pct is None:
            return say(chat, 'Send a number from 1 to 90. · 1 മുതൽ 90 വരെ നമ്പർ അയക്കൂ.', CANCEL_KB)
        state.update(step=step.split('_')[0] + '_days', percent=pct)
        return say(chat, ASK_DAYS, CANCEL_KB)
    if step == 'offer_days':
        days = parse_int(text, 1, 366)
        if days is None:
            return say(chat, 'Send a number of days, like 20. · ദിവസങ്ങളുടെ എണ്ണം അയക്കൂ.', CANCEL_KB)
        o = SpecialOffer.objects.create(title=state['title'], description=state['title'],
                                        discount_percentage=state['percent'], active=True,
                                        valid_from=timezone.now(), valid_until=ends_in(days))
        o.cakes.set(Cake.objects.filter(id__in=state.get('cakes', [])))
        STATE.pop(key, None)
        say(chat, f"✅ Offer started · ഓഫർ തുടങ്ങി: {o.title}, {fmt(o.discount_percentage)}% off on {offer_cakes_label(o)}, till "
                  f"{timezone.localtime(o.valid_until):%d %b}. The discount is applied automatically at checkout.\n"
                  f"ചെക്കൗട്ടിൽ തനിയെ കിഴിവ് കിട്ടും.", MENU)
        return
    if step == 'coupon_code':
        code = re.sub(r'[^A-Za-z0-9]', '', text).upper()[:20]
        if len(code) < 3:
            return say(chat, 'At least 3 letters/numbers, like XMAS10. · കുറഞ്ഞത് 3 അക്ഷരം.', CANCEL_KB)
        if Coupon.objects.filter(code=code).exists():
            return say(chat, f'{code} already exists, choose another. · ഈ കോഡ് ഉണ്ട്, വേറെ നൽകൂ.', CANCEL_KB)
        state.update(step='coupon_percent', code=code)
        return say(chat, ASK_PERCENT, CANCEL_KB)
    if step == 'coupon_days':
        days = parse_int(text, 1, 366)
        if days is None:
            return say(chat, 'Send a number of days, like 20. · ദിവസങ്ങളുടെ എണ്ണം അയക്കൂ.', CANCEL_KB)
        c = Coupon.objects.create(code=state['code'], discount_percentage=state['percent'], active=True,
                                  valid_from=timezone.now(), valid_until=ends_in(days))
        STATE.pop(key, None)
        say(chat, f"✅ Coupon ready · കൂപ്പൺ തയ്യാർ: {c.code} = {fmt(c.discount_percentage)}% off till "
                  f"{timezone.localtime(c.valid_until):%d %b}. Share this code with customers.\n"
                  f"ഈ കോഡ് ഉപഭോക്താക്കൾക്ക് അയക്കൂ.", MENU)
        return
    if step == 'class_title':
        if not text:
            return say(chat, 'Type the class name. · പേര് ടൈപ്പ് ചെയ്യൂ.', CANCEL_KB)
        state.update(step='class_summary', title=text[:120])
        return say(chat, 'One line about the class? Example: Learn 3 cupcakes, 10 AM – 1 PM\n'
                         'ക്ലാസിനെ കുറിച്ച് ഒരു വരി?', CANCEL_KB)
    if step == 'class_summary':
        if not text:
            return say(chat, 'Type one line. · ഒരു വരി ടൈപ്പ് ചെയ്യൂ.', CANCEL_KB)
        state.update(step='class_price', summary=text[:250])
        return say(chat, 'Fee in ₹? Example: 1500 (or "skip")\nഫീസ് എത്ര? (ഇല്ലെങ്കിൽ "skip")', CANCEL_KB)
    if step == 'class_price':
        price = None if text.lower() == SKIP else parse_money(text)
        if price is None and text.lower() != SKIP:
            return say(chat, 'Send a number like 1500, or "skip".', CANCEL_KB)
        state.update(step='class_photo', price=price)
        return say(chat, 'Send a photo for the class 📷 (or "skip").\nക്ലാസിന്റെ ഫോട്ടോ അയക്കൂ (ഇല്ലെങ്കിൽ "skip").', CANCEL_KB)
    if step == 'class_photo':
        photo = None
        if msg.get('photo'):
            try:
                photo = download_photo(msg['photo'])
            except Exception:
                photo = None
            if photo is None:
                return say(chat, 'Could not get the photo, try again. · ഫോട്ടോ കിട്ടിയില്ല.', CANCEL_KB)
        elif text.lower() != SKIP:
            return say(chat, 'Send a photo, or "skip".', CANCEL_KB)
        c = BakingClass.objects.create(title=state['title'], summary=state['summary'], price=state['price'],
                                       is_published=True)
        if photo:
            c.image.save(f'class-{c.id}.jpg', ContentFile(photo), save=True)
        STATE.pop(key, None)
        say(chat, f"✅ Class posted on the website · ക്ലാസ് വെബ്സൈറ്റിൽ ചേർത്തു: {c.title}", MENU)
        return
    if step == 'gallery':
        item = (msg.get('photo') or [None])[-1] or msg.get('video')
        if not item:
            return say(chat, 'Send a photo or video, or tap Cancel. · ഫോട്ടോ/വീഡിയോ അയക്കൂ.', CANCEL_KB)
        is_video = 'video' in msg
        try:
            data = download_file(item['file_id'])
        except Exception:
            data = None
        if not data:
            return say(chat, 'Could not get it. Videos must be under 20 MB. · കിട്ടിയില്ല, 20 MB-ൽ താഴെ ആയിരിക്കണം.', CANCEL_KB)
        m = ClassMedia.objects.create(caption=(msg.get('caption') or '')[:150], is_published=True)
        m.file.save(f"tg-{m.id}.{'mp4' if is_video else 'jpg'}", ContentFile(data), save=True)
        return say(chat, '✅ Added to the class gallery · ഗാലറിയിൽ ചേർത്തു. Send more or tap Cancel.', CANCEL_KB)


# ---------- categories ----------

def send_category_picker(chat, cake):
    cats = Category.objects.exclude(name='Development samples').order_by('name')
    rows = [[{'text': f"{'✅ ' if cake.category_id == c.id else ''}{c.name}", 'callback_data': f'setcat:{cake.id}-{c.id}'}]
            for c in cats]
    rows.append([{'text': '➕ New category · പുതിയ വിഭാഗം', 'callback_data': f'catnew:{cake.id}'}])
    say(chat, f"📂 Category for {cake.name}? · {cake.name} ഏത് വിഭാഗം?", {'inline_keyboard': rows})


def category_callback(cb):
    chat = cb.get('message', {}).get('chat', {}).get('id')
    if not is_owner(chat):
        return 'Not allowed.'
    kind, raw = cb.get('data', '').split(':', 1)
    try:
        if kind == 'setcat':
            cake_id, cat_id = (int(x) for x in raw.split('-', 1))
        else:
            cake_id, cat_id = int(raw), None
    except ValueError:
        return 'Unknown button.'
    cake = Cake.objects.filter(id=cake_id, is_demo=False).first()
    if cake is None:
        return 'Not found.'
    if kind == 'catpick':
        send_category_picker(chat, cake)
        return 'Choose · തിരഞ്ഞെടുക്കൂ'
    if kind == 'catnew':
        STATE[str(chat)] = {'step': 'cat_new', 'cake': cake.id}
        say(chat, 'New category name? Example: Wedding cakes · പുതിയ വിഭാഗത്തിന്റെ പേര്?', CANCEL_KB)
        return 'Type the name'
    cat = Category.objects.filter(id=cat_id).first()
    if cat is None:
        return 'Not found.'
    cake.category = cat
    cake.save(update_fields=['category'])
    msg = cb.get('message') or {}
    if msg.get('message_id'):
        tg.call('editMessageText', {'chat_id': chat, 'message_id': msg['message_id'],
                                    'text': f"✅ {cake.name} → 📂 {cat.name}"})
    return f'✅ {cat.name}'
