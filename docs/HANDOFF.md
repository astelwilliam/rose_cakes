# Developer and agent handoff

Last updated: 2026-12-12. This is the entry point for anyone continuing the rebuild.

## Objective and authorized scope

The user requested testing of the existing cake shop, a standard approach, and rebuild documentation before implementation, then resumed work. Documentation and the Phase 0 preservation/isolation slice are complete with recovery limitations in PROGRESS.md. Apply workspace SKILLl.md as explicitly requested. This handoff does not independently authorize publishing, paid accounts, external messages or deleting data.

## Workspace

- Workspace: `C:\coding\rose_cakes-master`
- Django application: `rose_cakes-master/`
- Rebuild Compose configuration: `compose.rebuild.yaml` with `.env.rebuild` (PostgreSQL, http://localhost:8001)
- Legacy Compose configuration: `compose.yaml` (stopped; SQLite)
- Legacy URL: `http://localhost:8000`
- Legacy database: Compose `database` volume, mounted at `/data/db.sqlite3`
- Legacy uploaded media: `rose_cakes-master/media`, mounted at `/app/media`

Recheck running services and data before making changes. The URL and paths describe the recorded setup, not a guarantee the server is currently running.

## Read in this order

1. [Progress](PROGRESS.md) and [baseline audit](../SITE-AUDIT.md).
2. [Requirements](REQUIREMENTS.md) and [decisions](DECISIONS.md).
3. [Implementation plan](IMPLEMENTATION-PLAN.md) and [task checklist](TASK-CHECKLIST.md).
4. The relevant architecture, data model, route, security and testing documents linked from [the index](README.md).

## Completed and verified

Docker configuration, pinned baseline dependencies and local storage settings were added before this documentation phase. The user reported a successful image build and container start. Later direct HTTP requests reached the site.

Baseline testing recorded 19 route requests and five successful local asset requests. Normal public pages rendered; policy pages and malformed category filters failed, and protected routes redirected to a missing login URL. Source review identified additional authorization and checkout-integrity defects. See the audit for the distinction between reproduced failures and source findings.

Fourteen initial planning Markdown files were created with no broken local links. Phases 0, 1 and 2 are now implemented and verified with the limits in PROGRESS.md and PHASE2-VERIFY.md. Production deployment and live provider connections remain pending.

## Not verified

Owner visual/content acceptance, authenticated staff browser flows, complete production ordering, real email delivery, payment and WhatsApp remain unverified. Phase 2 browser checks and PostgreSQL restore/migration rehearsal are recorded in PHASE2-VERIFY.md. Current rebuild contains three labelled demo products/six variants; recheck before making data changes.

## Environment limitations previously encountered

The agent shell could not locate Docker or a usable Python installation, although Docker worked in the user's terminal. Python download was blocked in that session. Browser automation reported an unavailable access host; direct PowerShell HTTP requests worked. These were session limitations, not proof of an application defect. Revalidate access before choosing a fallback.

## First implementation slice

Next: Phase 3 / P3-01 pickup scheduling, followed by atomic/idempotent checkout and fulfillment. Phase 2 passed 44 regression tests, 27 browser assertions and a no-JavaScript cart flow; see PHASE2-VERIFY.md. Migrations 0010–0012 are applied only to the rebuild. Customer pages/cart/checkout now use variants, with explicit changed-price/option review and order snapshots. Real photos/content remain pending. Legacy SQLite/media remain separate and the legacy container is stopped. Rebuild containers are healthy/running on port 8001. Use `docker compose --env-file .env.rebuild -f compose.rebuild.yaml` for rebuild commands. Docker works through the approved elevated shell; the sandbox launcher reports helper_unknown_error. No system Python installation was needed. Phase 2 is committed as 10d4652 on local main (not pushed). Git needs `-c safe.directory=C:/coding/rose_cakes-master` because .git is owned by another Windows user. Browser scripts are in scripts/phase2-*-check.js and screenshots in ignored output/playwright/.

Use [operations](OPERATIONS.md) for preservation requirements. If access prevents backup or isolation, report the exact blocker and leave dependent migration work pending.

## Guardrails

- Preserve existing source changes, migration history, database volumes and uploads.
- Do not use `docker compose down -v` against data that must be retained.
- Do not reuse credentials or treat completion marks in historical TODO files as verified requirements.
- Keep credentials out of source, Markdown, command output and screenshots.
- Use synthetic fixtures in an isolated environment; never silently add sample orders to the working store.
- Treat PostgreSQL, single-best-discount rules and pickup-first behavior as documented working decisions; owner-specific details remain pending.
- Update progress with evidence. Passing HTTP requests do not establish visual or full-flow acceptance.

## Required handoff update after each work session

Record completed task IDs, changed files, checks and outcomes, remaining failures, environment/branch identity if available, data migrations performed, services left running and the next executable task. Include commands without secrets. Distinguish planned, implemented, tested and deployed.

### Session entry template

```text
Date:
Task IDs and scope:
Files changed:
Environment / revision:
Data or migration changes:
Checks and results:
Evidence artifacts:
Unverified behavior / blockers:
Services left running:
Next task:
```
