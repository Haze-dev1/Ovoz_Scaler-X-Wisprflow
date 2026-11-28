# Plan 3: Complete dashboard and repeatable judging scenarios

## Execution contract

This is a complete implementation prompt structured using the Opus prompt skill. Read the linked product requirements, user flows, source-review assumptions, [technical requirements](../TRD.md), root README, and relevant local skills before editing. Inspect the current implementation first. Earlier plans describe required outcomes; reuse their working code and adjust suggested paths to the actual repository.

Continue through all steps that do not need user input. Stop only for an indispensable unresolved product decision, missing access that blocks live verification, destructive operations, or a change outside this repository. Missing provider access does not block independent demo work. Never contact a real person without explicit authorization for that recipient. Do not merge or promote branches without authorization.

Keep this plan's checklist and status in [the tracker](../tracker.md), including completed items, evidence, blockers, and the next concrete action. Preserve other plans' state. Update the root [changelog](../../CHANGELOG.md) under `Development` for every meaningful change, and keep the TRD aligned with implemented decisions. After context compaction, resume from that file and the current diff. Do not revisit settled product choices unless new evidence contradicts them.

Use the smallest sufficient implementation. Prefer current dependencies, the Python standard library, and native browser controls. Add no speculative service layers or plugin framework. Pin real dependency versions after checking official documentation and runtime compatibility; do not treat identifiers in old source prompts as verified. Keep secrets out of source, browser bundles, logs, and evidence.

Work on a fresh task branch from the latest `origin/development`. Review and commit intended files, push the task branch, and open a PR into `development` when the user has authorized that delivery. Follow the root README's branch conventions. Finish with `Blocked on me`, `Changed`, and `Found`, listing checks actually run and marking unverified behavior. Do not report a feature complete because code exists.

## Whole task and outcome

Deliver the complete no-key product experience. A judge runs a synthetic Hindi check-in, watches the transcript and structured answers, and sees the correct Family, ASHA, and Doctor results from actual backend state. The dashboard must expose uncertainty, failure, acknowledgement, and persistence clearly.

**Prerequisites:** Plans 1 and 2 work. Read [P5](../product.md#key-features), [UF1](../Userflow.md#uf1-key-free-judge-entry), [UF4](../Userflow.md#uf4-results-and-follow-up), and [UF5](../Userflow.md#uf5-red-flag-interruption-and-handoff).

## Scope and suggested files

Extend the existing Next.js page and API client, adding components only where they make the screen easier to maintain. Put deterministic fixture responses in a small backend fixture module or JSON file. Add a single server event stream or simple polling mechanism; choose the smallest one that shows ordered updates. Do not require Supabase realtime for this path.

## Screen contract

- Ovoz heading, short purpose, synthetic patient and prescription context, call status, and clear Demo/Live distinction.
- Call now and three named scenarios, with pending/disabled behavior and server-backed idempotency.
- Ordered transcript with speaker labels, partial/completed state, read-back/correction visibility, and a current-step indicator.
- Structured due-dose outcomes, reasons, confirmed readings with units, unmeasured/unclear fields, and severity reasons.
- Family WhatsApp preview with simulated/attempted/delivered/failed status.
- ASHA task list with reason, age, priority, notes, and completion action.
- Doctor incident panel with immediate red event, transfer outcome, elapsed time, acknowledgement action, resolution state, and fallback history.
- Integration readiness and visible errors. `key not set` appears only on features requiring the missing provider.

Use plain readable type, strong contrast, semantic controls, keyboard focus, and text alongside severity colors. Honor the source's no-gradient/no-emoji direction. Avoid a generic marketing landing page: the first screen is the working care-team demo. Keep technical configuration out of the patient-facing spoken experience.

## Deterministic scenario fixtures

| Scenario | Conversation inputs | Expected result |
| --- | --- | --- |
| Normal | All three due morning doses taken; confirmed glucose 120 mg/dL and BP 130/80 mmHg; no reported symptoms | Complete record, factual family preview, no ASHA warning or doctor incident |
| Ran out | Two of three due doses taken; Glimepiride missed because ran_out; confirmed glucose 210; mild dizziness recorded | Warning with run-out reason, ASHA task, family summary; no doctor red incident from these fixture inputs |
| Chest pain + BP 190/110 | Reported chest pain interrupts collection; a separate confirmed BP event can reinforce the incident | Immediate doctor incident before normal close; transfer simulation; partial record; one incident even with both triggers |

Use distinct event IDs per run and deterministic order. Fixtures submit the same validated events to the same dialogue/rule handlers as live mode; never write final severity directly or maintain a separate mock rule evaluator. A red fixture must demonstrate interruption, not continue through a false normal closing sequence.

## Implementation sequence

1. Map backend types to UI states and implement loading, empty, pending, error, and success behavior. Render transcript and notes as plain text.
2. Wire scenario starts to real server requests. Generate one request key per user intent and reuse it on retry; let the server guard rapid duplicate clicks and active calls.
3. Replay fixture responses through the dialogue engine at a readable pace. Allow a quick mode for verification. Use the backend's event order when reconnecting.
4. Update records and recipient panels from persisted API state. A page reload resumes observation without restarting a scenario or resending actions.
5. Add ASHA completion and doctor acknowledgement controls with pending states and clear error recovery. Keep acknowledgement separate from incident resolution.
6. Add the accelerated deadline toggle. Mark the 60-second timer beside the incident and record its mode in the incident so a reload cannot change the effective deadline.
7. Add a small failure fixture or operator test path for no answer, refused consent, unclear reading, and failed simulated transfer. Keep incomplete outcomes visible.
8. Make scenario history selectable so the judge can compare outcomes without mixing records from different runs. If reset is implemented, restrict it to synthetic records, name the scope, and never delete live records.
9. Check a narrow viewport and keyboard-only operation. Ensure labels, units, reasons, and status never depend solely on color or icons.

## Verification and evidence

- Run all three fixtures from the main screen with no `.env`. Confirm the matching saved database/API records rather than trusting only visible badges.
- Confirm each produces its expected recipient action within one minute. Measure event-to-action times; an intentionally accelerated acknowledgement deadline is separate from initial alert latency.
- Reload during a scenario, after warning creation, and after doctor acknowledgement. State remains correct with no duplicate action.
- Let one red incident time out without acknowledgement and confirm Sunita then Rakesh actions. Acknowledge another before expiry and confirm unsent fallback actions are cancelled.
- Check double clicks, backend errors, reconnect, task completion, and transcript containing HTML-like text. User content must render inertly.
- Run production frontend build and one meaningful browser smoke test for each scenario and acknowledgement. Keep tests focused on visible outcomes rather than component internals.
- Record screenshots or observed browser results plus exact commands in docs/tracker.md. Mark browser verification pending if no browser is available.

## Finish line

Done means the three specified scenarios and their records/actions work through the real backend from the main screen, the timeout and acknowledgement branches are visible, reload preserves state, and production build plus scenario checks pass without keys. WhatsApp remains visibly simulated unless an actual authorized delivery is verified later.
