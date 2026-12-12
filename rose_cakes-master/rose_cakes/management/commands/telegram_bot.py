"""Long-polls Telegram for button presses and sends a morning summary. No public URL needed."""
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from rose_cakes import telegram_admin as tga
from rose_cakes import telegram_alerts as tg
from rose_cakes import telegram_voice as tgv

SUMMARY_HOUR = 8  # local time (Asia/Kolkata)


class Command(BaseCommand):
    help = 'Run the Telegram order bot (order buttons, /start, /today, morning summary).'

    def handle(self, *args, **options):
        if not tg._token():
            self.stderr.write('TELEGRAM_BOT_TOKEN is not set; bot idle.')
            while True:
                time.sleep(3600)
        offset = None
        last_summary = None
        self.stdout.write('Telegram bot running.')
        while True:
            now = timezone.localtime()
            if now.hour >= SUMMARY_HOUR and last_summary != now.date() and tg._chat_id():
                try:
                    tg.call('sendMessage', {'chat_id': tg._chat_id(), 'text': tg.daily_summary_text()})
                    last_summary = now.date()
                    from rose_cakes.telegram_custom import purge_old_photos
                    purge_old_photos()
                except Exception as exc:
                    self.stderr.write(f'summary failed: {exc.__class__.__name__}')
            try:
                res = tg.call('getUpdates', {'timeout': 50, 'offset': offset,
                                             'allowed_updates': ['message', 'callback_query']}, timeout=60)
            except Exception as exc:
                self.stderr.write(f'getUpdates failed: {exc.__class__.__name__}')
                time.sleep(10)
                continue
            for update in (res or {}).get('result', []):
                offset = update['update_id'] + 1
                try:
                    self._handle(update)
                except Exception as exc:
                    self.stderr.write(f'update failed: {exc.__class__.__name__}')

    def _handle(self, update):
        if 'callback_query' in update:
            cb = update['callback_query']
            reply = tgv.handle_callback(cb)
            if reply is None:
                reply = tga.handle_callback(cb)
            if reply is not None:
                tg.call('answerCallbackQuery', {'callback_query_id': cb['id'], 'text': reply})
                return
            reply = tg.handle_callback(cb)
            tg.call('answerCallbackQuery', {'callback_query_id': cb['id'], 'text': reply})
            order = cb.get('_order')
            msg = cb.get('message') or {}
            if order and msg:
                tg.call('editMessageText', {'chat_id': msg['chat']['id'], 'message_id': msg['message_id'],
                                            'text': f"{tg.order_text(order)}\n\n{reply}",
                                            'reply_markup': tg.buttons_for(order)})
            return
        message = update.get('message') or {}
        text = message.get('text', '')
        chat_id = message.get('chat', {}).get('id')
        if text.startswith('/today') and str(chat_id) == tg._chat_id():
            tg.call('sendMessage', {'chat_id': chat_id, 'text': tg.daily_summary_text()})
        elif tga.handle_message(message):
            return
        elif text.startswith('/start'):
            tg.call('sendMessage', {'chat_id': chat_id,
                                    'text': f'Rose Cakes bot ready. Your chat ID is {chat_id}. '
                                            'Put it in TELEGRAM_CHAT_ID to receive order alerts.'})
