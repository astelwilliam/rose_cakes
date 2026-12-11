# Milestones and local commits

The user authorized local commits for each completed milestone on 2026-12-11. No push or deployment is authorized by that request.

| Milestone | Deliverable | Required evidence | Status |
| --- | --- | --- | --- |
| M0 | Preserved source baseline and rebuild documentation | Source hash verification, valid document links, secret exclusions | In progress |
| M1 | Backup and isolated environment tooling | Script checks; explicitly record runtime checks if blocked | In progress |
| M2 | Working isolated runtime and verified data recovery | Actual backup/restore, PostgreSQL migrations and HTTP health | Pending |
| M3 | Foundation and security fixes | Regression and authorization tests | Pending |
| M4 | Catalogue, variants and cart | Catalogue/cart tests and responsive review | Pending |
| M5 | Checkout and staff fulfillment | Full journey, atomicity and concurrency tests | Pending |
| M6 | Accounts and notifications | Reset flow, outbox and retry tests | Pending |
| M7 | Selected optional integrations | Applicable sandbox checks | Pending selection |
| M8 | Release candidate | Content acceptance, production checks and restore rehearsal | Pending |

Use a separate commit for each completed milestone. A tooling commit does not mean its runtime is verified. Record the commit subject here and obtain its exact hash from `git log --oneline`; do not claim a commit before Git reports success. Update PROGRESS and HANDOFF with checks and remaining limitations.

Milestones group deliverables; phase/task IDs remain in TASK-CHECKLIST. Split a milestone further if that makes its result independently reviewable.
