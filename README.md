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

Rebuild documentation created on 2026-12-11. Rebuild implementation has not started. Existing app behavior and data remain unchanged by the documentation phase.

The older application TODO files are historical proposals, not the rebuild specification. Their completion marks, credentials and business rules must not be treated as verified or adopted automatically.
