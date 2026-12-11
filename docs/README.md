# Rebuild documentation

Status: planning baseline, 2026-12-11. The user requested a standard cake-shop rebuild and documentation first. Technical defaults below are working decisions; owner-specific business details remain provisional.

| Document | Purpose |
| --- | --- |
| [Requirements](REQUIREMENTS.md) | Release scope, user journeys and acceptance criteria |
| [UX specification](UX-SPEC.md) | Pages, interaction states, mobile and accessibility requirements |
| [Architecture](ARCHITECTURE.md) | Stack, module responsibilities and deployment boundaries |
| [Data model](DATA-MODEL.md) | Entities, invariants, statuses and migration strategy |
| [Route contracts](ROUTES.md) | HTTP behavior, permissions and error handling |
| [Integrations](INTEGRATIONS.md) | External services, setup inputs and verification |
| [Security](SECURITY.md) | Authorization, validation, secrets and privacy controls |
| [Test plan](TEST-PLAN.md) | Regression, integration, browser and release checks |
| [Implementation plan](IMPLEMENTATION-PLAN.md) | Phases, dependencies and completion evidence |
| [Operations](OPERATIONS.md) | Local commands, deployment, backups and recovery |
| [Decisions and inputs](DECISIONS.md) | Defaults, unresolved business inputs and decision history |
| [Progress](PROGRESS.md) | Actual completion status and verification gaps |
| [Developer handoff](HANDOFF.md) | Continuation context, safeguards and session handover template |
| [Hands-on checklist](TASK-CHECKLIST.md) | Trackable implementation tasks and phase exit evidence |
| [Milestones](MILESTONES.md) | Deliverables, verification gates and local commits |
| [Claude animation handoff](CLAUDE-HANDOFF.md) | Optional visual-work boundaries and integration contract |

## How to maintain this set

Requirements describe intended behavior, not existing functionality. PROGRESS records implementation evidence. Update both when scope changes. Keep secrets and customer information out of documents and test artifacts.

Use requirement IDs in implementation tasks and tests. Review conflicts against the user's latest instructions; document the resolution in DECISIONS. Preserve the existing source, migrations, uploaded files and database during the rebuild. No deployment or provider account activation is part of this documentation task.
