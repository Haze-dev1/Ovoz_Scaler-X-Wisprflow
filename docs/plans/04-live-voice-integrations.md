# Plan 4: In-house Hindi voice and optional hosted integrations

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

Connect the working dialogue engine to one real, authorized Hindi test call using in-house Pipecat, while preserving the full key-free Docker demo. Verify live behavior separately for telephony, speech, confirmed structured data, handoff, hosted storage, and messages. Do not mark a capability delivered merely because a provider SDK accepts a request.

**Prerequisites:** Plans 1-3 work. Explicit access and authorization are required for real recipients. Read [P7](../product.md#key-features), [UF2](../Userflow.md#uf2-patient-check-in), [UF5](../Userflow.md#uf5-red-flag-interruption-and-handoff), [UF7](../Userflow.md#uf7-optional-live-test), and the [source review](../references/README.md).

## Provider verification before implementation

Check current official documentation and the actual account's capabilities. Record links, selected versions, and unresolved limitations in the repo. The older prompts request Pipecat Flows, Plivo, Sarvam Saarika/Bulbul, a Hindi female voice at pace 0.9, Silero VAD, Smart Turn, RNNoise, and a Claude model. Treat every API name and exact model ID as unverified until checked.

Confirm supported transports, audio codecs/sample rates, bidirectional stream handling, outbound dialing, transfer/call-leg behavior, callback authentication, account allowlists/KYC, and the caller ID shown on the receiving handset. Check whether the old `claude-opus-5-5` identifier exists and is accessible; choose a verified configurable model or report the unresolved choice. Do not invent an API or silently switch to a managed agent platform.

## Scope and integration boundaries

Add the minimum provider-specific code required to place a call, accept its authenticated media/events, and translate recognized responses into the existing dialogue engine. Keep credentials server-only and instantiate live clients lazily. Missing credentials must never break demo import, startup, health checks, or scenarios.

Use `scripts/hi.json` for spoken lines and the same transition/rule handlers as fixtures. The conversation model can normalize language and produce schema-validated candidate fields; it cannot choose severity, grant consent from silence, invent confirmation, or remove an immediate incident.

Supabase and Twilio sandbox remain optional. Build the core live voice path first; do not delay a verified call to build hosted mirrors or message polish. If Supabase is implemented, use one authoritative configured persistence backend per run, not fragile dual writes. Keep the default SQLite path fully supported. A small polling/event-stream update path remains valid even if realtime is unavailable.

## Implementation sequence

1. Add explicit `demo` versus `live` settings, provider readiness diagnostics, a server-controlled test-recipient allowlist, and a default-off live scheduler. Show missing keys by capability without revealing values.
2. Configure a Pipecat pipeline with verified Sarvam speech services and dialogue model. Tune turn-taking for long pauses, noise, mixed Hindi/English health words, and barge-in. Load optional audio models only for live mode. Disable recording by default.
3. Implement Plivo call creation with stable internal attempt IDs, provider call IDs, bounded timeouts, validated destinations, and duplicate-submit protection. Never retry an uncertain create request blindly; reconcile provider state first.
4. Expose authenticated call callbacks and media endpoints. Verify the provider's signature with the documented URL/body semantics, enforce message/field limits, and deduplicate events. Do not expose an unauthenticated control endpoint that can dial arbitrary numbers.
5. Translate recognized utterances to candidate events. Require spoken read-back confirmation for numbers, preserve corrections, and implement three recognition failures without fabricating answers. Keep a conservative symptom-interruption path active at every step.
6. Persist live events incrementally and run deterministic rules immediately. Partial data and a red incident must survive a dropped stream or failed post-call extraction.
7. Implement verified transfer handling, explicit doctor acknowledgement on the correct incident, and durable timeout fallback. Provider status callbacks update delivery/transfer state without implying acknowledgement.
8. Reconcile final structured output with existing confirmed events. Reject malformed/unsupported fields, preserve source provenance, and never overwrite a confirmed value or incident silently.
9. If needed and credentials exist, add Supabase schema migrations with operation-specific RLS policies and server-only privileged access. Verify recipient-scoped data access; keep the public synthetic demo isolated from real records. Do not expose service credentials to the frontend.
10. If explicitly authorized, send a WhatsApp update through the verified Twilio sandbox flow to the approved recipient. Track request, provider ID, delivery, and failure distinctly. Otherwise preserve the dashboard preview with a simulated label.
11. Document live environment variables, callback requirements, allowed recipients, setup/KYC blockers, and the exact tested behavior. Do not put secrets or real patient information into the public repository.

## Verification and evidence

First use provider contract fixtures to test valid and invalid signatures, duplicate callbacks, out-of-order terminal events, malformed model output, unsupported numbers, and transfer failure. Verify no-key Docker startup and all three synthetic scenarios still work after live dependencies are added.

For an authorized teammate call, record a redacted result matrix:

| Capability | Required observed evidence |
| --- | --- |
| Outbound call | Actual handset rings; displayed caller ID noted |
| Seven-step Hindi dialogue | Identity/consent, due doses, missed reason branch, reading confirmation, symptoms/mood, close observed |
| Speech handling | Long pause, mixed-language number, correction from 120 to 210, and noise/unclear branch tested |
| Structured persistence | Saved fields match explicit spoken confirmation; partial calls remain incomplete |
| Red interruption | Doctor incident exists during the call; no wait for final webhook |
| Handoff | Actual authorized transfer outcome observed, or clearly marked unverified |
| Acknowledgement | Explicit correct-incident acknowledgement and timeout branch tested |
| WhatsApp | Actual delivery verified to an authorized recipient, or clearly marked simulated/unverified |

Use synthetic symptom role-play only with authorized participants, never create a real emergency call. Do not assume emergency-number wording or locality from old prompts; obtain approved wording before live use. Record call IDs redacted enough for debugging without exposing contact details.

## Finish line

The live-call goal is complete only when a real authorized call completes all seven steps and persists correct confirmed fields. Handoff, Supabase, and WhatsApp each require their own observed evidence. If credentials, KYC, or permissions prevent this, finish independent implementation/tests, keep demo acceptance passing, and list the exact live blockers. Never substitute a simulation for live-call evidence.
