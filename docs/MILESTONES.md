# Milestones and local commits

The user authorized local commits for each completed milestone on 2026-12-11. No push or deployment is authorized by that request.

| Milestone | Deliverable | Required evidence | Status |
| --- | --- | --- | --- |
| M0 | Preserved source baseline and rebuild documentation | 211 source backup hashes verified; baseline commit 803f829 | Baseline committed |
| M1 | Backup and isolated environment tooling | Backup script executed successfully; separate Compose environment built; commit c615b50 | Verified and committed |
| M2 | Working isolated runtime and verified data recovery | Integrity/count/image checks passed; PostgreSQL migrations and HTTP health passed; no users/orders available for behavioral recovery tests | Verified with limits |
| M3 | Foundation and security fixes | 13 passing PostgreSQL tests, live HTTP, healthy build and migration checks; see PROGRESS | Verified |
| M4 | Catalogue, variants and cart | Catalogue/cart tests and responsive review | Pending |
| M5 | Checkout and staff fulfillment | Full journey, atomicity and concurrency tests | Pending |
| M6 | Accounts and notifications | Reset flow, outbox and retry tests | Pending |
| M7 | Selected optional integrations | Applicable sandbox checks | Pending selection |
| M8 | Release candidate | Content acceptance, production checks and restore rehearsal | Pending |

Use a separate commit for each completed milestone. A tooling commit does not mean its runtime is verified. Record the commit subject here and obtain its exact hash from `git log --oneline`; do not claim a commit before Git reports success. Update PROGRESS and HANDOFF with checks and remaining limitations.

Milestones group deliverables; phase/task IDs remain in TASK-CHECKLIST. Split a milestone further if that makes its result independently reviewable.
