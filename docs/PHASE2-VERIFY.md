# Phase 2 verification — 2026-12-12

Phase 2 is implemented and verified against labelled development fixtures on http://localhost:8001. This is not owner acceptance or release approval.

## Implemented

- P2-03: repeatable `seed_demo_catalogue` command creates three labelled sample cakes and six variants without overwriting other products. It requires DEBUG and ISOLATED_REBUILD. Samples are excluded from public catalogue/detail/cart availability outside that environment.
- P2-04: shared cream/rose/blush/cocoa layout, responsive homepage, category/search/paginated menu, product options and ingredient/allergen/portion/lead-time content. Missing owner photos use labelled placeholders; the hero uses a CSS illustration. Account and order templates remain usable with the shared stylesheet. Removed dummy WhatsApp/payment links and unsupported claims from the replaced storefront.
- P2-05: session cart stores variant identity, quantity, cake message and the reviewed product/price snapshot. Mutations require POST/CSRF. Signed quotes prevent silent acceptance of changed options/prices; removed/inactive options block checkout but remain removable. Old carts require explicit option selection. Add & checkout preserves other cart items. Limits apply across lines with the same option/message. Cart and checkout share one-best-discount decimal totals and invalid/expired coupon feedback.
- Existing checkout receives variant prices and stores name/options/message snapshots in OrderItem. Migration 0012 adds those fields and the development-product flag. Checkout concurrency, idempotency, scheduling and complete validation remain Phase 3 work.
- P2-06: automated regression, responsive and keyboard checks completed; selected screenshots inspected by the agent. Owner review remains pending.

## Data preservation

Baseline revision: f37e661. Prior Phase 2 changes were preserved; this session did not commit or push.

Before applying 0012, created `backups/phase2-storefront-20261212-013733/` with PostgreSQL custom-format `database.dump`, `media.tar` and SHA256 `manifest.json`. Restored the dump into a separate temporary database, applied 0012 successfully and observed matching counts: zero cakes/orders, one user. Removed only that temporary database. The media archive was captured, not restored or visually verified in this session.

Applied 0012 only to the separate rebuild PostgreSQL volume. Ran the sample command twice: three sample cakes, six variants, zero orders. Browser tests did not place orders. Test orders exist only in Django's automatically created/destroyed test database, with notifications mocked.

Legacy container remains stopped; its SQLite/media storage was not migrated or changed. Rebuild web/database containers are running and healthy.

## Automated evidence

```powershell
docker compose --env-file .env.rebuild -f compose.rebuild.yaml exec -T web python manage.py test rose_cakes.test_storefront rose_cakes.test_catalogue rose_cakes.test_foundation --noinput --verbosity 1
```

Final result: 44 tests passed (21 storefront/fixture, 10 catalogue/schema/admin, 13 foundation). Final-image run: 2.187 seconds. Coverage includes migration preservation/rejection, model permissions, CSRF, explicit variant selection, cross-product IDs, quantities/messages, stale quotes, changed dietary options, removed products, price calculations, coupon expiry, login cart preservation, private confirmation and immutable name/option/message values after edits.

`makemigrations --check --dry-run`: no changes. `migrate --check`: passed. Django system checks: zero issues. Final Docker build and health checks: passed. Git whitespace check: passed. No lint/typecheck suite is configured; no claim of those checks.

## Browser evidence

Used Playwright CLI with isolated local Chrome session `rose-phase2`:

```powershell
npx --yes --package @playwright/cli playwright-cli -s=rose-phase2 open http://127.0.0.1:8001/ --browser chrome
npx --yes --package @playwright/cli playwright-cli -s=rose-phase2 run-code --filename scripts/phase2-browser-check.js
npx --yes --package @playwright/cli playwright-cli -s=rose-phase2 run-code --filename scripts/phase2-nojs-check.js
```

27 browser assertions passed: homepage/menu/product/cart/checkout had no measured horizontal overflow at 320, 390 and 1440 pixels; empty/search recovery; keyboard skip link and radio selection; real form/CSRF submission; message preservation; variant subtotal; quantity update; cart-to-checkout handoff; removal/empty cart; 200% CSS zoom reflow; reduced-motion emulation. CSS zoom is not a substitute for a complete browser-zoom/accessibility audit.

Separate JavaScript-disabled context: product selection, cart submission/message preservation and checkout navigation passed, with no failed resources or page errors. No order submitted.

Screenshots are in ignored `output/playwright/`, including `home-{320,390,1440}.png`, `menu-*`, `product-*`, `cart-*`, `checkout-*`, `menu-zoom-200.png` and `checkout-nojs-390.png`. Agent visually inspected home-1440, home-390, product-320 and cart-390. Main content and actions were legible and unclipped. These checks are not human owner acceptance or an exhaustive accessibility audit. Initial favicon 404 was fixed with a local SVG icon; the later fresh no-JavaScript session had no failed resources.

## Remaining

Owner-supplied product content, licensed photos, allergens, pickup details and policies are still required. Browser tests used synthetic products, no authenticated staff browser session and no real notifications/payment. Phase 3 must add slot scheduling, server contact validation, atomic/idempotent placement, concurrent price/availability/discount checks, safe status transitions and payment receipt handling. Historical OrderItem.cake still has its legacy cascade behavior; preserve history when implementing Phase 3 deletion policies. No production deployment has been performed.
