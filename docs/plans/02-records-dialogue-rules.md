# Plan 2: Structured check-ins, dialogue state, and deterministic rules

## Execution contract

This is a complete implementation prompt structured using the Opus prompt skill. Read the linked product requirements, user flows, source-review assumptions, [technical requirements](../TRD.md), root README, and relevant local skills before editing. Inspect the current implementation first. Earlier plans describe required outcomes; reuse their working code and adjust suggested paths to the actual repository.

Continue through all steps that do not need user input. Stop only for an indispensable unresolved product decision, missing access that blocks live verification, destructive operations, or a change outside this repository. Missing provider access does not block independent demo work. Never contact a real person without explicit authorization for that recipient. Do not merge or promote branches without authorization.

Keep this plan's checklist and status in [the tracker](../tracker.md), including completed items, evidence, blockers, and the next concrete action. Preserve other plans' state. Update the root [changelog](../../CHANGELOG.md) under `Development` for every meaningful change, and keep the TRD aligned with implemented decisions. After context compaction, resume from that file and the current diff. Do not revisit settled product choices unless new evidence contradicts them.

Use the smallest sufficient implementation. Reuse current dependencies and the Python standard library where appropriate. For UI, use the selected design libraries and accessible primitives when they improve the experience. Add no speculative service layers or plugin framework. Pin real dependency versions after checking official documentation and runtime compatibility; do not treat identifiers in old source prompts as verified. Keep secrets out of source, browser bundles, logs, and evidence.

Choose a small issue from [the backlog](../issues.md) for this plan, confirm its dependencies, and keep the implementation PR focused on that topic. Follow [AGENTS.md](../../AGENTS.md) for issue, branch, commit, push, PR, and release operations. Work on a fresh task branch from the latest `origin/development`. Review and commit intended files, push the task branch, and open a PR into `development` when the user has authorized that delivery. Follow the root README's branch conventions. Finish with `Blocked on me`, `Changed`, and `Found`, listing checks actually run and marking unverified behavior. Do not report a feature complete because code exists.

### Required skill workflow

- Always load [Ponytail](../../.agents/skills/ponytail/SKILL.md) at the start of this plan and keep it active throughout. Keep implementation simple while delivering the full requested product and visual quality.
- Whenever designing, implementing, or reviewing UI, load both [Impeccable](../../.agents/skills/impeccable/SKILL.md) and [UI/UX Pro Max](../../.agents/skills/ui-ux-pro-max/SKILL.md). Use their local references/search tools and preserve accepted design decisions across plans. Backend-only work does not need a design run.
- Put yourself in the user's place before arranging a screen. Sunita needs to find whom to visit and why; Dr. Sharma needs to identify and acknowledge an unresolved red incident; Rakesh needs an honest, concise update; a judge needs an obvious way to run and understand a scenario. Kamla uses the spoken call, so no dashboard decision may add reading or typing to her flow. Write down each screen's primary task, information priority, and shortest clear path to action before implementing it.
- Use [GrillMe](../../.agents/skills/grill-me/SKILL.md) when stuck on ambiguity that requires a user decision. First inspect code, docs, and available facts yourself. Present the blocking decision with a recommendation and focused options; wait for that answer before dependent work and continue independent tasks. Resolve routine technical choices autonomously.
- Use modern design libraries when they help deliver a polished interface: cohesive component primitives, a consistent SVG icon set, accessible data views, and purposeful motion. Choose a compatible set during implementation, verify current official documentation, and pin installed versions. Prefer the selected library over rebuilding its controls; add each dependency for a visible user benefit. Respect reduced-motion, keyboard operation, readable Hindi, bundle/runtime performance, and no-key Docker startup.

## Whole task and outcome

Implement the shared backend behavior behind both synthetic scenarios and later live calls. Turn explicit patient responses into durable check-ins, confirmed readings, dose outcomes, follow-up tasks, and red incidents. Medical severity comes from deterministic prototype rules, never the conversation model.

**Prerequisites:** Plan 1's API, local database, configuration, and key-free startup work. Read [P2-P4 and P6](../product.md#key-features), [routing](../product.md#routing-contract-for-synthetic-tests), [UF2](../Userflow.md#uf2-patient-check-in), [UF3](../Userflow.md#uf3-confirmation-and-unclear-answers), [UF5](../Userflow.md#uf5-red-flag-interruption-and-handoff), and [UF6](../Userflow.md#uf6-scheduling-retries-and-opt-out).

## Scope and suggested files

Use cohesive Python modules for records/storage, dialogue transitions, rules, and pending work. Put spoken Hindi lines in `scripts/hi.json`, separate from transition code. Extend the current SQLite schema with versioned migrations or an equally small repeatable schema-upgrade mechanism. Add focused tests for safety and persistence behavior. Do not add external AI calls in this plan.

## Record and API contract

Define validated request/response models and persist at least:

- Patient and named recipient relationships with consent state, script version, timezone, and routine times.
- Prescribed medicine descriptions and due dose opportunities. Count due opportunities, not all prescription rows.
- Check-in local date, mode, lifecycle, attempts, timestamps, and partial/completed outcome.
- Append-only events with stable source/event IDs, speaker, ordering, and correction references.
- Dose taken/missed/unclear status and missed reason; reading candidate, confirmed/unmeasured/unclear state, unit, components, and provenance.
- Reported symptoms, mood, derived severity and rule reasons.
- ASHA follow-up tasks, doctor incident and acknowledgement/resolution events, recipient actions with delivery status, persisted due work and deduplication keys.

Keep unknown values explicit and exclude unconfirmed numeric readings from threshold evaluation. Preserve the original observation when a correction supersedes it. A reported red symptom is actionable without a reading. Avoid storing raw audio by default.

Support create/start check-in, append validated event, read a check-in with ordered events/actions, acknowledge an incident, and complete an ASHA task. Require a stable idempotency key for creation and event submission; scope keys to the correct entity. Return a clear conflict for incompatible reuse instead of overwriting records. Use parameterized SQL and transactions for result/action creation.

## Implementation sequence

1. Implement persistent consent and identity guards before dose collection. Refusal or withdrawal cancels future unsent work and stores no fabricated answers.
2. Implement the seven-step dialogue with red-flag interruption callable from every step. Treat first-call consent as conditional; subsequent calls do not repeat the whole consent dialogue.
3. Define candidate reading, read-back, correction, and confirmation transitions. Support known Hindi/mixed-language fixture numbers without building a general language parser. Unknown phrasing requests clarification.
4. Implement the three-attempt clarification path. Keep recognition confidence optional; every numeric reading still needs explicit confirmation.
5. Implement the exact red/warning policy in product.md as a pure function returning severity and reasons. Red precedence must preserve any existing incident. Label these rules as synthetic prototype policy.
6. Save immediate red actions during the event transaction. Final structured-output reconciliation must not delete or downgrade them. Store partial records for interrupted calls.
7. Create family-summary data from confirmed values and actual due-dose states. Unknown values must appear as unknown, and incomplete check-ins must not look normal.
8. Implement durable due jobs for 09:00 Asia/Kolkata calls, bounded retries, and acknowledgement deadlines. A single periodic backend worker can claim due jobs transactionally; keep the worker count one rather than adding a queue service.
9. Use one scheduled check-in per patient/local date, one active attempt at a time, and one recipient action per incident/check-in/action purpose. A new synthetic run gets its own explicit run ID so scenarios can be replayed without breaking daily scheduling uniqueness.
10. Persist retry counts across restarts. Initial attempt plus two callbacks is the whole budget. Cancel retries after completion or opt-out. Merge coincident next-day reminder and daily jobs.
11. At red-incident creation set a 15-minute deadline or a visibly marked 60-second demo deadline. At expiry, notify Sunita then Rakesh if still unacknowledged. Handle acknowledgement and expiry in a transaction so races do not create duplicate actions.

## Required verification

Use an injected clock and temporary SQLite database for a small behavioral suite. Exercise boundary and state combinations that could silently create incorrect records or alerts.

| Case | Expected result |
| --- | --- |
| BP 179/119, 180/80, 120/120, 190/110 | Warning, red, red, red respectively |
| BP 159/99, 160/80, 120/100 | No BP rule, warning, warning |
| Glucose 69, 70, 249, 250, 400, 401 | Red, no glucose rule, no glucose rule, warning, warning, red |
| Unconfirmed 401 | Clarification/uncertainty handling; no confirmed-reading red rule |
| Chest pain during greeting or dose step | One immediate red incident before call completion |
| `BP 14`, then corrected reading | No guessed expansion; final value requires confirmation |
| Morning call with future dinner dose | Future dose excluded from missed counts |
| Two consecutive local dates without a confirmed reading | Warning after second date, not after two attempts in one day |
| Duplicate creation/event/acknowledgement | Same record/action, no duplicate side effect |
| Timeout racing acknowledgement | Consistent incident state; no unsent escalation after acknowledgement wins |
| Restart after second failed attempt | Only the remaining retry is available |
| Wrong person/refusal/withdrawal/disconnect | Correct outcome, no disclosure, no reassuring normal result |

Verify pending jobs and incident deadlines survive process restart using the same database. Test opt-out while a retry is pending and duplicate final events after an immediate red event.

## Finish line

Done means fixture events exercise the real dialogue, the API persists confirmed/unclear/partial outcomes, deterministic rules pass the boundary suite, and acknowledgement/retry work survives restart without duplicate actions. Save test commands and results in docs/tracker.md. Real speech, real messages, and provider availability remain outside this plan.
