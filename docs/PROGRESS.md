# Rebuild progress

Last updated: 2026-12-11.

| Stage | Status | Evidence/remaining work |
| --- | --- | --- |
| Local prototype Docker setup | Started by user | User supplied successful build/start output; later HTTP checks reached localhost:8000 |
| Baseline audit | Partial verification complete | SITE-AUDIT.md and site-http-checks.json; browser and full checkout unverified |
| Rebuild documentation | Created | docs/README.md indexes requirements and implementation documents |
| Handoff and hands-on checklist | Created | HANDOFF.md captures continuation context; TASK-CHECKLIST.md tracks pending implementation tasks |
| Phase 0 preservation/isolation | Verified with limits | Consistent SQLite/media backup, isolated integrity/count checks, separate healthy PostgreSQL rebuild on port 8001; no users/orders available for recovery flow tests |
| Phase 1 foundation | Pending | No rebuild code changes yet |
| Phase 2 catalogue/storefront | Pending | Real products unavailable during baseline checks |
| Phase 3 checkout | Pending | Concurrency, ownership and full order journey require implementation/tests |
| Phase 4 accounts/email | Pending | No real email integration verified |
| Phase 5 optional integrations | Pending selection | No payment, WhatsApp or delivery integration verified |
| Phase 6 release | Pending | No production deployment authorized or performed |

## Evidence rules

Mark implementation, automated tests, browser review, owner acceptance and deployment separately. Record exact commands/artifacts when checks are run. Do not turn an unchecked requirement into a completed item solely because source code exists.

## Next implementation task

Phase 1: foundation and known defects, with regression tests in the isolated rebuild environment.

## 2026-12-11 resumed session

- Applied workspace SKILLl.md at the user's request.
- Verified all 211 entries in backups/source-20261211-200053/manifest.json against the preserved application copy.
- Ran scripts/backup-local.ps1 successfully. Backup: backups/runtime-20261211-201012. SQLite integrity and foreign-key checks passed; an independent restored copy matched all 18 table counts; six uploaded images passed Pillow verification. SHA256 manifest and verification.json are in that ignored backup folder.
- Source database has zero users, products and orders. Login, order totals and product/media associations cannot be demonstrated against these empty tables. This is structural recovery evidence only.
- Built and started compose.rebuild.yaml with PostgreSQL 17 and separate database/media volumes. No legacy data was imported or migrated. Both containers passed health checks.
- Ran `docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py check`: zero issues. `python manage.py migrate --check` passed against PostgreSQL. Direct HTTP requests to ports 8000 and 8001 returned 200.
- Local database password is supplied by ignored .env.rebuild; .env.example contains a placeholder. Environment is local development only.
- Legacy and rebuild services left running. Browser, checkout, regression suite, lint, security fixes and production readiness remain unverified/pending.
- Baseline local commit: 803f829 (`chore: preserve legacy baseline and rebuild plan`). Nothing pushed or deployed.
- Tooling local commit: c615b50 (`chore: add verified backup and isolated rebuild tooling`). Startup with the ignored environment file was rerun; both rebuild services remained healthy.
