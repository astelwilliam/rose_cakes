"""Long-polls Telegram for Accept/Reject button presses. No public URL needed."""
import time

from django.core.management.base import BaseCommand

from rose_cakes import telegram_alerts as tg


class Command(BaseCommand):
    help = 'Run the Telegram order bot (handles Accept/Reject buttons and /start).'

    def handle(self, *args, **options):
        if not tg._token():
            self.stderr.write('TELEGRAM_BOT_TOKEN is not set; bot idle.')
            while True:
                time.sleep(3600)
        offset = None
        self.stdout.write('Telegram bot running.')
        while True:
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
            reply = tg.handle_callback(cb)
            tg.call('answerCallbackQuery', {'callback_query_id': cb['id'], 'text': reply})
            msg = cb.get('message') or {}
            if msg and reply.startswith('Order #') and ('ACCEPTED' in reply or 'REJECTED' in reply):
                link = tg.whatsapp_link(cb['_order']) if cb.get('_order') else None
                payload = {'chat_id': msg['chat']['id'], 'message_id': msg['message_id'],
                           'text': f"{msg.get('text', '')}\n\n{reply}" + ('' if link else '\n(No WhatsApp number: call the customer.)')}
                if link:
                    payload['reply_markup'] = {'inline_keyboard': [[{'text': '💬 Tell customer on WhatsApp', 'url': link}]]}
                tg.call('editMessageText', payload)
        elif update.get('message', {}).get('text', '').startswith('/start'):
            chat_id = update['message']['chat']['id']
            tg.call('sendMessage', {'chat_id': chat_id,
                                    'text': f'Rose Cakes bot ready. Your chat ID is {chat_id}. '
                                            'Put it in TELEGRAM_CHAT_ID to receive order alerts.'})
