# Rebuild progress

Last updated: 2026-12-12.

| Stage | Status | Evidence/remaining work |
| --- | --- | --- |
| Local prototype Docker setup | Started by user | User supplied successful build/start output; later HTTP checks reached localhost:8000 |
| Baseline audit | Partial verification complete | SITE-AUDIT.md and site-http-checks.json; browser and full checkout unverified |
| Rebuild documentation | Created | docs/README.md indexes requirements and implementation documents |
| Handoff and hands-on checklist | Created | HANDOFF.md captures continuation context; TASK-CHECKLIST.md tracks pending implementation tasks |
| Phase 0 preservation/isolation | Verified with limits | Consistent SQLite/media backup, isolated integrity/count checks, separate healthy PostgreSQL rebuild on port 8001; no users/orders available for recovery flow tests |
| Phase 1 foundation | Verified | 13 PostgreSQL regression tests; private orders, staff authorization, POST/CSRF, routes, validated settings and environment configuration |
| Phase 2 catalogue/storefront | Verified for local review | P2-01 through P2-06 implemented; 44 regression tests and 27 browser assertions pass with labelled samples; owner content/acceptance pending |
| Phase 3 checkout | Pending | Concurrency, ownership and full order journey require implementation/tests |
| Phase 4 accounts/email | Pending | No real email integration verified |
| Phase 5 optional integrations | Pending selection | No payment, WhatsApp or delivery integration verified |
| Phase 6 release | Pending | No production deployment authorized or performed |

## Evidence rules

Mark implementation, automated tests, browser review, owner acceptance and deployment separately. Record exact commands/artifacts when checks are run. Do not turn an unchecked requirement into a completed item solely because source code exists.

## Repository state

All work through Phase 2 is committed on local main (latest 10d4652); nothing pushed. Older session notes below that say "uncommitted" describe their time.

## Owner rules and Telegram alerts, 2026-12-12

- Owner rules: home-made cakes, Fort Kochi, pickup only, orders accepted any time, pickup date at least 24 hours after ordering, seasonal offers later.
- Added Telegram new-order alert with Accept/Reject buttons (rose_cakes/telegram_alerts.py, management command telegram_bot, compose `bot` service). Setup: [TELEGRAM-SETUP.md](TELEGRAM-SETUP.md).
- Checkout rejects pickup dates earlier than 24 hours ahead; date picker shows the minimum. Rebuild TIME_ZONE set to Asia/Kolkata.
- `manage.py test`: all 52 tests passed (8 new). Real Telegram delivery not yet tested: needs the owner's bot token.

## Sample photos, baking classes and seasonal themes, 2026-12-12

- Six development sample images generated with Google Flow (nano2), kept in output/sample-images/ and attached to the three demo cakes, hero and about images. Replace from admin.
- Added Season (admin-editable colours, banner, optional hero photo, snow/stars decoration; active by date range). Christmas season seeded 1 Dec 2026 – 1 Jan 2027.
- Added BakingClass and ClassEnquiry: /classes/ page, enquiry form, Telegram alert to the owner, admin list with "handled" tick. One labelled sample class seeded; real class details pending from owner.
- Migration 0013 (additive). Backup before applying: backups/pre-0013-*/database.dump. 57 tests pass; makemigrations --check clean. Screenshots in check/.

## Next implementation task

Phase 3 / P3-01: configurable opening rules, lead time, holidays and pickup slots. Phase 2 is ready for owner review at localhost:8001; owner product content/photos remain pending.

## P2-03 through P2-06 storefront/cart, 2026-12-12

- Completed the cream/rose storefront, labelled repeatable samples, variant-aware session cart, explicit stale-price/option review and checkout option/message handoff. Details and exact commands: [PHASE2-VERIFY.md](PHASE2-VERIFY.md).
- Final PostgreSQL suite: all 44 tests passed. Playwright: 27 layout/interaction assertions passed across 320/390/1440px, plus a successful JavaScript-disabled selection/cart/checkout navigation flow. Selected desktop/mobile screenshots were visually inspected by the agent; owner acceptance remains pending.
- Backup: backups/phase2-storefront-20261212-013733. Restored-copy migration rehearsal succeeded with zero cakes/orders and one user preserved. Applied additive 0012 only to rebuild PostgreSQL. Seeded three clearly labelled demo cakes/six variants; repeat invocation created no duplicates. Zero working-store orders placed.
- Final rebuild image passed build/health, Django checks, migration consistency and regression checks. Rebuild remains on port 8001; legacy remains stopped/unchanged. No commit, push, external notification or production deployment.
- Changed: models/migration, storefront.py, cart_service.py, context/route/checkout integration, sample management command, customer templates, local CSS/icon, regression/browser scripts, ignore rules and handoff documentation. Prior uncommitted schema/admin work preserved.
- Next: Phase 3 scheduling and checkout integrity. Real photos/content, live services, authenticated staff browser review, production security and owner acceptance remain outstanding.

## P2-01/02 catalogue foundation, 2026-12-12

- Applied workspace SKILLl.md; completed the schema/staff-editing slice. Phase 2 as a whole remains incomplete.
- Added CakeVariant with unique SKU and option combination, positive weight, nonnegative decimal price, explicit egg option and availability. Unknown legacy flavour/egg information remains unspecified. Added optional product ingredients, allergens, portions, lead time and active flag. Blank allergen content makes no dietary claim.
- Django admin now provides inline and standalone variant editing, product content editing and validation. Staff need the corresponding Django model permissions; customer access and permission denial are tested.
- Additive migrations 0010/0011 preserve legacy cake price/weight/image and order amounts. Backfill creates one LEGACY-{id} variant per existing cake, is repeatable, and rejects invalid legacy money/weight instead of silently changing it.
- Files: rose_cakes/models.py, admin.py, migrations/0010_catalogue_variants.py, migrations/0011_backfill_cake_variants.py and test_catalogue.py under rose_cakes-master/.
- Environment: Windows/PowerShell, Docker PostgreSQL 17, baseline revision f37e661; changes remain uncommitted. Both legacy and rebuild containers were initially stopped. Started only the rebuild; legacy remains stopped and its database/media were not changed.
- Backup before applying migrations: backups/rebuild-catalogue-20261212-011509/database.dump and media.tar, with SHA256 manifest.json. Restored the PostgreSQL dump to a temporary database, migrated the copy and verified counts: one user, zero cakes/variants/orders/items. Removed only that temporary database after the check. Media was archived; this session did not perform a media restore or human image review.
- Nonempty migration coverage uses synthetic legacy product/order records in a disposable test database; it verifies exact money, weight, image reference and order preservation, repeated backfill and rejection of negative legacy prices. The actual empty catalogue cannot establish real catalogue coverage.
- `docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py test rose_cakes.test_catalogue rose_cakes.test_foundation --noinput --verbosity 1`: all 23 tests passed (10 catalogue + 13 foundation).
- `makemigrations --check --dry-run`: no changes. Rebuild via `up --build -d --wait` succeeded and applied 0010/0011 only to the isolated PostgreSQL database. `check`, `migrate --check`, container health checks, HTTP localhost:8001 (200) and Git whitespace check passed.
- Storefront and checkout still use legacy cake fields; variant selection/availability and new content are not yet wired to customer pages. P2-03/04/05/06 remain pending. Browser/mobile/keyboard review, owner acceptance, production security and live email remain unverified. No production deployment, push or external notifications.

## M3 foundation verification, 2026-12-11

- Applied SKILLl.md; kept scope to the next milestone to conserve the user's remaining budget.
- Added 13 regression tests. Baseline run reproduced failures; final PostgreSQL test run passed all 13 in an automatically created/destroyed test database. Notifications were mocked for the synthetic guest checkout test.
- Order confirmation now checks owner, staff or server-issued guest session access. Customer accounts cannot access staff routes. Settings use a validated ModelForm with actual model fields.
- Cart actions, buy-now, logout and coupon application require POST; CSRF enforcement and valid token submission are tested. Logout navigation now submits a form.
- Malformed category IDs return 400; blank coupons no longer crash. Login redirects resolve correctly. Policy pages render clearly marked owner-approval placeholders, not final legal policies.
- Environment controls debug/hosts/secret; DEBUG=false requires a secret and enables secure cookies/HTTPS redirects. Production hosting and full deployment checks remain pending.
- Migration 0009 records a pre-existing mismatch in Order.status choices. Applied only to the isolated PostgreSQL rebuild; no legacy database migration was run.
- Live HTTP on port 8001: homepage/policy pages 200, four malformed category routes 400, GET cart-add/logout 405, inaccessible order 404. Legacy homepage remained 200 on port 8000.
- Docker build/health, Django system checks, 13 tests, migration drift/applied-state checks and Git whitespace checks passed.
- Not checked: browser/mobile interaction, lint/typecheck (not configured), live notifications, production security/dependency audit, checkout concurrency/discount correctness. These results do not establish launch readiness.
- Both local services remain running. No push or deployment.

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

## 2026-12-12 feature-complete

- Built: real menu, Telegram alerts + full Telegram admin, Malayalam voice (Gemini), per-cake offers on the site, sticky header, live search and categories, bilingual admin, policy pages, `settings_prod.py`.
- 89 tests pass; `check --deploy` clean.
- Pushed to github.com/astelwilliam/rose_cakes with milestone tags v0.1–v0.8. Old public branches replaced; personal notes and class media removed from history.
- Next: deploy to Oracle Always Free (see HANDOFF.md).
