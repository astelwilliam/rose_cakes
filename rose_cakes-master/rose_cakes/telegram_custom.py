"""Custom cake requests in Telegram: photos + details, and buttons to quote a price or say no."""
import json
import mimetypes
import re
import urllib.parse
import urllib.request
import uuid
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from . import telegram_alerts as tg
from .models import CustomCakeRequest
from .capacity import booked, daily_limit
from .zone import place

CALLBACKS = ('cq', 'cno', 'cdone')


def _post_files(method, fields, files):
    """multipart/form-data POST (Telegram needs this to upload photos)."""
    token = tg._token()
    if not token:
        return None
    boundary = uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for name, (filename, data) in files.items():
        ctype = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                 f'Content-Type: {ctype}\r\n\r\n').encode() + data + b'\r\n'
    body += f'--{boundary}--\r\n'.encode()
    req = urllib.request.Request(tg.API.format(token=token, method=method), data=bytes(body),
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _digits(phone):
    d = re.sub(r'\D', '', phone or '')
    if len(d) == 10:
        d = '91' + d
    elif len(d) == 11 and d.startswith('0'):
        d = '91' + d[1:]
    return d if len(d) >= 11 else None


def wa(req, text=''):
    d = _digits(req.whatsapp)
    if not d:
        return None
    return f'https://wa.me/{d}' + (f'?text={urllib.parse.quote(text)}' if text else '')


def money(n):
    return f"{Decimal(str(n)).normalize():f}"


STATUS_LINE = {
    'new': '🆕 <b>New · reply with a price</b> · വില അറിയിക്കൂ',
    'quoted': '💬 <b>Price sent</b> · വില അയച്ചു',
    'declined': "❌ <b>Can't do</b> · കഴിയില്ല",
    'done': '🎉 <b>Done</b> · കഴിഞ്ഞു',
}


SIZE_ML = {'more': '2 കിലോയിൽ കൂടുതൽ', 'unsure': 'ഉറപ്പില്ല, നിർദ്ദേശിക്കൂ'}


def add_malayalam(req):
    """Fill in the Malayalam of what the customer typed. False if it could not be done now (tried again next time)."""
    need = {k: getattr(req, k) for k in ('details', 'flavour')
            if re.search('[A-Za-z]', getattr(req, k)) and not getattr(req, k + '_ml')}
    if not need:
        return True
    from . import telegram_voice as tgv
    if not tgv._key():
        return False
    try:
        got = tgv.translate(need)
    except Exception:
        return False
    for k, v in got.items():
        setattr(req, k + '_ml', v[:2000])
    req.save(update_fields=[k + '_ml' for k in need])
    return True


def request_text(req):
    e = tg.esc
    lines = [f"🎨 <b>CUSTOM CAKE #{req.id}</b> · കസ്റ്റം കേക്ക്", tg.LINE,
             f"👤 <b>{e(req.name)}</b> · {e(req.whatsapp)}",
             f"📅 Pickup <b>{req.pickup_date:%a %d %b}</b> · എടുക്കൽ",
             f"🎉 {req.get_occasion_display()}",
             f"⚖️ {SIZE_ML.get(req.size) or req.get_size_display().replace('people', 'ആൾ')}"]
    if req.pincode:
        lines.insert(3, f"📍 {e(place(req.pincode))}")
    if req.flavour:
        lines.append(f"🍫 <b>{e(req.flavour_ml)}</b> ({e(req.flavour)})" if req.flavour_ml else f"🍫 {e(req.flavour)}")
    if req.cake_message:
        lines.append(f"✍️ “{e(req.cake_message)}”")
    if req.details:
        # Malayalam first, the customer's own words below it: a translation can be wrong.
        lines.append(f"💭 <b>{e(req.details_ml)}</b>\n<i>“{e(req.details)}”</i>" if req.details_ml else f"💭 {e(req.details)}")
    if req.budget:
        lines.append(f"💰 Budget ₹{req.budget}")
    if req.quoted_price is not None:
        lines.append(f"🏷️ <b>Your price ₹{money(req.quoted_price)}</b>")
    if req.status == 'new':
        n = booked(req.pickup_date, req.pickup_date).get(req.pickup_date, 0)
        lines.append(f"🧁 That day: <b>{n} of {daily_limit()}</b> cakes already booked · ബുക്ക് ചെയ്തത്")
    lines += [tg.LINE, STATUS_LINE.get(req.status, '')]
    return '\n'.join(lines)


def request_buttons(req):
    rows = []
    hello = wa(req, f"Hi {req.name}, this is Rose Cakes about your custom cake request #{req.id}.")
    if req.status in ('new', 'quoted'):
        rows.append([{'text': '✅ Quote price · വില', 'callback_data': f'cq:{req.id}'},
                     {'text': "❌ Can't do · കഴിയില്ല", 'callback_data': f'cno:{req.id}'}])
    if req.status == 'quoted':
        rows.append([{'text': '🎂 Done · കഴിഞ്ഞു', 'callback_data': f'cdone:{req.id}'}])
    if hello:
        rows.append([{'text': '💬 WhatsApp', 'url': hello}])
    return {'inline_keyboard': rows}


def send_request(chat, req):
    tg.call('sendMessage', {'chat_id': chat, 'text': request_text(req), 'reply_markup': request_buttons(req)})


def send_custom_request_alert(req):
    chat = tg._chat_id()
    if not tg._token() or not chat:
        return
    try:
        photos = list(req.photos.all())
        if photos:
            media, files = [], {}
            for i, p in enumerate(photos):
                p.image.open('rb')
                files[f'p{i}'] = (f'p{i}.jpg', p.image.read())
                p.image.close()
                item = {'type': 'photo', 'media': f'attach://p{i}'}
                if i == 0:
                    item['caption'] = f"🎨 Custom cake #{req.id} · {req.name}"
                media.append(item)
            _post_files('sendMediaGroup', {'chat_id': chat, 'media': json.dumps(media)}, files)
        add_malayalam(req)
        send_request(chat, req)
    except Exception:
        pass


def list_requests(chat):
    open_reqs = CustomCakeRequest.objects.filter(status__in=['new', 'quoted']).order_by('pickup_date')[:10]
    if not open_reqs:
        tg.call('sendMessage', {'chat_id': chat, 'text': 'No open custom requests. · തുറന്ന കസ്റ്റം അഭ്യർത്ഥനകൾ ഇല്ല.'})
        return
    ok = True
    for r in open_reqs:
        ok = ok and add_malayalam(r)  # stop asking after one failure, so the list is not slow
        send_request(chat, r)


def _edit(cb, req):
    msg = cb.get('message') or {}
    if msg.get('message_id'):
        try:
            tg.call('editMessageText', {'chat_id': msg['chat']['id'], 'message_id': msg['message_id'],
                                        'text': request_text(req), 'reply_markup': request_buttons(req)})
        except Exception:
            pass


def handle_callback(cb, state_store):
    """Returns the popup text if this is a custom-request button, else None."""
    data = cb.get('data', '')
    kind, _, raw = data.partition(':')
    if kind not in CALLBACKS:
        return None
    chat = cb.get('message', {}).get('chat', {}).get('id')
    if str(chat) != tg._chat_id():
        return 'Not allowed.'
    req = CustomCakeRequest.objects.filter(id=int(raw) if raw.isdigit() else 0).first()
    if req is None:
        return 'Not found.'
    if kind == 'cq':
        state_store[str(chat)] = {'step': 'cq_price', 'req': req.id}
        tg.call('sendMessage', {'chat_id': chat, 'text':
                f"Price for custom cake #{req.id} ({req.name})? Send only the number, like 1500.\n"
                f"#{req.id} കേക്കിന്റെ വില അയക്കൂ. നമ്പർ മാത്രം, ഉദാ: 1500",
                'reply_markup': {'keyboard': [['✖️ Cancel · റദ്ദാക്കുക']], 'resize_keyboard': True}})
        return 'Send the price · വില അയക്കൂ'
    if kind == 'cno':
        req.status = 'declined'
        req.save(update_fields=['status'])
        _edit(cb, req)
        link = wa(req, f"Hi {req.name}, thank you for your custom cake request #{req.id} at Rose Cakes. "
                       f"Sorry, we can't make this design for {req.pickup_date:%a %d %b}. "
                       f"Please have a look at our cake menu, or message us for another idea.\n"
                       f"ക്ഷമിക്കണം, ഈ ഡിസൈൻ ഉണ്ടാക്കാൻ കഴിയില്ല. നന്ദി!")
        if link:
            tg.call('sendMessage', {'chat_id': chat, 'text': 'Tap to send the polite "no" on WhatsApp 👇\nWhatsApp-ൽ അറിയിക്കാൻ അമർത്തൂ 👇',
                                    'reply_markup': {'inline_keyboard': [[{'text': "💬 Send on WhatsApp", 'url': link}]]}})
        return "Marked: can't do · രേഖപ്പെടുത്തി"
    if kind == 'cdone':
        req.status = 'done'
        req.save(update_fields=['status'])
        _edit(cb, req)
        return 'Done ✅ · കഴിഞ്ഞു'
    return None


def handle_price(chat, state_store, text, menu):
    """Owner typed a price after tapping 'Can do'. Returns True when handled."""
    key = str(chat)
    try:
        price = Decimal(re.sub(r'[^\d.]', '', text or '') or 'x')
    except InvalidOperation:
        price = None
    if price is None or price <= 0 or price > 1000000:
        tg.call('sendMessage', {'chat_id': chat, 'text': 'Send only a number, like 1500. · നമ്പർ മാത്രം അയക്കൂ, ഉദാ: 1500'})
        return True
    req = CustomCakeRequest.objects.filter(id=state_store[key]['req']).first()
    state_store.pop(key, None)
    if req is None:
        tg.call('sendMessage', {'chat_id': chat, 'text': 'Request not found.', 'reply_markup': menu})
        return True
    req.quoted_price = price
    req.status = 'quoted'
    req.save(update_fields=['quoted_price', 'status'])
    p = money(price)
    link = wa(req, f"Hi {req.name}, thank you for your custom cake request #{req.id} at Rose Cakes! "
                   f"Yes, we can make it. The price is ₹{p} for pickup on {req.pickup_date:%a %d %b}, pay at pickup. "
                   f"Reply YES to confirm.\n"
                   f"ഞങ്ങൾക്ക് ഇത് ഉണ്ടാക്കാം. വില ₹{p}. ഉറപ്പിക്കാൻ YES എന്ന് മറുപടി അയക്കൂ.")
    tg.call('sendMessage', {'chat_id': chat, 'text': f"Saved ✅ ₹{p} for #{req.id}. · വില സേവ് ചെയ്തു.", 'reply_markup': menu})
    if link:
        tg.call('sendMessage', {'chat_id': chat, 'text': 'Tap to send the price on WhatsApp 👇\nWhatsApp-ൽ വില അയക്കാൻ അമർത്തൂ 👇',
                                'reply_markup': {'inline_keyboard': [[{'text': f'💬 Send ₹{p} on WhatsApp', 'url': link}]]}})
    return True


def purge_old_photos(days=60):
    """Delete customers' reference photos after `days` days (privacy). Returns how many requests were cleaned."""
    cutoff = timezone.now() - timezone.timedelta(days=days)
    n = 0
    for req in CustomCakeRequest.objects.filter(created_at__lt=cutoff, photos_deleted=False):
        for p in req.photos.all():
            p.delete()
        req.photos_deleted = True
        req.save(update_fields=['photos_deleted'])
        n += 1
    return n
