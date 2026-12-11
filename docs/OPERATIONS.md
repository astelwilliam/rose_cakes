# Operations and recovery

## Existing local environment

These commands apply to the current root compose.yaml, not the planned isolated rebuild environment:

```powershell
cd C:\coding\rose_cakes-master
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 web
docker compose exec web python manage.py check
```

Create a personal admin account with `docker compose exec web python manage.py createsuperuser`; never seed a documented shared password. Stop with `docker compose down`. Do not use `down -v` on a volume containing data to preserve.

Database: Compose database volume, /data/db.sqlite3 in the current container. Media: host folder rose_cakes-master/media mounted at /app/media. Rebuilding the image does not migrate code back into the host or refresh data automatically beyond the configured startup migrations.

## Planned rebuild environment

Implemented in compose.rebuild.yaml: project rose-cakes-rebuild, localhost:8001, separate rebuild_database and rebuild_media volumes. Copy .env.example to .env.rebuild and replace its placeholder on first setup. Run `docker compose --env-file .env.rebuild -f compose.rebuild.yaml up --build -d --wait`. PostgreSQL has no published host port. Email uses the console backend. Test databases must remain separate from both environments.

Run `./scripts/backup-local.ps1` from PowerShell for a consistent legacy backup and structural restore check. It briefly stops the legacy web service, copies SQLite and media, and restarts the service in a finally block. It verifies a separate database copy in a network-disabled container and writes verification.json and a SHA256 manifest under backups/runtime-TIMESTAMP. Backups contain private data and remain ignored by Git. This script does not establish production retention or prove customer login/order recovery when the database is empty.

## Backup and restore requirements

Before any schema/data conversion, capture a consistent database backup and uploaded media together. For the current SQLite setup use its backup mechanism or quiesce writes before copying; do not copy a changing database blindly. For PostgreSQL use a database-native consistent dump and include uploaded objects separately.

Store backups outside disposable container layers, protect access, record timestamp/version and verify integrity. Restore into an isolated instance; compare row counts, order totals, user login behavior and media references. Backup existence alone is not proof of recoverability. Confirm retention and recovery targets with the owner.

## Production checklist

### Local catalogue preview and tests

The isolated rebuild on port 8001 supports labelled samples:

```powershell
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py seed_demo_catalogue
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py test rose_cakes.test_storefront rose_cakes.test_catalogue rose_cakes.test_foundation --noinput
```

The seed command requires DEBUG and ISOLATED_REBUILD and is repeatable without overwriting existing products. Never use it to populate a real store. Sample cakes are excluded from the customer catalogue outside isolated DEBUG mode. Manage real products/variants through Django admin with the appropriate model permissions. See [Phase 2 verification](PHASE2-VERIFY.md) for browser commands and remaining limits.

### Production requirements

- Supported/pinned runtime and dependencies; production WSGI server and static delivery.
- DEBUG=false, fresh environment secret, explicit hosts, secure cookies and HTTPS.
- Database migrations rehearsed; dependency health checks and restart behavior validated.
- Durable media, automated backups, error monitoring and notification failure visibility.
- Owner-approved content and credentials; optional providers disabled until ready.
- Full order acceptance and restore rehearsal recorded before deployment authorization.

## Release and rollback

Record application revision/image, migration level and backup identity for each release. Apply compatible additive migrations before switching traffic. If reverting code, confirm compatibility with the current schema; restore a backup only with an explicit plan for orders created since that backup. Never assume reversing a migration preserves customer data.

## Current limitations

No production host, recovery target, backup schedule or monitoring account is selected. The current runserver/DEBUG Docker setup is for development. The documentation phase neither changes these settings nor deploys a service.
