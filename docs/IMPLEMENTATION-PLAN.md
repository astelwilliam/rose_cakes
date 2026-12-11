# Phased implementation plan

Documentation is the current task. All code phases below are pending; this file does not claim implementation or authorize deployment, paid services or external messages.

## Phase 0: baseline and preservation

- Inventory source, current data, uploads and Compose volumes; establish version-control status.
- Back up database and media and verify the backup can be read/restored in isolation.
- Establish an isolated rebuild Compose project with PostgreSQL and synthetic fixtures; preserve the running legacy service and its volume.
- Deliverable: reproducible development setup and recorded rollback point.

## Phase 1: foundation and known defects

- Split environment configuration, add safe secret handling and production settings placeholders.
- Fix policy templates, login redirects, invalid filters, store-settings field mismatch, owner checks and staff permissions.
- Make mutations POST-only and add meaningful regression tests.
- Exit: previously failing routes behave correctly and negative authorization tests pass.

## Phase 2: catalogue and storefront

- Implement variant model/backfill, product validation and staff product editing.
- Rebuild shared layout, menu/search and product pages using UX-SPEC.
- Implement session cart with variant identity, availability and price-change handling.
- Exit: CAT and CART acceptance criteria pass at desktop/mobile widths using labelled fixtures.

## Phase 3: checkout and fulfillment

- Implement slot scheduling, server validation, consistent discount rules and authoritative money calculations.
- Add idempotent atomic checkout, private guest/customer order views and staff transitions.
- Keep pay-at-pickup as the working baseline; record actual payment receipt separately.
- Exit: concurrent slot/coupon tests, retry tests and guest/account/staff journey pass.

## Phase 4: accounts and email

- Complete reset flow, account history and safe session redirects.
- Add notification outbox/worker, retry monitoring and test adapter.
- Configure real sending only when the owner supplies a provider and approves recipient testing.
- Exit: local notification and account tests pass; real delivery status is reported separately.

## Phase 5: selected optional integrations

- Add online payment in sandbox if selected; implement verification, webhook idempotency and reconciliation.
- Add WhatsApp and delivery only if selected, using confirmed operational rules.
- Exit: relevant integration tests pass; omitted capabilities remain visibly disabled.

## Phase 6: release preparation

- Load owner-approved content, review accessibility/mobile behavior and complete metadata.
- Configure production server, HTTPS, monitoring, persistence and automated backups for the chosen host.
- Rehearse migration and restore; document release/rollback steps and owner acceptance.
- Exit: release checklist passes. Publish only with explicit deployment authorization.

## Execution discipline

Implement small testable slices. Update PROGRESS after each phase with evidence and blockers. Do not automatically carry forward legacy TODO business rules, obsolete checklist ticks or credentials. Resolve technical choices within scope; request owner input only when it blocks the relevant phase.
