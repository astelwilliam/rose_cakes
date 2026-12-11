# Decisions and owner inputs

## Working technical decisions

| ID | Decision | Reason/status |
| --- | --- | --- |
| D-01 | Keep Django templates and Docker | Existing stack; avoids an unnecessary separate frontend |
| D-02 | Phased rebuild with preserved legacy data | User requested rebuild; no data deletion requested |
| D-03 | PostgreSQL for isolated rebuilt checkout | Enables realistic concurrency and row-lock tests; not installed/configured yet |
| D-04 | Pickup and pay-at-pickup baseline | Matches current checkout; business confirmation pending |
| D-05 | One best discount, no stacking by default | Simple predictable totals; provisional business rule |
| D-06 | Persist notification jobs, send outside checkout | Prevents provider failures from losing valid orders |
| D-07 | Optional payment/WhatsApp/delivery disabled initially | Requires provider and operational inputs |

## Owner inputs by milestone

| Input | Needed before | Development fallback |
| --- | --- | --- |
| Store timezone/currency/location/contact | Real catalogue review | Asia/Kolkata and INR; labelled placeholder contact |
| Products, variants, prices, photos and allergens | Content acceptance | Clearly labelled synthetic fixtures |
| Pickup hours, holidays, lead time and slot capacity | Real ordering acceptance | Configurable test rules only |
| Discount stacking and cancellation/refund rules | Business acceptance | One best discount; no invented final policy |
| Pickup only or delivery; service area/fees if delivery | Delivery implementation | Pickup only |
| Online payment requirement and gateway account | Payment integration | Pay-at-pickup |
| Email sender/domain/provider | Real email delivery test | Local captured messages |
| WhatsApp requirement and business sender | WhatsApp integration | Disabled |
| Domain/hosting and backup retention/recovery goals | Production setup | Local Docker |
| Final policy text and applicable tax treatment | Launch | Draft content only; no invented tax rate |

Do not collect secrets in this document. Enter credentials through environment configuration when needed. Unresolved business inputs do not block foundation work.

## History

2026-12-11: user requested a standard approach, then requested all required Markdown files before rebuilding. Documentation baseline created. No reference competitor selected. Old TODO files contain conflicting historical delivery/pickup plans and must not override this baseline or future user instructions.
