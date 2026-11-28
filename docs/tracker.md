---
project: Ovoz
doc: tracker
updated: 2026-11-28
---
# Implementation tracker

Planning [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1) and key-free foundation [PR #20](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/20) are integrated into `development`. This tracker records verification, not GitHub issue state.

## Maintenance rules

Use `pending`, `in_progress`, `blocked`, and `completed`. A completed item needs observable evidence. Update the milestone table and checklists as work proceeds; append dated activity entries without rewriting earlier entries. Each entry records the task, actual change, checks, limitations, and next action. Do not copy secrets, real contact details, or health records into evidence.

Keep [the TRD](TRD.md) aligned with technical changes and add a concise entry under `Development` in [the changelog](../CHANGELOG.md). Refine existing changelog entries for the same work rather than duplicating them. There is no separate TASKS.md tracker.

## Milestone status

| ID | Scope | Status | Evidence / blocker | Next action |
| --- | --- | --- | --- | --- |
| D0 | Product, user flows, sources, five plans | completed | Files in PR #1; original docs passed 61-link validation and source-copy equality checks at `3cf2abe` | Keep aligned with accepted implementation decisions |
| D1 | Single agent folder, TRD, changelog, tracker | completed | `.agents` only; TRD and maintenance records added; documentation checks recorded below | Review PR #1 |
| D2 | Design skills and execution guidance | completed | Four skills installed; 139 local links/anchors and 135 copied files verified; UI/UX search smoke and launcher syntax passed | Review PR #1; apply design workflow during M1/M3 |
| D3 | Agent workflow and small GitHub issues | completed | Full AGENTS.md workflow; 17 live issues #2-#18 verified; backlog indexed; 184 local links/anchors passed | Review planning PR #1, then start a dependency-ready issue |
| M1 | [Key-free foundation](plans/01-key-free-foundation.md) | completed | [PR #20](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/20) merged at `7e7a07ee4ef5c5ec7374b3efe2fed59ae286628a`; independent coordinator verification recorded below | Foundation dependencies #2/#3 cleared |
| M2 | [Records, dialogue, rules](plans/02-records-dialogue-rules.md) | in_progress | #6 and #7/#8 integrated via PRs #25 and #22; [draft PR #21](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/21) passed 29 production-image tests, fresh-volume no-key startup, and same-origin restart replay | Coordinator reviews #9/#10 and the #7 already-queued cancellation evidence |
| M3 | [Dashboard scenarios](plans/03-dashboard-scenarios.md) | pending | No runnable dashboard or scenarios | Start design #4 after planning integration |
| M4 | [Live voice](plans/04-live-voice-integrations.md) | in_progress | [Draft PR #23](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/23): offline V3, runtime HTTP boundary and μ-law fixtures passed; no account access, public ingress, dispatch or handset evidence | #6 is integrated. Wait for #8/#9 for #14; wait for #11 plus an authorized handset record for dashboard evidence |
| M5 | [Submission verification](plans/05-submission-verification.md) | pending | Runtime and original-code acceptance not yet met | Verify exact candidate after M1-M3; record M4 limits separately |

## GitHub work items

Use [the issue backlog](issues.md) for small topic tickets and dependency order. GitHub owns each issue's discussion and open/closed state; this file owns milestone progress and verification evidence. All implementation milestones remain pending when their issues are created.

## Completion checklists

### M1: Key-free foundation

- [x] Locked frontend/backend dependencies and production Docker images.
- [x] Root Compose exposes the actual Ovoz main screen on port 3000.
- [x] No `.env`, credentials, hosted database, or live-model download required.
- [x] Browser reaches backend; synthetic state survives container restart.
- [x] `.env.example` and README reflect verified setup.

### M2: Records, dialogue, rules

- [x] Validated records and API, consent/identity guards, confirmation and corrections.
- [x] Versioned Hindi script and shared synthetic transitions for #7/#8; PR #21 verifies that refusal and withdrawal cancel already-pending or leased synthetic work.
- [x] Standalone synthetic evaluator: confirmed BP/glucose boundary matrix, explicit red symptoms, all matching reasons, and no normal result for a reason-free partial check-in ([draft PR #21](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/21)).
- [x] Immediate interruption and candidate exclusion via the merged dialogue/event path; late confirmed BP augments the same incident without resuming routine questions.
- [x] Atomic event, incident and action writes with rollback/replay; factual family previews separate due, missed, unclear and unanswered data.
- [x] Persistent retries, both acknowledgement/timeout orderings, unsent-only cancellation, expired claims, and restart recovery verified using injected clocks.

- [x] #6: Versioned storage, fresh/foundation upgrade, validated writes, ordered reads, durable replay/conflicts and correction provenance verified in PR #25.

### M3: Dashboard scenarios

- [ ] Both design skills used; user tasks, layout hierarchy, design decisions, and library choices recorded.

- [ ] Normal, Ran out, and Chest pain + BP 190/110 use the shared backend flow.
- [ ] Transcript, structured records, and all recipient panels use saved state.
- [ ] ASHA completion, doctor acknowledgement/resolution, and timeout paths work.
- [ ] Reload, duplicate clicks, errors, keyboard access, and narrow layout verified.
- [ ] Initial scenario actions visible within one minute, with observed evidence.

### M4: Live handset demo and optional integrations

- [x] Public provider contracts, package/model candidates, offline SDK/media fixtures, and KYC/caller-ID requirements documented.
- [ ] Provider account/model access, actual public callbacks/media and handset caller ID verified.
- [x] Authenticated private reservations and signed HTTP call callbacks verified using synthetic fixtures.
- [ ] Signed media upgrade observed and actual test participants explicitly authorized.
- [ ] One actual seven-step Hindi call with confirmed fields persisted.
- [ ] Handoff, acknowledgement, messaging, and hosted storage each verified or explicitly pending.
- [ ] Key-free startup and synthetic scenarios still pass.

### M5: Submission verification

- [ ] Fresh-checkout Compose startup and main screen observed with no keys.
- [ ] Scenario, boundary, retry, persistence, and deduplication checks pass.
- [ ] Original application code and hackathon authorship evidence reviewed.
- [ ] README/submission evidence match exact candidate SHA and limitations.
- [ ] PR checks recorded; integration/release merges occur only when authorized.

## Current limitations

The synthetic backend provides routed check-ins and simulated follow-up; dashboard scenario replay, live calls, clinical validation, provider availability, and external delivery remain unverified. Pre-identity and pre-consent live red routing remains disabled pending policy.
