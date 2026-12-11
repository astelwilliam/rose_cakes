# User experience specification

## Design direction

Use a clear, mobile-first cake shop layout with real product photography, readable prices and restrained motion. Preserve the Rose Cakes identity pending owner assets. Product selection and pickup instructions take priority over decoration.

## Pages and states

Working palette discussed with the user: warm cream `#FFF8F2` background, deep rose `#9B304D` primary actions, soft blush `#F5DFE4` supporting surfaces, dark cocoa `#352622` text. Pair large cake photography with serif headings and readable body text. This is the Phase 2 direction; no visual implementation or owner visual acceptance is claimed yet.

| Page | Required content and behavior |
| --- | --- |
| Home | Store identity, featured products, pickup information, menu action, truthful offers and contact |
| Menu/search | Category filters, search, image/name/from-price cards, empty state and pagination |
| Product | Photos, description, allergens, explicit variant selection, price, availability, lead time and cake message |
| Cart | Selected options, quantity, remove action, discount feedback and complete subtotal/total |
| Checkout | Guest/account choice, contact details, valid pickup slot, payment method and review summary; inline errors preserve nonsecret fields |
| Confirmation | Private order reference, items, amount, payment state, pickup details and next steps |
| Account | Login/register/reset and only the current customer's order history |
| Store administration | Role-appropriate navigation, product editing, order filters, status actions and settings validation |
| Information | Contact, pickup, privacy, terms and cancellation/refund content |

## Interaction requirements

- Distinguish saving, success, validation failure and service failure. Prevent duplicate submission in the UI and enforce idempotency on the server.
- Display currency consistently with two decimal places. Announce price or cart changes accessibly.
- Never label an order paid until server-side payment verification succeeds.
- Preserve a cart when authentication is required; do not silently replace it during buy-now.
- If a slot fills or a price changes, show the reason and ask the customer to review the updated order.
- Unconfigured optional integrations must not present active buttons that cannot work.

## Accessibility and responsive checks

Check 390px and 1440px widths, plus a narrow 320px layout and zoom. No horizontal overflow or clipped primary actions. Use labelled inputs, visible keyboard focus, logical headings, meaningful alt text, sufficient contrast and errors linked to fields. Support keyboard operation and reduced motion. Provide a usable basic order flow without dependence on decorative JavaScript.

## Content dependencies

Real logo/photos, product descriptions and allergens, opening hours, store location, contact details and owner-approved policies are needed before launch. Development sample content must be visibly labelled and excluded from production seeding.
