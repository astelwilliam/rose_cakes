# Product requirements

## Goal and baseline

Enable a customer to choose a cake, reserve a valid pickup slot, submit an accurate order and receive its status. Enable authorized staff to manage products and fulfillment.

Working defaults: one store, INR, Asia/Kolkata, pickup first, guest checkout allowed, pay-at-pickup enabled. These are assumptions for development, not confirmed store policies. Delivery, online payment and WhatsApp are staged capabilities, disabled until configured and tested.

## Release requirements

| ID | Requirement | Acceptance |
| --- | --- | --- |
| CAT-01 | Browse active products by category and search | Empty results, malformed filters and missing products produce useful responses without server errors |
| CAT-02 | Product details and explicit variants | Each available weight/flavour/eggless combination has a server-owned price; unavailable variants cannot be ordered |
| CAT-03 | Store-owned product content | Name, description, image, ingredients/allergens, portions and lead time are editable; no invented reviews or unsupported dietary claims |
| CART-01 | Session cart | Variant, quantity and cake message survive navigation; add/update/remove use POST; server recalculates prices |
| CART-02 | Changed catalogue handling | Removed/unavailable items or changed prices are explained before checkout; no silent substitutions |
| CHK-01 | Guest and account checkout | Validate name, email, contact number, variant, quantity and fulfillment slot on the server |
| CHK-02 | Scheduling | Enforce store timezone, opening hours, holidays, lead time, cutoff and slot capacity at submission |
| ORD-01 | Reliable placement | Repeated submission creates one order; order/items/discount use/slot reservation commit together or all roll back |
| ORD-02 | Private order access | Customers see only their orders; guests use an authorized session or expiring secure link; staff have explicit permissions |
| ORD-03 | Fulfillment workflow | Staff can move orders through permitted states; record actor, time and reason for cancellation |
| DISC-01 | Consistent discount | At most one coupon or automatic offer by default, using the better valid discount; totals never become negative; usage limits hold under concurrent requests |
| AUTH-01 | Accounts | Registration, login, POST logout, account history and email password reset work with generic reset responses |
| ADM-01 | Store management | Authorized staff manage products, availability, slots, orders and store settings; customers cannot access these tools |
| NOT-01 | Transactional email | Confirmation and status notifications are recorded, retried on transient failure and observable without exposing message contents in production logs |
| INFO-01 | Store information | Contact, pickup information, privacy, terms and cancellation/refund pages render; owner supplies final policy wording |
| OPS-01 | Launch readiness | HTTPS, production settings, monitored service health, persistent uploads and a tested database/media restore |

## Staged requirements

- PAY-01: optional online payment with verified server status, idempotent webhooks and separate payment/fulfillment state.
- WA-01: optional consent-aware WhatsApp notifications with supported templates and delivery tracking.
- DEL-01: optional delivery with validated service area, address, fee and slot availability.
- SEO-01: product/page metadata, canonical URLs, sitemap and crawler configuration. Keep nonproduction deployments out of indexing.

## Out of initial scope

Multi-store operation, marketplace sellers, subscriptions, loyalty points, live driver tracking, a mobile app and AI support chat. Add only after a concrete store need is confirmed.

## Definition of release completion

All release requirements have passing evidence in TEST-PLAN and PROGRESS, production content is supplied, the owner has reviewed the customer and staff flows, and deployment is explicitly authorized. A successful build or HTTP 200 alone is insufficient.
