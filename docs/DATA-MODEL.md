# Data model and invariants

Target schema; migrations are not implemented. Prefer additive migrations and explicit backfills over replacing existing tables.

| Entity | Main fields and constraints |
| --- | --- |
| Category | Name, slug, active flag, display order |
| Cake | Existing identity, name, slug, description, category, photos, allergens, active flag, lead time |
| CakeVariant | Cake, SKU, explicit weight/portion, flavour, eggless flag, decimal price, availability; unique SKU and option combination |
| PickupSlot | Start/end timestamps, capacity, reserved/committed count, closed flag; nonnegative capacity and end after start |
| Coupon/Offer | Code or offer identity, type/value, validity, eligible rules, usage limit; bounded percentage and nonnegative amounts |
| Order | Public random reference, optional user, contact snapshot, pickup slot, fulfillment status, currency, subtotal/discount/fee/tax/total, idempotency key |
| OrderItem | Order, optional retained product/variant reference, immutable name/options/unit-price snapshot, positive quantity, cake message |
| DiscountRedemption | Order and discount reference, recorded amount; unique per applicable order, transactionally limited |
| Payment | Order, method, expected amount/currency, provider reference, payment status, captured/refunded amounts |
| PaymentEvent | Provider event ID unique, signature validation result, processing status and timestamp; redact payload storage |
| OrderStatusEvent | Order, previous/new status, staff/system actor, timestamp and reason |
| NotificationJob | Order/event/channel, unique deduplication key, status, attempt count, next attempt and redacted last error |
| SiteSettings | Existing site/contact fields, timezone, currency, opening rules and feature switches; validated singleton |

Delivery addresses and delivery-zone rules are added only when DEL-01 is selected. Store business data as order snapshots where later settings changes must not alter historical records.

## Monetary rules

Use decimal money and integer provider subunits, never binary floats. Recompute prices from active variants. Sum line subtotals, apply one best eligible discount, then explicit configured fees/tax. Do not invent a tax rate: owner/accounting input is pending. Record components separately and enforce total >= 0. Establish one documented rounding rule with test cases before implementing online payment.

## States

Pickup fulfillment: pending -> confirmed -> preparing -> ready_for_pickup -> picked_up. Pending/confirmed can be cancelled under configured policy; later cancellation requires a privileged action and reason. Reject invalid backward transitions.

Payment states are independent: unpaid, pending, paid, failed, partially_refunded, refunded. Pay-at-pickup remains unpaid until authorized staff records receipt. A cancelled order is not automatically a refunded payment.

## Transactional constraints

Checkout locks the relevant slot and limited-use discount rows, verifies availability, writes order/items/redemption/outbox and commits once. Reuse of the same checkout idempotency key returns the same order without additional stock/slot/coupon consumption. Enforce uniqueness in the database, not only in application code.

## Migration sequence

1. Back up and count existing products, orders, users and files; do not assume the currently empty catalogue means all data is disposable.
2. Add nullable/new fields and tables; create one variant per existing cake from its stored price and weight.
3. Backfill historical order item snapshots; preserve amounts and record any unavailable historic detail rather than guessing.
4. Validate counts, totals and image references on a database copy before adding strict constraints.
5. Rehearse SQLite-to-PostgreSQL transfer separately, including identities, sequences and relations. Keep source volume and backup until acceptance.
