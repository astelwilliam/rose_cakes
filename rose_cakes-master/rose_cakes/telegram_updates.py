"""Telegram updates: shared by the polling bot (local) and the webhook (live site)."""
from rose_cakes import telegram_admin as tga
from rose_cakes import telegram_alerts as tg
from rose_cakes import telegram_orders
from rose_cakes import telegram_voice as tgv


def daily_job():
    """Morning summary + delete old custom-cake photos."""
    if tg._chat_id():
        tg.call('sendMessage', {'chat_id': tg._chat_id(), 'text': tg.daily_summary_text()})
    from rose_cakes.telegram_custom import purge_old_photos
    purge_old_photos()


def handle_update(update):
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
                buttons = tg.buttons_for(order)
                back = telegram_orders.back_row(msg)
                if back:
                    buttons['inline_keyboard'].append(back)
                tg.call('editMessageText', {'chat_id': msg['chat']['id'], 'message_id': msg['message_id'],
                                            'text': f"{tg.order_text(order)}\n\n{reply}",
                                            'reply_markup': buttons})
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
