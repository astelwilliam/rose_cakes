# Security requirements

## Authorization

- Enforce customer ownership on order detail/history. For guests use session-bound access or expiring random tokens; sequential IDs are not authorization.
- Require explicit staff permissions for management routes and actions. Authentication alone is insufficient.
- Test all authorization rules server-side, including direct URL requests, not merely hidden buttons.

## Input and transaction integrity

- Validate checkout with Django forms and service-level business rules. Reject past/closed/full slots, invalid quantities, unavailable variants and malformed contacts.
- Use POST and CSRF protection for cart, coupon, logout and staff mutations. Verify provider signatures for CSRF-exempt webhooks.
- Prices, discounts, fees and payment state come from trusted server data. Use atomic writes, database constraints and idempotency.
- Restrict upload size/type, verify actual image content and serve uploads without script execution. Do not accept arbitrary HTML as cake messages or descriptions.

## Sessions and privacy

Production cookies must use secure transport and appropriate HttpOnly/SameSite settings. Validate return URLs. Throttle login/reset and sensitive public endpoints. Give generic reset responses. Avoid raw customer details, message bodies and secrets in logs.

Keep order pages private and non-indexable. Define retention, customer-access and deletion handling with the owner; avoid inventing legal retention periods. Payment card data should remain with the gateway.

## Configuration and dependency hygiene

Use a fresh environment-provided production secret, DEBUG=false, explicit hosts and HTTPS configuration. Do not reuse credentials embedded in historical notes. If any historical credential is in use, the owner must replace it before release.

Use a production server, inspect dependencies for relevant advisories, pin tested versions and document updates. A local Docker container alone is not a production security boundary.

## Release evidence

Required negative tests: customer accessing another order; guest guessing IDs; customer accessing staff endpoints; CSRF failure; malformed checkout; duplicate placement; forged/replayed payment event; oversized/invalid upload. Record outcomes and unresolved findings in PROGRESS.
