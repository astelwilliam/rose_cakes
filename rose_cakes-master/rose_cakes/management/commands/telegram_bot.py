"""Long-polls Telegram for button presses and sends a morning summary. No public URL needed."""
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from rose_cakes import telegram_admin as tga
from rose_cakes import telegram_alerts as tg
from rose_cakes import telegram_voice as tgv  # noqa: F401
from rose_cakes.telegram_updates import daily_job, handle_update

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
                    daily_job()
                    last_summary = now.date()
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
        handle_update(update)
