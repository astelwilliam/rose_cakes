# Test and acceptance plan

## Baseline evidence

See ../SITE-AUDIT.md and ../site-http-checks.json. The initial audit verified HTTP rendering only for normal public pages, found broken policy/auth/filter routes, and inspected source. Browser/mobile and authenticated purchase flows were not verified. Existing test modules are placeholders.

## Required automated coverage

| Layer | Cases | Requirements |
| --- | --- | --- |
| Unit | Decimal totals, rounding, offer/coupon selection, validity boundaries and date rules | DISC-01, CHK-02 |
| Database integration | Checkout rollback, concurrent final slot, coupon usage limit and duplicate submission | ORD-01 |
| Authorization | Other customer's order, guessed guest order, ordinary user versus staff roles | ORD-02, ADM-01 |
| Views/forms | Invalid category, missing coupon field, malformed contact/date, missing product and broken policy routes | CAT-01, CHK-01, INFO-01 |
| Cart | Multiple variants, quantity limits, changed price, deleted/unavailable product and session persistence | CART-01, CART-02 |
| Notifications | Persisted job, retries, deduplication and sanitized failures | NOT-01 |
| Payment adapter | Forged signature, wrong amount/currency, replay, out-of-order event and late payment | PAY-01 |
| Browser | Guest order, registered order, staff fulfillment, validation feedback and responsive layout | Core journey |

Run transactional/concurrency tests against isolated PostgreSQL, not only SQLite. Use synthetic fixtures and mock external sends/charges. Never run destructive fixture setup against the user's local working database.

## Browser scenarios

At desktop 1440px and mobile 390px: home -> menu -> choose variant -> add/update cart -> apply discount -> choose valid pickup -> review -> place -> private confirmation. Repeat logged in and verify history. Check keyboard use, labels, focus, zoom, errors, missing images and browser console/network failures.

Staff scenario: authorized login -> edit product -> receive order -> confirm -> prepare -> mark ready -> record payment receipt -> mark picked up. Ordinary customer must fail direct access to each management action.

## Commands

Current baseline check: `docker compose exec web python manage.py check`.
Current test discovery: `docker compose exec web python manage.py test` (currently no meaningful coverage).
Rebuild test commands and browser runner will be added once the isolated environment exists; do not claim they already run.

## Evidence record

For each phase record revision/file scope, command or scenario, environment, result, artifact and remaining limitation. Separate automated browser checks from human visual acceptance and real provider delivery. A mocked payment test does not establish live payment readiness.

## Release gate

All core scenarios pass; no unresolved critical/high permission or money-integrity defects; no unexpected HTTP 500; product/content review complete; restore rehearsal succeeds; chosen integration sandbox tests pass; owner review and deployment authorization recorded.
