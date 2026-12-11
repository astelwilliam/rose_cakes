# Route contracts

Target contracts; keep existing customer URLs where practical. HTML forms are the default. Mutations require CSRF protection except authenticated provider webhooks.

| Route | Method | Access and contract |
| --- | --- | --- |
| /, /catalog/, /cake/:id/ | GET | Public; only active products; missing product 404 |
| /search/, /search-results/, /search-suggestions/ | GET | Public; bounded query length and result size; invalid category returns controlled validation response |
| /cart/ | GET | Current session only; authoritative totals and stale-item notices |
| /add-to-cart/:id/ | POST | Validate selected variant and quantity; CSRF; redirect or explicit JSON response |
| /remove-from-cart/:id/ | POST | Current session only; CSRF; identify variant line, not only cake |
| /cart/update/ | POST | Target new route; validate line and quantity boundaries |
| /buy-now/:id/ | POST | Validate variant; do not silently destroy an existing cart |
| /apply-coupon/ | POST | Validate code and retain candidate in session; revalidate on checkout |
| /checkout/ | GET, POST | GET review; POST validation and idempotent atomic placement; errors preserve form data |
| /order-confirmation/:id/ | GET | Owner/staff/authorized guest only; unauthorised lookup 404 to avoid revealing existence |
| /order-history/ | GET | Authenticated customer; correct /login/ redirect with safe return path |
| /register/, /login/ | GET, POST | Validated forms; login throttling and safe local redirect |
| /logout/ | POST | CSRF; terminate current session |
| /password-reset/ and reset confirmation | GET, POST | Target routes; expiring tokens, generic responses and throttling |
| /admin/, /store-admin/ | GET and appropriate POST | Explicit staff permissions; object/action authorization on every mutation |
| /store-admin/store-settings/ | GET, POST | Store-settings permission; validate actual model fields |
| /privacy-policy/, /terms-conditions/ | GET | Render real templates; add contact and cancellation/refund routes |
| /webhooks/payments/:provider/ | POST | Optional; verify raw-body signature, deduplicate events, validate amount/currency/order and apply allowed transitions |
| /health/ | GET | Target operational endpoint; minimal non-sensitive status |

## Error semantics

Use 400 for malformed submitted values, 403 for CSRF failure, 404 for absent/private resources, 405 for unsupported methods, 409 for checkout conflicts where JSON is used, and 429 for throttling. HTML forms may render validation errors with 200, provided the error is explicit and no write occurs.

Never expose a Django debug page in production. Client success notifications must follow confirmed server success. Use a consistent JSON structure when requested: success, field errors or safe message, and relevant updated totals.

## Compatibility

Legacy cake-ID cart entries require conversion to explicit variants or a clear selection prompt. Do not guess a variant when multiple choices exist. Existing order URLs must gain authorization before any redirect to a new public-reference URL.
