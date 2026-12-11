# Rose Cakes: local audit and standard launch plan

Date: 2026-12-11. Scope: live HTTP checks and source review; no application changes.

## Verified live

19 requests are recorded in site-http-checks.json. Redirects were followed.

- HTTP 200: homepage, catalogue, empty cart, empty checkout, login, registration, search, suggestions, search results, and Django admin login.
- HTTP 500: privacy policy and terms pages. Corresponding templates are absent from the source tree.
- HTTP 500: nonnumeric category input on catalogue, search, search-results and search-suggestions.
- Order history and custom store dashboard redirect unauthenticated users to /accounts/login/, which returns 404. The actual login route is /login/.
- A nonexistent cake returns the expected 404.
- Catalogue contains no product detail links. Product purchase flow could not be exercised.

HTTP 200 confirms rendering, not functional or visual correctness. Browser automation was unavailable (browser access host unavailable). Mobile layout, keyboard accessibility, JavaScript behavior, authenticated flows, orders and payment were not tested. No customer records or orders were created. Existing test modules contain no tests.

## Source findings: fix before launch

1. Critical: rose_cakes/views.py order_confirmation fetches orders by sequential ID without ownership or guest-session authorization. Restrict access to the customer, authorized staff, or a secure guest access mechanism.
2. High: store_admin_app/views.py checks login only, not staff permission. Regular customers must not access store administration.
3. High: custom store settings references store_name/store_address/store_phone/store_email, but the model defines site_name/address/phone/email. Saving will encounter missing attributes.
4. High: checkout validates date format only; server-side checks for past dates, lead time, customer fields and business capacity are missing.
5. High: coupons and offers can stack beyond the total. Coupon counters and order/item writes lack a transaction and concurrency protection. Define stacking rules, bound discounts, and prevent duplicate submission.
6. Medium: coupon application stores a session value that checkout does not read; cart totals do not reflect it.
7. Medium: cart mutations and logout accept GET requests. Require POST with CSRF protection for state changes.
8. High for deployment: DEBUG is enabled, a development secret is in source, and Docker uses runserver. Introduce production configuration, environment secrets, a production server, HTTPS and backup/restore checks.

These are source findings, not reproduced authenticated exploits.

## Standard scope and integrations

| Area | Existing state | Work required |
| --- | --- | --- |
| Catalogue | Cake/category models, images, single weight and price | Real products, licensed photos, flavour/weight variants, eggless choice, allergens, availability and cake message |
| Orders | Guest checkout, account history, pickup date, statuses | Server validation, scheduling slots/cutoff, capacity, private confirmation, consistent totals and staff workflow |
| Payments | Pay-at-pickup text; unused Razorpay template fragment | Keep pay-at-pickup initially, or add gateway server orders, signature verification, verified payment status, refunds and duplicate-event protection |
| Email | Console output in Docker | Verified sender domain, transactional provider credentials, order confirmations, password reset, retries and failure logs |
| WhatsApp | Partial API helper; credentials absent; failures swallowed | Business sender setup, approved templates where required, consent, delivery status and retry handling |
| Delivery, if offered | No delivery address model | Address/pincode serviceability, fees, delivery slots and operator workflow; courier integration only when needed |
| Administration | Django admin and incomplete custom screens | Staff roles, product management, order acceptance/preparation/pickup, notification audit trail |
| Production | Local Docker and persistent SQLite/uploads | Domain, HTTPS, production app server, secrets, monitored backups, durable media, error monitoring; consider PostgreSQL as concurrency grows |
| Discovery | Basic metadata fields | Product metadata, sitemap, robots configuration, share images and search indexing setup |
| Store information | Policy routes broken | Owner-approved privacy, terms, cancellation/refund, pickup/delivery and contact content |

Payment integration reference: https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/
Razorpay requires server-side payment signature verification and payment status verification.

WhatsApp reference: https://www.twilio.com/docs/whatsapp/key-concepts
Approved templates are needed outside the 24-hour customer service window; the current free-form helper alone does not cover that notification flow.

## Delivery sequence

1. Fix permissions, broken routes, settings fields and checkout integrity; add regression tests.
2. Add clearly labelled sample products and test guest/customer orders, discounts, staff access and mobile/desktop interactions in an isolated test database.
3. Configure real catalogue and store details; add email and optional online payment in sandbox mode.
4. Add WhatsApp and delivery only if required by store operations.
5. Verify production configuration, backups and the complete order flow before publishing.

Owner inputs eventually needed: product/pricing content, store details, pickup hours and lead times, delivery area if applicable, payment account if online payment is wanted, sender domain/email, and WhatsApp business sender if notifications are wanted. Enter credentials through environment configuration, not chat or source code.
