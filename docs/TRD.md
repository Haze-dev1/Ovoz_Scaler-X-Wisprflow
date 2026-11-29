---
project: Ovoz
doc: technical-requirements
status: draft
updated: 2026-11-28
---
# Technical requirements

## Eigi migration — 2026-11-29

Eigi replaces the direct Plivo/Pipecat speech chain as the selected live provider. The [Eigi integration contract](eigi-integration.md) supersedes legacy provider-specific sections below; shared data, dialogue and routing requirements still apply. Live calls are prompt-only: Eigi runs the fixed Hindi script with no in-call tools, and on reconcile Ovoz replays Eigi's structured post-call analysis through the shared dialogue transaction (unanswered or unconfirmed values stay unclear). The authenticated HTTP/MCP observation route remains but is not assigned to the agent. Private operator reservation/dispatch claims are durable before network I/O; ambiguous dispatch stays held. Reconciliation fetches exact Eigi conversation evidence; a number counts as confirmed only when the analysis records the caller's explicit agreement to its read-back. The public ingress exposes only provider tool routes. The operator view is `/live`; its token stays in memory and the backend rechecks authorization. Application credentials remain server-side. Live scheduling/retries, deadline escalation, guarded transfer intents and explicit voice-alert receipts are implemented behind disabled live gates. The frontend starts with a synthetic demo; no browser control dispatches a phone call. The optional operator CLI handles authorized role-play dispatch. Supabase is explicitly selectable through the shared transaction contract; see the integration guide for hosted evidence and RLS. Actual calls, native transfer bridging and recipient delivery remain unverified.

## Status and authority

The [submission checklist](submission-checklist.md) records clean-checkout evidence for the exact integrated no-key runtime. It does not establish live-provider readiness.

The key-free foundation serves the entry screen and readiness paths. The backend includes persistent check-ins, synthetic Hindi dialogue and reading confirmation, deterministic synthetic follow-up, and one durable demo worker. Plan 3 connects the care-team dashboard and key-free replay on those shared services; live integration is separate. See [the tracker](tracker.md) for verification evidence.

[Product](product.md) defines intended behavior and scope. [User flows](Userflow.md) define interaction paths. This TRD defines technical contracts, while [plans](plans/README.md) define build order and [the tracker](tracker.md) records observed progress. Historical source conflicts and prototype-policy assumptions remain in [the source review](references/README.md).

## Architecture and responsibilities

| Component | Responsibility | Constraints |
| --- | --- | --- |
| Next.js / TypeScript frontend | Care-team dashboard, scenarios, transcript, tasks, incident actions | Expose port 3000; browser uses same-origin API; no provider secrets |
| FastAPI / Python backend | Validated API, dialogue state, records, rules, scheduler, provider callbacks | One backend worker for the prototype; authoritative state lives here |
| SQLite | Default local persistence | Named Docker volume; repeatable schema initialization and upgrades |
| Synthetic scenario runner | Feed fixture responses through shared dialogue/event handling | Cannot set final severity or bypass normal rules |
| Durable job loop | Claim due calls, retries, recipient actions, and acknowledgement deadlines | Persist work and claims; no process-memory-only deadlines |
| Optional Pipecat pipeline | Live audio, turn-taking, speech recognition/output, candidate extraction | Lazy live initialization; reuse the same dialogue and rules |
| Optional Supabase | Hosted persistence and possibly realtime | Explicit configuration; one authoritative store per run; not needed for demo |
| Optional Plivo/Sarvam/dialogue model/Twilio | Telephony, speech, conversation and messaging | Verify account capabilities; absent keys do not block startup |

The browser calls a same-origin Next.js API proxy, which forwards validated requests to the backend over Docker's internal network. The backend stores accepted events, advances dialogue, evaluates deterministic rules, and creates follow-up work. The UI refreshes from saved backend state, initially using simple polling. Add streaming only if measured demo behavior requires it.

The foundation uses Next.js 16.4.6, React 19.3.1, and TypeScript 5.9.3 on Node.js 22, and FastAPI 0.165.0 with Uvicorn 0.55.0 on Python 3.13. `frontend/package-lock.json` and `backend/requirements.txt` lock transitive dependencies. The frontend image runs Next.js standalone output; the backend runs one Uvicorn worker. Both containers run as non-root.

Immediate red processing occurs in the event ingestion path. Final-call extraction is reconciliation and cannot be the only alert path. Avoid a message broker, Redis, microservices, or a generic provider framework for the hackathon.

## Proposed repository layout

```text
.agents/skills/            Four project skills
AGENTS.md                 Workflow and four skills
CHANGELOG.md              Curated changes and PR links
README.md                 Setup, branch workflow, maintenance
backend/                  FastAPI, storage, rules, dialogue, jobs, providers
frontend/                 Next.js dashboard and same-origin API proxy
scripts/hi.json           Spoken Hindi assets and version
docker-compose.yml        Root startup contract
.env.example              Optional settings with placeholders
docs/                     Product, Userflow, TRD, plans, tracker, references
```

Place tests with the backend/frontend tooling that actually exists. Add modules only when implementation needs them; these are suggested locations, not a demand for empty files.

## UI design and library requirements

Use Ponytail throughout implementation and both [Impeccable](../.agents/skills/impeccable/SKILL.md) and [UI/UX Pro Max](../.agents/skills/ui-ux-pro-max/SKILL.md) for UI work. Use [GrillMe](../.agents/skills/grill-me/SKILL.md) when a blocking ambiguity requires a user decision. The [foundation entry screen](plans/01-entry-screen.md) establishes readiness and recovery; the [care-team design specification](plans/03-dashboard-design.md) defines user tasks, responsive layout, state vocabulary, accessible tokens, and the library decisions for Plan 3.

The Plan 3 shell extends the foundation root screen with native controls and CSS for layout, focus and reduced motion. The frontend lockfile pins `lucide-react@1.83.0` and `@fontsource/noto-sans-devanagari@5.3.0`; the production build verifies them on the integrated Next.js/React versions. The root layout serves a local Devanagari subset, with no hosted font, chart, motion, or extra component runtime. After readiness, the check-in panel reads the latest 25 synthetic records for the selected patient using `GET /api/check-ins` and loads the selected detail. Explicit history selections survive reload via `?check-in=<id>`. Display saved lifecycle, outcome, and nullable severity separately; only confirmed current readings expose numeric values in the structured panel. Transcript renders saved utterance events in acceptance order as text. Doctor and ASHA panels read saved collections and default to the selected record, with an explicit full-queue toggle; Family renders saved action payloads for the selected record. The dashboard refreshes detail and follow-up reads every 1.5 seconds and after actions. It keeps transfer, delivery, acknowledgement, resolution, and call outcome separate. Synthetic replay uses only the existing creation and dialogue APIs. No browser control dispatches calls; the guide describes the private operator CLI.

Organize each screen around its user's immediate decision. ASHA work prioritizes whom to visit and why; the doctor view prioritizes unresolved red incidents and acknowledgement; family summaries distinguish known from missing information. Keep advanced settings secondary to the current task. The initial dashboard must make scenario selection and its resulting record easy for judges to follow, while Kamla's experience stays entirely voice-based.

Use responsive layouts, clear hierarchy, readable Hindi/Latin typography, accessible contrast, persistent focus feedback, explicit loading/error states, and reduced-motion support. Motion explains state changes without delaying urgent actions or hiding content. Review realistic tasks on desktop and a narrow viewport, then record observed issues and fixes in the tracker. Follow Impeccable's bounded visual-review passes.

## Runtime and configuration

- `docker compose up --build` starts the app from a clean checkout with no `.env` file and no secret keys. The frontend is published only on loopback, port 3000 by default.
- Frontend and backend bind their container interfaces. Only the frontend needs a published port for judging. SQLite belongs on a named backend volume outside the image.
- Default configuration is demo mode, SQLite storage, simulated recipients, and live scheduling disabled. A demo schedule must never activate a real provider.
- Compose does not require `env_file: .env` or mandatory secret interpolation. `.env.example` documents optional settings without working credentials.
- Backend liveness is independent of external services. Demo readiness requires initialized local storage and usable API routes; missing live credentials are capability status, not global unhealthiness.
- Dependency locks and compatible runtime image versions are required before runtime acceptance. Live speech-model downloads must not occur on the key-free startup path.

The Compose project sets server-only `BACKEND_URL=http://backend:8000`; it publishes no backend port. `DATABASE_PATH` defaults to `/data/ovoz.sqlite3` in the image and `.data/ovoz.sqlite3` on a host. `OVOZ_PORT` overrides the frontend port. `OVOZ_DEMO_ACK_ACCELERATED=1` selects a labelled 60-second acknowledgement window for new demo incidents (default: 15 minutes); it never changes saved deadlines. No provider variables or SDKs are used.

Proposed settings include `OVOZ_MODE`, `DATABASE_PATH`, `STORAGE_BACKEND`, `LIVE_SCHEDULER_ENABLED`, `PUBLIC_BASE_URL`, an explicit test-recipient allowlist, and optional provider credential/model settings. Final names must match code, Compose, and `.env.example`. Use `demo` as the safe default, validate settings server-side, and expose only readiness booleans/reasons to the browser.

## Data contracts

Use application-generated stable identifiers, UTC timestamps, and explicit patient-local dates computed in Asia/Kolkata. Validate enum values, lengths, numeric shape, and entity relationships at the API boundary. Null means missing data rather than zero or no.

| Record | Minimum fields and invariants |
| --- | --- |
| Patient | ID, synthetic/live marker, timezone, routine time, consent state/version/time, named recipient relationships |
| Prescription / dose opportunity | Medicine description, prescribed schedule, patient ID, due timestamp; future dinner doses excluded from morning counts |
| Check-in | ID, patient, local date, scheduled/manual/scenario origin, scenario run ID if applicable, mode, lifecycle, derived severity, timestamps |
| Call attempt | Check-in ID, stable attempt ID, attempt number, due time, provider call ID if any, actual outcome |
| Event | Stable source/event ID, check-in/attempt ID, type, ordered sequence, speaker, validated payload, timestamp, correction reference if any |
| Dose response | Due opportunity ID, taken/missed/unclear, reason enum, source event |
| Reading | Type, candidate value or BP components, unit, candidate/confirmed/unmeasured/unclear state, source and confirmation events |
| Symptom / mood | Explicit self-report, source event; no inferred diagnosis |
| ASHA task | Patient/check-in, reason, priority, state, timestamps, completion actor/note |
| Incident | Check-in, rule reasons, creation time, handoff state, acknowledgement deadline, acknowledgement and resolution records |
| Recipient action | Stable action key, recipient role, purpose, mode, status, provider ID, failure reason, timestamps |
| Due job | Stable job key, related entity, due timestamp, claim state, attempts, outcome |

Consent state is unknown, granted, refused, or withdrawn. Dose reasons include forgot, ran_out, side_effect, cost, felt_not_needed, and unknown. Call outcomes distinguish completed, busy, no_answer, wrong_person, refused, disconnected, and failed. An incomplete call can still have red severity; completion and severity are separate fields.

Reading confirmation preserves the candidate and correction history. Only an explicit confirmation event makes a numeric reading eligible for threshold evaluation. A confirmed reading corrected later requires a new explicit confirmation, while any incident already raised remains auditable.

## Persistence and concurrency

Use parameterized queries, foreign keys, short transactions, and schema versioning. Seed initialization is idempotent. Demo history survives process and container restart; named-volume deletion is an explicit reset action, not normal shutdown.

Schema version 1 upgrades the foundation's unversioned `demo_patients` table in place, preserving its existing profile fields. A fresh file follows the same migration. Schema, synthetic recipients and prescriptions, and `PRAGMA user_version` commit together; subsequent startups do not reseed. Reads open SQLite read-only; write connections enable foreign keys and use `BEGIN IMMEDIATE` so key lookups, sequence allocation, event insertion and projection changes serialize. A detail read uses one snapshot.

Schema version 2 adds JSON preview payloads to recipient actions, a unique ASHA task per check-in, and an incident evidence join with same-check-in foreign keys. Upgrade runs in place in the same write transaction; it does not reseed version 1 data or retroactively generate incidents from historical events.

Creation commits a pending check-in, initial attempt and immutable due-opportunity snapshot. Daily work uses the 09:00 patient-local cutoff; distinct-time reminders use their configured routine cutoff. Manual calls use creation time. Scenario creation uses a server-chosen 09:00 Asia/Kolkata cutoff on the requested local date through `scheduled_for`; this gives three due morning opportunities without importing wall-clock dinner doses or changing manual behavior. Each opportunity is a schedule occurrence, not a prescription row. No dose response means unanswered, distinct from explicit unclear, taken or missed.

Typed event payloads retain observations and provenance; dose and reading tables point to the current event. A replacement references the current source event and never rewrites the original. Patient confirmation applies only to the current complete candidate. A correction clears current confirmation; partial BP cannot be confirmed. Rules read the confirmed projection, not candidate numbers. Symptom and mood reports have explicit uncertainty; no raw audio or caller-supplied severity is accepted.

The schema separates nullable check-in severity and lifecycle, ASHA follow-up and completion audit, doctor incidents and acknowledgement/resolution receipts, ordered recipient actions, and leased due jobs. Only synthetic patients and demo check-ins are exposed.

Enforce uniqueness for scheduled patient/local-date check-ins, provider/source events, dose responses per opportunity/check-in, incident per check-in, and recipient action purpose per incident/check-in and recipient. Scenario runs have independent run IDs so repeated fixtures do not collide with daily scheduling. Prevent concurrent active call attempts for a patient.

Event acceptance, derived record updates, and creation of immediate incidents/actions commit atomically. Persist external-send intent before dispatch. Record provider IDs and reconcile ambiguous external outcomes before retrying, since database deduplication alone cannot guarantee exactly-once calls or messages at a provider.

The job loop claims work transactionally. Claims need bounded leases or equivalent recovery so a crash does not strand work. Restart restores pending deadlines and retry counts. Keep one backend worker rather than promising multi-node scheduling support.

## HTTP API contract

The following `/api` routes are the proposed browser-facing contract. Next.js forwards application requests to matching internal backend routes. Freeze exact schemas in generated FastAPI OpenAPI during plan 2 and keep the frontend types aligned.

| Method and route | Result / invariant |
| --- | --- |
| `GET /api/health` | Local liveness/readiness without exposing configuration values |
| `GET /api/capabilities` | Demo/live readiness with `key not set` for unavailable capabilities |
| `GET /api/patients/{id}` | Synthetic profile and due-dose context, or authorized live fields |
| `POST /api/check-ins` | Start a manual, scheduled, or scenario check-in using a stable idempotency key |
| `GET /api/check-ins` | Bounded history; patient/mode filter and pagination |
| `GET /api/check-ins/{id}` | Saved state, ordered events, structured data, related actions |
| `POST /api/check-ins/{id}/events` | Accept one validated event; require source/event ID; red rules run before response |
| `POST /api/check-ins/{id}/dialogue` | Start or advance one synthetic dialogue attempt with a typed observation and a stable turn key |
| `GET /api/tasks` | ASHA follow-up list with priority and state |
| `POST /api/tasks/{id}/complete` | Audited task completion, safe to repeat |
| `GET /api/incidents` | Unresolved and historical doctor incidents |
| `POST /api/incidents/{id}/acknowledge` | Record explicit actor/method/time; cancel unsent fallback actions |
| `POST /api/incidents/{id}/resolve` | Separate audited human resolution action |
| `POST /api/providers/{provider}/callbacks` | Provider-authenticated, validated, deduplicated events; exact route may vary by verified SDK |

Implemented routes and exact models are available from backend `GET /openapi.json`. The Next.js proxy allowlists the foundation and check-in paths, `GET /api/tasks`, `GET /api/incidents`, and only `complete`, `acknowledge`, and `resolve` on their matching task/incident IDs. It preserves expected application statuses, forwards query parameters and the creation idempotency header, and returns generic 503 on transport failure or a three-second timeout.

- `POST /api/check-ins` requires `Idempotency-Key` scoped to a patient. The body specifies `patient_id`, `local_date` (`YYYY-MM-DD`), `origin`, optional `mode` (default `demo`), and `scenario_run_id` exactly when origin is `scenario`. A reused scheduled date or scenario run with a different creation key returns 409. An intentional new synthetic run uses a new run ID and key.
- `POST /api/check-ins/{id}/events` uses `(check-in ID, source, source_event_id)` as its required event key. Supply a timezone-aware `occurred_at`, `speaker`, discriminated `payload`, and any `attempt_id` or `corrects_event_id`. The server assigns a separate stable event ID and sequence. It normalizes timestamps to UTC; acceptance order, not the caller's timestamps, defines sequence. Both POSTs return 201 with the same immutable result on a matching replay, even after later changes or restart.
- `GET /api/check-ins` uses `patient_id` and `mode` filters, `limit` (1–100, default 25) and `offset` (default 0). It returns newest first, with ID as the tiebreaker. Detail returns attempts by number, events by sequence, dose opportunities by due time, readings by kind, and actions by persisted sequence.
- `POST /api/check-ins/{id}/dialogue` takes `attempt_id`, a stable `key`, and an `observation` tagged by `kind`. Start with `{"kind":"start"}` and no `after_turn_id`; send each later turn with the latest returned `turn_id` as `after_turn_id`. The 201 result contains `turn_id`, `step`, and ordered Hindi `prompts`. Matching retries replay this result after restart. Changed input under the same key, a stale prompt, or a finished attempt is 409; an observation that does not answer the current prompt is 422. Direct record appends and dialogue turns cannot be mixed on the same check-in via public routes.
- `GET /api/tasks` returns `id`, `check_in_id`, `patient_id`, `reason`, `priority`, `state`, timestamps, and nullable completion audit fields. `GET /api/incidents` returns `id`, `check_in_id`, `source_event_id`, `rule_reasons`, `created_at`, `handoff_state`, `acknowledgement_due_at`, `accelerated_demo`, `evidence[]` (`event_id`, `reason`), and nullable acknowledgement and resolution receipts (`id`, `kind`, `actor`, `method`, `occurred_at`, `note`).
- `POST /api/incidents/{id}/acknowledge` returns the incident. Send JSON `{}` through the same-origin proxy. The synthetic endpoint records fixed `demo-doctor`/`dashboard` identity once and does not accept an actor from the client. Acknowledgement is independent of handoff and resolution.
- `POST /api/tasks/{id}/complete` requires `{ "note": "…" }` (trimmed, 1–500 characters), records fixed `demo-asha` and time, and returns the saved task. Repeating the same note returns the original completion; replacing a completed note returns 409. `POST /api/incidents/{id}/resolve` requires `{}` and prior acknowledgement (409 otherwise). It appends a separate idempotent `demo-doctor`/`dashboard` receipt without rewriting acknowledgement or delivery state. These mutations only target synthetic demo records.
- The browser retains a pending replay key and local date in session storage. Pending clicks do not submit again; explicit retry reuses the same creation key and stable per-turn keys using the previous returned checkpoint. An intentional new run allocates a fresh ID and keys. No fixture can set final severity or create recipient work directly.
- Check-in detail action `payload` is typed in OpenAPI as `ActionPayload`. `family_summary` (completed) and `partial_summary` (incomplete warning) contain `due`, `doses` (`taken`, `missed`, `unclear`, `unanswered`), `missed[]` (medicine, routine, reason), `readings`, `symptoms`, `outcome`, and `reasons`. Numeric fields are present only for confirmed readings. Symptom states are `reported`, `denied`, `unclear`, and `not_asked`; absent evidence is not a denial. `asha_follow_up` contains `reasons`; `contact_unsuccessful` contains `attempts` and `outcome`. A `created` action has not been simulated or sent.

Repeated matching idempotency keys return the original result. Reusing a key with incompatible payload returns 409. Missing records return 404; invalid payloads return 422 or the framework's documented validation response. Authentication and authorization failures use 401/403 as appropriate. Provider failures return a safe error code/message and request ID, with no stack trace or credential value. A failed provider action remains persisted for inspection.

[Plan 4](plans/04-live-voice-integrations.md#plivo-contract) selects bidirectional Plivo WSS, 8 kHz G.711 μ-law, and V3 HTTP/upgrade verification. The optional backend HTTP boundary reserves and reconciles transport attempts. The offline media adapter validates the upgrade signature and the first frame against the answered attempt before claiming one stream. No WebSocket route, outbound dispatcher or live speech pipeline is registered. Server-side scheduled events use the same validated application handlers without making artificial HTTP calls to themselves.

## Dialogue and rule execution

Follow [UF2](Userflow.md#uf2-patient-check-in) and [UF3](Userflow.md#uf3-confirmation-and-unclear-answers). Verify identity before health questions, persist first-call consent, and honour withdrawal. Spoken text stays in versioned Hindi assets. Recognition failures use shorter repeats, then explicit unclear data after three failures. Confidence is optional and never replaces number read-back.

The [Hindi script](../scripts/hi.json) has seven steps and is copied into the backend image with no provider initialization. The server stores its version on an explicit consent receipt. Wrong-person and refusal paths close neutrally; refusal or withdrawal blocks future calls and cancels existing unsent synthetic work. Unclear identity or consent is not agreement. The [synthetic acceptance fixtures](../backend/tests/fixtures/hi-dialogue.json) describe dialogue turns and saved outcomes.

Speech adapters submit normalized observations, not arbitrary state changes. No general Hindi parser or live transport is enabled here. The dialogue handler stores assistant prompts as utterances and each turn checkpoint in the existing ordered event log; it stores no raw pre-identity or pre-consent replies. Numeric read-back precedes an explicit affirmation tied to that current prompt. A correction creates a new candidate and needs fresh agreement. Partial BP cannot be confirmed; a refusal to provide a measured value or exhausted clarification stores `unclear`, not `unmeasured`. A medical question writes a `follow_up` event without dosing advice.

**Unresolved live boundary:** Before identity verification or before consent is established, an unsolicited red symptom may be from the wrong person or from someone who did not authorize sharing. Do not enable live routing for these turns or attach the report to the intended patient's record or notify their recipients. The approved response wording, handling of the report, and any authorized recipient route need an explicit decision before enabling this branch. Test live red interruption only with an identified, consenting participant.

An explicit red symptom interrupts synthetic dialogue even before identity or consent, using a neutral prompt in those steps. It opens an incident in the turn transaction. A confirmed red reading replaces the next routine prompt with the same interruption. In `red`, an identified participant with granted consent may volunteer a full `bp` pair; `red_bp_confirm` reads it back. A distinct `yes` to that prompt confirms it, adding evidence to the same incident; no or unclear leaves the candidate unconfirmed. Either path returns to `red` and never resumes routine questions. Disconnect closes the attempt without losing the incident; a red check-in does not schedule routine callbacks.

**Routing seam (#9):** The application calls `dialogue.handle_turn(db, check_in_id, turn, now, on_events=...)` inside `records.connection(..., write=True)`. On a new accepted turn the optional synchronous callback receives `(db, check_in_id, tuple[SavedEvent, ...])` once after domain events and their projections, in saved sequence order, before assistant prompts and checkpoint are saved. The tuple may be empty for a prompt-only turn. Return `True` to replace the next routine prompt with red interruption (e.g. on confirmed numeric red). Matching replay and rejected turns do not call it; an exception rolls back the turn, projections, and any callback writes. It must not commit, open another transaction, or dispatch. #9 wires it at composition and owns evaluation plus action writes; #10 owns job processing.

Use a pure deterministic evaluator implementing [the product routing contract](product.md#routing-contract-for-synthetic-tests). Return severity plus all triggering reasons. Red outranks warning; confirmed numbers and explicit reported symptoms remain distinct inputs. Threshold values are synthetic prototype policy pending clinical review, not medical guidance. Unit and boundary tests must cover the [routing boundary matrix](plans/02c-routing-jobs.md).

`jobs.on_events` composes the pure evaluator with `follow_up` and the call/job lifecycle. The same hook runs only on fresh direct records events or once per fresh dialogue turn; it writes reasons, incident provenance, recipient action intent and due jobs in the caller transaction, with no dispatch inside it. Red evidence accumulates on one incident even after corrections or disconnect. Warning work uses due opportunities and confirmed facts; the missing-reading rule compares distinct consecutive local dates for non-scenario work. Synthetic scenario reruns do not become a patient's longitudinal history. See the [integration acceptance matrix](plans/02c-routing-jobs.md#integration-acceptance-cases).

## Scheduling and acknowledgement

- One daily check-in is due at 09:00 Asia/Kolkata for an eligible consenting patient.
- Initial call plus at most two callbacks, 30 minutes apart, is the whole retry budget. Restart and midnight do not reset it. Completion/withdrawal cancels unsent retries.
- Failed contact after the third attempt creates family and ASHA operational follow-up, not a clinical red flag.
- A forgotten-dose reminder joins the next day's routine call when due times coincide. Never recommend a catch-up dose.
- A red incident immediately attempts doctor handoff. Store its acknowledgement deadline at creation: 15 minutes normally, 60 seconds only in labelled accelerated demo mode.
- At deadline, create Sunita then Rakesh actions if still unacknowledged. This same-deadline ordering follows the recorded prototype assumption. No additional timeout is implied.
- Acknowledgement and timeout handling must serialize on the incident. Cancel only unsent work; retain attempted/delivered/failed actions. Acknowledgement does not resolve the incident automatically.

Use an injectable clock for verification so 30-minute retries and 15-minute deadlines can be tested without waiting. Actual scheduling uses persisted timezone-aware timestamps.

The Uvicorn lifespan runs one synthetic worker. It creates eligible daily work at or after 09:00 local on the current date and claims persisted call, deadline, and action jobs in a write transaction. A 30-second lease and claim generation fence stale workers after restart. The simulation transaction rechecks cancellation, consent, active-call status, and lease ownership before applying an outcome; no provider is called. Autonomous calls simulate `no_answer` rather than inventing patient replies. Attempt numbering and retry times survive midnight and restarts. Active attempts, patient opt-outs, and duplicate creation/event keys cannot start a second call.

Timeout and acknowledgement are serialized with `BEGIN IMMEDIATE`. Timeout queues ASHA then family in saved sequence. Acknowledgement stops a pending or claimed deadline and cancels only unsent fallback actions, including leased actions; already simulated or attempted outcomes stay in the audit. Simulated handoff changes handoff state only; it is never acknowledgement. Refusal or withdrawal also cancels a patient's unsent calls, recipient actions, and deadlines without erasing historical records. The demo worker never claims live work. The offline adapter writes `live` action intents and the normal incident deadline but does not enqueue live action, deadline or retry jobs. A provider hangup changes transport phase only; explicit media disconnect records a partial clinical attempt when applicable.

## Security and provider boundaries

The no-key public demo contains synthetic records only. Its mutations must be confined to synthetic data and simulated actions. It cannot access live records or activate real calls/messages. Reject live operations server-side when live mode is disabled.

Enabling live data requires an authenticated operator boundary and authorization on each patient/task/incident operation. Derive the actor from the trusted session or service identity, never a caller-supplied role string. Use framework-supported sessions/authentication when that scope is implemented. Cookie-based mutations require CSRF protection. A private test setup must still authenticate control endpoints and restrict outbound recipients; public live deployment is outside this hackathon scope.

Validate destinations against an explicit authorized allowlist. Authenticate callbacks using verified provider signatures and expected URL/body semantics; validate size and shape before applying state. Replay suppression complements signature verification. Limit live call-creation requests and use timeouts. Keep media transport controls separate from public demo routes.

Opt-in private startup adds `plivo_intents`, `plivo_nonces` and `plivo_streams` in shared SQLite. Reservations reuse the shared records, and signed callbacks bind provider IDs without redialing or changing clinical state. Stream authorization is one-shot and durable; an inconclusive claim stays held. Default demo APIs, including dialogue, still read/write only synthetic records. See [the reconciliation acceptance matrix](plans/04-live-voice-integrations.md#crash-held-attempt-reconciliation-acceptance-matrix) for pending operator and provider evidence.

The private Plivo preflight is an operator command run from the backend checkout. It uses the configured Auth ID and token only to read the Plivo account and configured caller record over HTTPS. It reports status labels, and its result never enables dispatch. Account readability and an inbound-voice flag leave outbound routing, KYC, callback ingress and actual handset caller ID unverified. The default Docker image and dashboard do not run or expose the preflight. See [Plan 4](plans/04-live-voice-integrations.md#private-plivo-readiness-check).

Secrets stay server-side. Render transcript/notes as inert text; keep same-origin browser requests and avoid wildcard credentialed CORS. Redact logs and errors; store no raw recordings by default. Do not put real health records, contacts, or credentials in Git, screenshots, or tracker evidence. Real-data retention/deletion policy is unresolved and must be settled before enrolling patients.

### Live follow-up and optional capabilities

- **Transfer:** An accepted Plivo redirect is not a bridge. Bind the persisted handoff to its original leg and authenticated Dial outcome; treat answer, bridge, failed transfer, doctor alert, explicit incident acknowledgement and resolution as separate facts. Capture the authorized actor, incident, method, time and outcome for acknowledgement. The original incident deadline is independent of transfer callbacks.
- **Supabase (implemented, optional):** Reuse the integrated #6 record contract. Wait for verified live authorization under #13 and an established hosting need. Select one authoritative store explicitly. Add migrations, least-privilege grants and operation-specific RLS together; recipient authorization evidence must use scoped identities, not a service role that bypasses RLS. No dual writes or implicit migration. SQLite remains the default; absent hosted credentials affect only hosted readiness.
- **Telegram (prototype option, #17, PR #32):** The user selected a Telegram bot instead of WhatsApp on 2026-11-30. Reuse the saved family summary and allow only the user-authorized private chat. Keep sending off by default and secrets server-side. Persist the action/claim before `sendMessage`; save its chat/message IDs and explicit failures. API success means sent, not read or doctor acknowledgement. Hold ambiguous submissions without blind resend. No webhook/tunnel is needed for this outbound-only scope. The authenticated `POST /api/live/eigi/attempts/{attempt_id}/telegram` accepts only an empty object, verifies the owned live attempt and call-recipient allowlist, requires consent and a finished/reconciled call, and sends only to the configured private Telegram chat. `recipient_actions` stores a distinct `telegram_summary` payload/claim; API-confirmed success keeps status `attempted` plus a token-free provider ID, never `delivered`. Replays return sent/failed/ambiguous without resending. Eigi workers exclude this purpose. No schema migration or dependency is added. One fictional summary was API-confirmed and the user confirmed receipt on 2026-11-30; see [Plan 04b](plans/04b-live-follow-up.md#17--optional-telegram-prototype-summary). WhatsApp is out of the current prototype scope.

[Plan 04b](plans/04b-live-follow-up.md) records official provider semantics, fixture acceptance and separate real-evidence gates. Implementation and live evidence for the follow-up adapter, hosted schema and message dispatch remain pending.

## Verification and acceptance mapping

| Requirement | Required evidence | Plan |
| --- | --- | --- |
| P1, UF1 | Fresh checkout, no `.env` or keys, Compose build, actual main screen on 3000 | [1](plans/01-key-free-foundation.md), [5](plans/05-submission-verification.md) |
| P2/P3, UF2/UF3 | Confirmation, corrections, uncertainty, consent, due-dose counting, partial outcomes | [records](plans/02-records-dialogue-rules.md), [dialogue](plans/02b-dialogue.md) |
| P4, UF4/UF5 | Immediate incident, correct task/recipient, deduplication, timeout/acknowledgement race | [routing and jobs](plans/02c-routing-jobs.md), [3](plans/03-dashboard-scenarios.md) |
| P5, UF1/UF4 | Three browser scenarios, saved records, visible status and initial actions within one minute | [3](plans/03-dashboard-scenarios.md) |
| P6, UF6 | Local-date uniqueness, bounded retries, opt-out cancellation, restart recovery | [routing and jobs](plans/02c-routing-jobs.md) |
| P7, UF7 | Authorized handset call and separate evidence for audio, handoff, acknowledgement, storage, messaging | [4](plans/04-live-voice-integrations.md) |
| Submission | Public repo/default main, exact candidate SHA, original-code evidence, checks and limitations | [5](plans/05-submission-verification.md) |

No benchmark result is claimed yet. Target synthetic event-to-visible-action latency under one minute and a live call under three minutes while respecting pauses. Browser observation, API/database assertions, and restart tests prove different requirements; no one check substitutes for the others.

## Open implementation decisions

Account/model access, handset caller ID/KYC, authenticated public ingress, live emergency wording, per-operator audit identity and real-data retention remain unverified or pending. [Plan 4](plans/04-live-voice-integrations.md) records public contracts and offline package checks; Pipecat core reuses Ovoz's shared dialogue instead of Pipecat Flows. Track evidence and blockers in [the tracker](tracker.md). Missing provider access may block live-call verification but must not block the key-free build.

## Maintenance

Update this TRD when implemented architecture, API schemas, durable states, configuration, or constraints change. Update related product/user-flow decisions explicitly. Record actual progress and checks in [docs/tracker.md](tracker.md) and meaningful changes in [CHANGELOG.md](../CHANGELOG.md). Preserve historical source documents unchanged.

## Hackathon frontend experience

The shared navigation exposes `/` (product overview), `/care-team` (three synthetic scenarios), and `/instructions` (sample-first recording guide and optional Hindi live role-play). `/live` remains private operator review, linked from the guide/footer. The warm off-white, deep green and lime visual direction follows the user’s Potpie reference; Manrope is self-hosted under SIL OFL alongside the existing Hindi font. No runtime font network or dependency is added.

Scenario controls describe expected inputs and outcomes before replay. The outcome strip derives its state from the selected saved detail; it does not infer completion from a click. Existing replay idempotency/recovery, saved history, human actions and API authentication remain unchanged. The guide distinguishes three due morning doses from the current four-dose live script, explicit Telegram sending from receipt, and immediate synthetic red interruption from delayed live reconciliation. No patient screen or typing requirement is introduced. See [research and verification](plans/06-demo-experience.md).

### Telegram sample presentation (#35)

The care-team workspace offers explicit `Send sample to Telegram` for a finished synthetic scenario. This requires both `OVOZ_TELEGRAM_ENABLED=1` and `OVOZ_TELEGRAM_DEMO_ENABLED=1`, a valid server-only bot token and the authorized private chat. It needs no live operator token or attempt ID and cannot access a live/manual/in-progress record. `GET /api/capabilities` reports non-secret `telegram_demo` readiness; `POST /api/demo/telegram/{check_in_id}` accepts only `{}`. The same-origin proxy validates the external Host/protocol (including Docker port mapping), and only this POST path is added to its allowlist.

The sender reuses saved family-summary construction and the existing Telegram transport. A distinct `telegram_demo_summary` claim is committed before network I/O. Replays return the persisted sent/failed/ambiguous outcome; unknown outcomes never retry automatically. The shared write transaction enforces 10 new claims per UTC day and 15 seconds between new claims. Claims count even on failure or uncertainty. Demo jobs are removed for this explicit action so no simulated/automatic dispatcher handles it. Public saved receipts omit the private chat ID; no schema migration is required. Live-call sends retain their existing authorization and separate purpose.

The guide embeds the user-provided original fictional receipt, labelled as historical evidence and unrelated to a new replay. Replays themselves send nothing. When configuration is absent, sample sends are disabled and the receipt remains visible. The selected sample must finish before the send button enables. The browser stores neither bot credentials nor a recipient selector. The operator chooses the send and can show the actual Telegram chat as receipt evidence.

The homepage’s product positioning uses the documented phone-only patient flow, familiar pill/routine descriptions, missed reasons, reading confirmation and recipient-specific jobs. Team names/roles are user-supplied. The prominent real-call action navigates to the existing operator guide and does not dispatch a call. Removing the long guide explanation block changes presentation only; live state/authentication and sender behavior are unchanged.

The user-selected family hero and current [frontend design](DESIGN.md) use a continuous ruled frame and static SVG perspective background. The homepage sample window shows three explicit fictional stages, rather than a live session. The care-team utility toolbar holds the real-call guide and Telegram anchor; Telegram is beside the selected record, so saved facts/follow-up remain higher on the page. No API, storage, authentication or provider behavior changes in this layout refinement.

Homepage language previews are client-only text selection (`hi`, `te`, `kn`). They issue no provider/API request and do not change runtime language configuration. Telugu and Kannada use self-hosted Noto font files with their OFL licenses; the typefaces are scoped to the homepage preview component. The Hindi call/scenario contracts remain unchanged.
