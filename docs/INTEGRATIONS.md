# Integration plan

No provider has been connected by this planning task. Start with local adapters and sandbox credentials. Recheck provider documentation when implementation begins; do not copy dormant payment code into the rebuilt flow.

| Integration | Phase | Required owner inputs | Verification |
| --- | --- | --- | --- |
| Transactional email | Core release | Sender domain/address and chosen provider account | Confirmation, status change and reset reach test recipients; failures retry without duplicate sends |
| Online payment | Optional stage | Gateway account, allowed methods and refund policy | Success/failure/cancel, verified amount, duplicate webhooks, lost browser callback and refund reconciliation |
| WhatsApp | Optional stage | Business sender, consent wording, approved templates and provider account | Template delivery, invalid number, provider failure and delivery-status handling |
| Delivery | Optional stage | Service areas, fee rules, hours and fulfillment operator | In/out-of-area addresses, fee boundary, unavailable slot and cancellation |
| Hosting/domain | Release | Selected host, domain and authorized access | HTTPS, health, logs, persistence and restore |
| Search indexing/analytics | After core flows | Domain ownership and measurement preference | Index only intended public pages; no customer identifiers in analytics |

## Email

Development uses console or captured test email. Production uses a verified sender and configurable provider credentials. Use persisted notification jobs, deduplication, bounded retries and staff-visible failure status. Configure domain authentication according to the selected provider. Do not send live messages during automated tests.

## Payments

Razorpay is a candidate given the existing INR code, not a selected commercial commitment. Create provider orders on the server and store provider references. Verify signatures and payment state server-side, validate amount/currency and handle webhook replay. Browser redirects never prove payment. Separate cancellation, payment capture and refund operations.

Reference: [Razorpay Standard Checkout](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/), consulted during the baseline audit. Implementation must reverify the current contract.

## WhatsApp

The existing helper is incomplete and hides failures. Replace hard-coded API-version assumptions with a maintained adapter and observable errors. Free-form messages do not cover every notification scenario; approved templates are needed outside the customer service window.

Reference: [WhatsApp concepts](https://www.twilio.com/docs/whatsapp/key-concepts), consulted during the baseline audit. Choose direct Meta or a provider when the business account is ready; do not integrate both by default.

## Environment contract

Planned names include DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS, DATABASE_URL, EMAIL_BACKEND, EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL and provider-specific sandbox keys. Document final names in a placeholder-only .env.example during implementation. Never put actual secrets into Markdown, source control or browser code.

Optional services remain disabled unless their configuration is valid. Missing optional credentials must not prevent browsing or pay-at-pickup checkout.
