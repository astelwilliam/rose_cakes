# Rose Cakes

Website for Rose Cakes, a home bakery in Fort Kochi. Customers order cakes online for pickup; the owner runs the whole shop from Telegram, in English and Malayalam, including by voice.

**Status:** features complete and tested (89 tests). Not deployed yet. See [docs/HANDOFF.md](docs/HANDOFF.md).

## Features

- Cake menu with sizes and prices, live search, category chips, offer badges
- Cart, checkout, pickup at least 24 hours ahead, pay at pickup, order history
- Offers (all cakes or chosen cakes), coupons, seasonal prices; offer ticker on the site
- Baking classes, class gallery, enquiries, Google reviews and map
- Bilingual Django admin with order summary boxes
- Telegram bot: new-order alerts with Accept / Reject / Ready / Picked up, 8 AM summary, and a menu to manage orders, cakes, prices, photos, offers, coupons, classes and categories
- Malayalam voice commands in Telegram (Gemini free tier), always confirmed with Yes / No

## Stack

Django 5.2, PostgreSQL 17, Docker Compose. Telegram Bot API (long polling). Google Gemini for voice.

## Run locally

Needs Docker Desktop.

```powershell
cd rose_cakes
copy .env.example .env.rebuild   # then fill in the values
docker compose --env-file .env.rebuild -f compose.rebuild.yaml up --build -d --wait
```

Open http://localhost:8001. Create an admin login:

```powershell
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec web python manage.py createsuperuser
```

Run the tests:

```powershell
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py test --noinput
```

Telegram and voice are optional: leave `TELEGRAM_BOT_TOKEN` / `GEMINI_API_KEY` empty and the site still works. Setup: [docs/TELEGRAM-SETUP.md](docs/TELEGRAM-SETUP.md).

## Layout

| Path | What |
| --- | --- |
| `compose.rebuild.yaml` | Services: `db`, `web`, `bot` |
| `rose_cakes-master/cake_store/` | Settings (`settings_rebuild.py` dev, `settings_prod.py` live) |
| `rose_cakes-master/rose_cakes/` | The app: models, views, templates, CSS, tests |
| `rose_cakes-master/rose_cakes/telegram_*.py` | Alerts, Telegram admin menu, voice commands |
| `docs/` | Handoff, decisions, data model, routes, security |
| `compose.yaml` | Old prototype (SQLite), kept for reference only |

Secrets live only in `.env.rebuild`, which is git-ignored. Never commit it.
