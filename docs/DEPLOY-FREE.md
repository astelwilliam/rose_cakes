# Free hosting (no card): Render + Neon + Cloudinary + cron-job.org

- **Render** (web, free): `render.yaml` at the repo root. Sleeps after ~15 min idle.
- **Neon** (PostgreSQL, free): put its connection string in `DATABASE_URL`.
- **Cloudinary** (photos, free): put its `CLOUDINARY_URL` in Render. Render's free disk is wiped on restart.
- **Telegram**: webhook mode. Telegram posts to `/hooks/telegram/` with header
  `X-Telegram-Bot-Api-Secret-Token: <sha256 hex of HOOK_SECRET>`. Set it once with `setWebhook`.
  While a webhook is set, the local polling bot (`manage.py telegram_bot`) cannot run.
- **cron-job.org**:
  - daily 08:00 IST: `GET /hooks/daily/` with header `X-Task-Key: <HOOK_SECRET>` (summary + 60-day photo cleanup)
  - every 10 min: `GET /healthz/` (keeps the site awake; one free service fits in Render's monthly free hours)

Env vars (Render): `SITE_DOMAIN`, `DJANGO_ADMIN_PATH`, `DATABASE_URL`, `CLOUDINARY_URL`,
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GEMINI_API_KEY`; `DJANGO_SECRET_KEY` and `HOOK_SECRET` are generated.
