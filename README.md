# Rose Cakes

Django cake shop being prepared for a phased rebuild. The current application is a local prototype, not a launch-ready store.

## Start here

- [Rebuild documentation](docs/README.md): scope, design, implementation sequence and acceptance criteria.
- [Local Docker instructions](README-Docker.md): current executable setup.
- [Baseline audit](SITE-AUDIT.md): observed failures and source findings.
- [HTTP results](site-http-checks.json): initial live route checks.

## Current local startup

With Docker Desktop running Linux containers:

```powershell
cd C:\coding\rose_cakes-master
docker compose up --build -d
docker compose ps
```

Open http://localhost:8000. Source lives in `rose_cakes-master/`; Compose lives at this workspace root. Local uploads and the database persist as described in README-Docker.md.

## Status

Phases 0, 1 and 2 are complete for local development review. The separate PostgreSQL rebuild runs on port 8001; the preserved legacy environment uses port 8000 when started. The cream-and-rose storefront includes product variants, search and a session cart with explicit price-change review. All 44 regression tests and 27 browser assertions passed, plus a JavaScript-disabled cart flow. Real product content/photos and Phase 3 pickup scheduling/checkout integrity remain pending. See [Phase 2 verification](docs/PHASE2-VERIFY.md) for evidence and limits.

For a fresh isolated setup, copy `.env.example` to `.env.rebuild`, replace its password placeholder, then run:

```powershell
docker compose --env-file .env.rebuild -f compose.rebuild.yaml up --build -d --wait
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py check
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py test --noinput
```

Back up the legacy database and uploads with `./scripts/backup-local.ps1`; this briefly stops and restarts the local shop. These are development environments, not production deployment configurations.

The older application TODO files are historical proposals, not the rebuild specification. Their completion marks, credentials and business rules must not be treated as verified or adopted automatically.
