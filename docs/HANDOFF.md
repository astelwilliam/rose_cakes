# Developer handoff

Last updated: 2026-12-12. Start here.

## Where things stand

All planned features are built and tested (89 tests pass, `check --deploy` clean with `settings_prod`). The site runs locally in Docker at http://localhost:8001. It is **not deployed**.

Milestones are git tags: `v0.1-legacy-baseline` … `v0.8-prelaunch`.

## Next: go live

1. Server: Oracle Cloud Always Free (Ubuntu, Ampere A1), chosen by the owner. Not created yet.
2. Add gunicorn + Caddy (HTTPS) to a production compose file, plus a daily `pg_dump` backup. Owner must approve adding them.
3. Deploy with `DJANGO_SETTINGS_MODULE=cake_store.settings_prod`, `DJANGO_DEBUG=false`, `SITE_DOMAIN`, a new `DJANGO_SECRET_KEY` and a secret `DJANGO_ADMIN_PATH` (prod refuses `admin`). Server hardening: firewall 22/80/443 only, SSH key login only, unattended security updates.
4. Copy the database and media volume; run `collectstatic`.
5. Free domain (duckdns) first; a real domain later.
6. Test a real order from a phone; check the Telegram alert.

Owner to-dos: create the owner's admin login (`createsuperuser`); fix test prices left in the data (carrot cake ₹60000, plum cake 1 kg ₹750).

## How it fits together

- `web`: Django storefront + admin. `bot`: `python manage.py telegram_bot`, long-polling; only `TELEGRAM_CHAT_ID` may use it. Both share the media volume.
- Telegram callbacks are routed in order: `telegram_voice` → `telegram_admin` → `telegram_alerts`.
- `telegram_admin` keeps per-chat menu state in memory (lost on restart; that is fine).
- Voice: audio → Gemini `generateContent` (JSON reply) → `describe()` validates ids/ranges → owner taps Yes → `execute()`.
- Offers: `SpecialOffer.cakes` empty = all cakes. `cart_service.discount_summary()` applies the single best discount to matching cart lines only.
- Every admin or Telegram status change sends a Telegram alert (`send_admin_status_alert`).

## Security

- Login lockout: 5 wrong passwords per username, or 20 per IP, locks for 15 minutes (`rose_cakes/login_guard.py`). Uses the cache; with several gunicorn workers use a shared cache (database or Redis) so counts are shared.
- Admin address comes from `DJANGO_ADMIN_PATH` (default `admin` in dev only).

## Rules

- Secrets only in `.env.rebuild` / server env. Never commit or print them.
- Back up the database (`pg_dump -Fc`) before migrations or deleting data.
- Rebuild after code changes: `docker compose --env-file .env.rebuild -f compose.rebuild.yaml up --build -d --wait`.
- No paid services or accounts without the owner's OK.

## Other docs

[Decisions](DECISIONS.md) · [Data model](DATA-MODEL.md) · [Routes](ROUTES.md) · [Security](SECURITY.md) · [Telegram setup](TELEGRAM-SETUP.md) · [Operations](OPERATIONS.md) · [Progress log](PROGRESS.md)
