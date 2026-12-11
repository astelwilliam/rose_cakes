# Architecture

## Working decisions

Retain Python, Django templates and Docker. Avoid a separate frontend framework or public API until required. Use Django forms for input validation, ORM queries for persistence and focused service functions for business transactions. Choose and pin supported dependency versions during implementation; existing pins are a baseline, not a dependency-security approval.

Use PostgreSQL for the rebuilt transactional environment so row locking and concurrent slot/coupon tests match production. Keep the legacy SQLite volume intact. Introduce a separate rebuild Compose project and database volume before any migration; do not repoint the running prototype implicitly.

## Proposed application layout

```text
rose_cakes-master/
  cake_store/       # URLs, environment-specific settings, entry points
  rose_cakes/       # Existing catalogue, customer and order domain
    forms/         # Input validation
    services/      # Pricing, checkout, scheduling and order transitions
    integrations/  # Payment and notification adapters
    tests/         # Unit and database integration tests
  store_admin_app/ # Permission-controlled staff workflows
  templates/       # Shared page structure
  static/          # Maintained CSS, JavaScript and images
```

This is a target structure, not a claim that these paths exist. Introduce modules as needed; retain migration history and avoid moving models between Django apps solely for organization.

## Request and side-effect boundaries

Views authenticate/authorize, validate forms, call services and return a response. Services compute authoritative totals and perform atomic database writes. Provider calls occur outside database transactions.

Persist notification jobs with the order transaction. A worker management command sends pending jobs, records attempts and retries transient failures with bounded backoff. Do not lose a notification because the HTTP request ended; do not roll back a valid order because email is down.

Online payment reserves a slot with an expiry and creates a pending payment record. Gateway operations and webhooks reconcile that record idempotently. Expiry releases the reservation; late payment requires reconciliation rather than silently overselling a slot.

## Runtime

Development: Django app, PostgreSQL, notification worker and local console/test adapters under Compose. Production: production WSGI server behind HTTPS, PostgreSQL, worker, static delivery and durable uploaded-media storage. Add a reverse proxy or managed equivalent according to the selected host.

Health readiness should verify required dependencies without creating data or contacting paid external services. Log request IDs, error classes and provider correlation IDs; redact secrets and customer content.

## Preservation

Capture a database/media backup and inventory before schema work. Rehearse data conversion on a copy. Preserve historical prices and product names in order snapshots; do not cascade-delete order history when a product is retired. Original assets and database remain recoverable until migration and owner review succeed.
