# Hands-on rebuild checklist

Status: Phase 0 infrastructure is verified with the recovery limitations in [PROGRESS](PROGRESS.md); Phases 1 and 2 are verified for local development. Phase 2 owner content and acceptance remain pending; see [verification](PHASE2-VERIFY.md). This checklist operationalizes [the implementation plan](IMPLEMENTATION-PLAN.md); it does not replace its acceptance criteria.

## P0: preserve and isolate

- [x] P0-01 Inspect repository status, existing edits, runtime availability, containers, ports and volume mappings.
- [x] P0-02 Inventory current database records and uploaded media without exposing customer details.
- [x] P0-03 Create consistent database/media backups and record their paths and integrity checks.
- [x] P0-04 Restore into an isolated location and validate counts, relations and representative images. Empty business tables limit behavioral recovery evidence.
- [x] P0-05 Create the separate rebuild Compose environment with PostgreSQL and a free local port.
- [x] P0-06 Document exact startup/test commands and preserve legacy storage; legacy HTTP returned 200 after restart.

Exit evidence: backup/restore result, environment map and reproducible isolated startup.

## P1: foundation and regression fixes

- [x] P1-01 Introduce environment-based settings and a placeholder-only configuration example.
- [x] P1-02 Add missing policy templates and correct authentication redirects.
- [x] P1-03 Handle malformed category and coupon input without server errors.
- [x] P1-04 Enforce order ownership and guest authorization.
- [x] P1-05 Enforce staff permissions and fix store-settings model-field mismatches.
- [x] P1-06 Make cart/logout mutations POST-only with CSRF protection.
- [x] P1-07 Run regression and negative authorization tests in isolation.

Exit evidence: prior reproduced route failures resolved; permission and mutation tests pass.

## P2: catalogue and storefront

- [x] P2-01 Add variants and rehearse additive backfills using copied data. Restored real database is empty of products; nonempty backfill coverage uses synthetic legacy records.
- [x] P2-02 Implement product/variant validation and staff editing. Django admin inline/standalone editing and model permissions tested; customer integration remains P2-04/05.
- [x] P2-03 Add clearly labelled, repeatable development fixtures. Isolated DEBUG rebuild only; production-hidden.
- [x] P2-04 Build shared layout, menu/search and product pages from UX-SPEC. Real photos/content pending; labelled placeholders used.
- [x] P2-05 Implement variant-aware cart, quantity limits and stale-product/price feedback. Signed review quotes, unavailable-item blocking and removal tested.
- [x] P2-06 Check desktop/mobile layout, keyboard behavior and catalogue/cart tests. 44 regressions, 27 browser assertions and no-JS flow passed; owner review pending.

Exit evidence: CAT and CART requirements pass; screenshots and test results recorded separately.

## P3: checkout and fulfillment

- [ ] P3-01 Implement configurable opening rules, lead time, holidays and pickup slots.
- [ ] P3-02 Implement server-side contact, item and slot validation.
- [ ] P3-03 Implement decimal totals, rounding and one-best-discount behavior.
- [ ] P3-04 Implement atomic placement, slot/coupon concurrency protection and idempotency.
- [ ] P3-05 Implement private confirmation/history and authorized staff status transitions.
- [ ] P3-06 Record pay-at-pickup receipts separately from fulfillment status.
- [ ] P3-07 Run guest/customer/staff flows, rollback and concurrent-submission tests.

Exit evidence: complete synthetic order journey and transaction-integrity checks pass.

## P4: accounts and notifications

- [ ] P4-01 Complete registration/login/logout/reset and safe return navigation.
- [ ] P4-02 Implement persistent notification jobs, worker, deduplication and bounded retries.
- [ ] P4-03 Test order/reset/status messages with local captured email.
- [ ] P4-04 Configure a real sender only when credentials and recipient-testing authorization are available.

Exit evidence: local account/notification tests pass; real delivery explicitly marked verified or pending.

## P5: optional integrations

Select only the capabilities required by the store. Unselected items are deferred, not failed.

- [ ] P5-01 Record whether online payment, WhatsApp and delivery are selected.
- [ ] P5-02 If selected, implement sandbox payment creation, signature verification and reconciliation.
- [ ] P5-03 Test payment replay, incorrect amounts, lost callback, reservation expiry and refunds.
- [ ] P5-04 If selected, implement consent/template-aware WhatsApp delivery and retry visibility.
- [ ] P5-05 If selected, implement delivery address, service-area, fee and scheduling rules.
- [ ] P5-06 Verify absent optional credentials leave the core shop usable.

Exit evidence: selected sandbox scenarios pass; no claim of live readiness based on mocks alone.

## P6: release readiness

- [ ] P6-01 Load owner-reviewed product, contact and policy content; remove development fixtures from release data.
- [ ] P6-02 Verify accessibility, responsive flows, metadata and nonpublic-page indexing controls.
- [ ] P6-03 Configure production server, HTTPS, secrets, persistent storage and monitoring.
- [ ] P6-04 Rehearse migration, backups, restore and a data-aware rollback plan.
- [ ] P6-05 Complete test-plan release checks and record owner acceptance.
- [ ] P6-06 Obtain explicit deployment authorization before publishing.
- [ ] P6-07 After authorized deployment, verify public pages and the agreed safe order scenario.

Exit evidence: release record identifies version, migrations, test evidence, authorization and recovery procedure.

## Completion entry

For every completed task, record task ID, files, test command/scenario, result and remaining limitation. If blocked, record the exact dependency and next action instead of checking the box.
