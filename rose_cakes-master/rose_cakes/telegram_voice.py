"""Owner voice notes (Malayalam or English) -> a command, via Gemini. Changes are always confirmed first."""
import base64
import json
import time
import urllib.error
import urllib.request
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from . import telegram_admin as tga
from .telegram_admin import fmt
from . import telegram_alerts as tg
from .models import Cake, CakeVariant, Coupon, Order, SpecialOffer

GEMINI_URL = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'

READ_ONLY = {'today', 'waiting', 'find', 'unknown'}
ORDER_ACTIONS = {'accept', 'reject', 'ready', 'done'}

PROMPT = """You help a home bakery owner in Kerala run her shop by voice. She speaks Malayalam, English or a mix.
Listen to the voice note and turn it into ONE command as JSON.

Cakes (id: name — variants id: weight kg = price):
{cakes}

Running offers (id: title): {offers}

Commands ("action"):
- today: show today's and tomorrow's orders
- waiting: show orders waiting for accept/reject
- find: show one order -> order_id
- accept / reject / ready / done (picked up): change an order -> order_id
- price: change a price -> variant_id, price (rupees). Pick the variant by cake and weight; if only one variant, use it.
- hide / show: take a cake off the menu (sold out) or put it back -> cake_id
- offer_start: start an offer -> title, percent, days, cake_ids (empty list = all cakes)
- offer_stop: stop an offer -> offer_id
- coupon: make a coupon -> code (letters/digits), percent, days
- unknown: anything else, or unclear

Rules: use only ids from the lists above. Numbers spoken in Malayalam (e.g. "naanooru" = 400, "ara kilo" = 0.5 kg) must be converted.
If something needed is missing or you are unsure, use "unknown".
"heard" = what she said, in her own words (Malayalam script is fine).
Reply with JSON only:
{{"heard": "...", "action": "...", "order_id": null, "variant_id": null, "cake_id": null, "price": null,
  "title": null, "percent": null, "days": null, "cake_ids": [], "offer_id": null, "code": null}}"""


def _key():
    return getattr(settings, 'GEMINI_API_KEY', '') or ''


def catalogue_text():
    lines = []
    for c in Cake.objects.filter(is_demo=False).prefetch_related('variants').order_by('name'):
        vs = ', '.join(f"{v.id}: {fmt(v.weight)} kg = {fmt(v.price)}" for v in c.variants.all())
        lines.append(f"{c.id}: {c.name}{'' if c.active else ' (hidden)'} — {vs or 'no variants'}")
    return '\n'.join(lines) or '(none)'


def offers_text():
    now = timezone.now()
    offers = SpecialOffer.objects.filter(active=True, valid_until__gte=now)
    return '; '.join(f"{o.id}: {o.title}" for o in offers) or '(none)'


def understand(audio, mime='audio/ogg'):
    """Voice bytes -> command dict. Raises on network/API errors."""
    model = getattr(settings, 'GEMINI_MODEL', '') or 'gemini-flash-latest'
    body = {
        'contents': [{'parts': [
            {'text': PROMPT.format(cakes=catalogue_text(), offers=offers_text())},
            {'inline_data': {'mime_type': mime, 'data': base64.b64encode(audio).decode()}},
        ]}],
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0},
    }
    req = urllib.request.Request(GEMINI_URL.format(model=model), data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': _key()})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode())
            break
        except urllib.error.HTTPError as exc:  # Google busy: wait and retry
            if exc.code not in (429, 500, 503) or attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    text = data['candidates'][0]['content']['parts'][0]['text']
    cmd = json.loads(text)
    return cmd if isinstance(cmd, dict) else {'action': 'unknown'}


# ---------- describe and validate ----------

def describe(cmd):
    """Bilingual sentence for a change, or None if the command is not valid."""
    a = cmd.get('action')
    if a in ORDER_ACTIONS:
        o = Order.objects.filter(id=cmd.get('order_id') or 0).first()
        if not o:
            return None
        label = {'accept': 'Accept · സ്വീകരിക്കുക', 'reject': 'Reject · നിരസിക്കുക',
                 'ready': 'Ready · തയ്യാർ', 'done': 'Picked up · കൈപ്പറ്റി'}[a]
        return f"Order #{o.id} ({o.customer_name}) → {label}"
    if a == 'price':
        v = CakeVariant.objects.select_related('cake').filter(id=cmd.get('variant_id') or 0).first()
        price = cmd.get('price')
        if not v or not isinstance(price, (int, float)) or price <= 0:
            return None
        return f"{v.cake.name} {fmt(v.weight)} kg: ₹{fmt(v.price)} → ₹{fmt(price)} · വില മാറ്റുക"
    if a in ('hide', 'show'):
        c = Cake.objects.filter(id=cmd.get('cake_id') or 0, is_demo=False).first()
        if not c:
            return None
        return f"{c.name} → " + ('⚪ Hide · മറയ്ക്കുക' if a == 'hide' else '🟢 Show · കാണിക്കുക')
    if a == 'offer_start':
        pct, days, title = cmd.get('percent'), cmd.get('days'), (cmd.get('title') or '').strip()
        if not title or not isinstance(pct, (int, float)) or not 0 < pct <= 90 or not isinstance(days, int) or not 0 < days <= 366:
            return None
        names = ', '.join(Cake.objects.filter(id__in=cmd.get('cake_ids') or []).values_list('name', flat=True))
        return f"🎁 New offer · പുതിയ ഓഫർ: {title}, {fmt(pct)}% off {names or 'all cakes · എല്ലാ കേക്കും'}, {days} days"
    if a == 'offer_stop':
        o = SpecialOffer.objects.filter(id=cmd.get('offer_id') or 0).first()
        return f"⏹ Stop offer · ഓഫർ നിർത്തുക: {o.title}" if o else None
    if a == 'coupon':
        code = ''.join(ch for ch in (cmd.get('code') or '') if ch.isalnum()).upper()[:20]
        pct, days = cmd.get('percent'), cmd.get('days')
        if len(code) < 3 or Coupon.objects.filter(code=code).exists() or not isinstance(pct, (int, float)) \
                or not 0 < pct <= 90 or not isinstance(days, int) or not 0 < days <= 366:
            return None
        cmd['code'] = code
        return f"🏷️ New coupon · പുതിയ കൂപ്പൺ: {code} = {fmt(pct)}% off, {days} days"
    return None


def execute(chat, cmd):
    a = cmd['action']
    if a in ORDER_ACTIONS:
        reply = tg.handle_callback({'data': f"{a}:{cmd['order_id']}", 'message': {'chat': {'id': chat}}})
        tga.say(chat, reply, tga.MENU)
        order = Order.objects.filter(id=cmd['order_id']).first()
        if order:
            tga.send_order(chat, order)
    elif a == 'price':
        v = CakeVariant.objects.select_related('cake').get(id=cmd['variant_id'])
        v.price = Decimal(str(cmd['price']))
        v.save(update_fields=['price'])
        tga.refresh_cake_price(v.cake)
        tga.say(chat, f"✅ Price changed · വില മാറ്റി: {v.cake.name} {fmt(v.weight)} kg = ₹{fmt(v.price)}", tga.MENU)
    elif a in ('hide', 'show'):
        c = Cake.objects.get(id=cmd['cake_id'])
        c.active = a == 'show'
        c.save(update_fields=['active'])
        tga.say(chat, f"✅ {c.name}: " + ('shown · കാണിക്കുന്നു' if c.active else 'hidden · മറച്ചു'), tga.MENU)
    elif a == 'offer_start':
        o = SpecialOffer.objects.create(title=cmd['title'].strip()[:200], description=cmd['title'].strip(),
                                        discount_percentage=cmd['percent'], active=True,
                                        valid_from=timezone.now(), valid_until=tga.ends_in(cmd['days']))
        o.cakes.set(Cake.objects.filter(id__in=cmd.get('cake_ids') or []))
        tga.say(chat, f"✅ Offer started · ഓഫർ തുടങ്ങി: {o.title}", tga.MENU)
    elif a == 'offer_stop':
        SpecialOffer.objects.filter(id=cmd['offer_id']).update(active=False)
        tga.say(chat, '✅ Offer stopped · ഓഫർ നിർത്തി', tga.MENU)
    elif a == 'coupon':
        c = Coupon.objects.create(code=cmd['code'], discount_percentage=cmd['percent'], active=True,
                                  valid_from=timezone.now(), valid_until=tga.ends_in(cmd['days']))
        tga.say(chat, f"✅ Coupon ready · കൂപ്പൺ തയ്യാർ: {c.code}", tga.MENU)


# ---------- entry points ----------

def handle_voice(chat, msg):
    key = str(chat)
    if not _key():
        tga.say(chat, 'Voice is not set up yet. Use the buttons. · വോയ്സ് ഇതുവരെ സജ്ജമല്ല, ബട്ടണുകൾ ഉപയോഗിക്കൂ.', tga.MENU)
        return
    item = msg.get('voice') or msg.get('audio')
    tg.call('sendChatAction', {'chat_id': chat, 'action': 'typing'})
    try:
        audio = tga.download_file(item['file_id'])
        cmd = understand(audio, item.get('mime_type') or 'audio/ogg')
    except Exception:
        tga.say(chat, 'Sorry, could not understand. Try again or use the buttons.\n'
                      'ക്ഷമിക്കണം, മനസ്സിലായില്ല. വീണ്ടും പറയൂ അല്ലെങ്കിൽ ബട്ടൺ ഉപയോഗിക്കൂ.', tga.MENU)
        return
    heard = (cmd.get('heard') or '').strip()
    heard_line = f"🎤 “{heard}”\n\n" if heard else ''
    a = cmd.get('action')
    if a == 'today':
        tga.say(chat, heard_line + '📋', None); tga.today_orders(chat); return
    if a == 'waiting':
        tga.say(chat, heard_line + '⏳', None); tga.waiting_orders(chat); return
    if a == 'find':
        tga.say(chat, heard_line + '🔎', None); tga.find_order(chat, str(cmd.get('order_id') or '')); return
    sentence = describe(cmd) if a not in READ_ONLY else None
    if not sentence:
        tga.say(chat, heard_line + "I didn't get that. Please say it again, or use the buttons.\n"
                                   'മനസ്സിലായില്ല. വീണ്ടും പറയൂ അല്ലെങ്കിൽ ബട്ടൺ ഉപയോഗിക്കൂ.', tga.MENU)
        return
    tga.STATE[key] = {'step': 'voice_confirm', 'cmd': cmd}
    tga.say(chat, f"{heard_line}{sentence}\n\nDo this? · ഇത് ചെയ്യട്ടെ?", {'inline_keyboard': [[
        {'text': '✅ Yes · ശരി', 'callback_data': 'vyes:0'}, {'text': '❌ No · വേണ്ട', 'callback_data': 'vno:0'}]]})


def handle_callback(cb):
    data = cb.get('data', '')
    if not data.startswith(('vyes:', 'vno:')):
        return None
    chat = cb.get('message', {}).get('chat', {}).get('id')
    if not tga.is_owner(chat):
        return 'Not allowed.'
    state = tga.STATE.pop(str(chat), None) or {}
    msg = cb.get('message') or {}
    if msg.get('message_id'):
        tg.call('editMessageReplyMarkup', {'chat_id': chat, 'message_id': msg['message_id'], 'reply_markup': {'inline_keyboard': []}})
    if state.get('step') != 'voice_confirm':
        return 'Expired, say it again. · വീണ്ടും പറയൂ.'
    if data.startswith('vno:'):
        tga.say(chat, 'Cancelled · റദ്ദാക്കി', tga.MENU)
        return 'Cancelled'
    if describe(state['cmd']) is None:  # things changed since (e.g. order already accepted)
        tga.say(chat, 'That cannot be done now. · ഇപ്പോൾ ഇത് ചെയ്യാൻ കഴിയില്ല.', tga.MENU)
        return 'Not done'
    execute(chat, state['cmd'])
    return 'Done ✅'
