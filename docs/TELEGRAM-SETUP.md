# Telegram order alerts

Each new order sends a Telegram message to the owner's phone with **✅ Accept** and **❌ Reject** buttons. Pressing one sets the order to Confirmed or Cancelled and notifies the customer. A second press on an order that is already decided changes nothing. Only the configured chat can press the buttons.

## One-time setup

1. On the owner's phone, install Telegram and open **@BotFather**. Send `/newbot`, choose a name (e.g. Rose Cakes Orders), and copy the token it gives. Keep the token private.
2. Put it in `.env.rebuild` (ignored by git): `TELEGRAM_BOT_TOKEN=<token>`.
3. Restart: `docker compose --env-file .env.rebuild -f compose.rebuild.yaml up -d`.
4. On the phone, open the new bot and send `/start`. It replies with the chat ID.
5. Add `TELEGRAM_CHAT_ID=<that number>` to `.env.rebuild` and restart again.

## Make it ring like an alarm

In Telegram, open the bot chat > name at the top > Notifications: pick a loud, long sound. In Android settings for Telegram, allow it to override Do Not Disturb.

## How it runs

The `bot` service runs `python manage.py telegram_bot`, which long-polls Telegram, so no public URL is needed. Without a token it stays idle and checkout works normally. An alert failure never blocks an order.

## Pickup rule

Customers can order at any time. The pickup date must be on or after the date 24 hours from the moment of ordering (Asia/Kolkata time). Pickup only, no delivery.
