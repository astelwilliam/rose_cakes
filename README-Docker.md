# Run Rose Cakes locally with Docker

> This describes the **legacy** SQLite prototype on port 8000 (currently stopped). The active rebuild runs on PostgreSQL at http://localhost:8001 — see README.md.

Start Docker Desktop with Linux containers, then run in PowerShell:

```powershell
cd C:\coding\rose_cakes-master
docker compose up --build -d
docker compose ps
```

Open http://localhost:8000. The first build downloads Python and dependencies.
Database migrations run automatically before the development server starts.

Create your own administrator account interactively:

```powershell
docker compose exec web python manage.py createsuperuser
```

Sign in at http://localhost:8000/admin/ to add products and site settings.
No existing database was included, so the catalogue starts empty.

SQLite data persists in the Compose `database` volume. Uploaded images use the
existing `rose_cakes-master/media` folder. `docker compose down` preserves both;
`docker compose down -v` deletes the database volume.

Useful checks:

```powershell
docker compose logs --tail=100 web
docker compose exec web python manage.py check
```

After source changes, run `docker compose up --build -d` again.

This configuration is for local development, with DEBUG enabled and the port
bound to localhost. Email is printed in container logs. Payment settings remain
placeholders. Production deployment and payment processing are not configured.
