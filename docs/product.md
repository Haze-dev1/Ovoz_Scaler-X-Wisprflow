---
project: Ovoz
doc: product
status: draft
updated: 2026-11-28
---
# Ovoz product

## One-liner

Ovoz phones older Indians in Hindi, records their self-reported medicine doses and home readings, and makes the right human aware of missed doses, unclear answers, or reported warning signs.

## Problem

An older person managing diabetes and high blood pressure may struggle to read tablet strips, remember doses, or report symptoms between appointments. Family members living elsewhere hear occasional reassurance rather than a daily record. ASHA workers and doctors have limited time and need a clear reason to follow up.

Kamla Devi is the synthetic prototype patient: 67, in Sitapur, Uttar Pradesh, with a keypad phone, weak eyesight, and slow Awadhi-accented Hindi. Her son Rakesh lives in Bengaluru. Sunita is her ASHA worker and Dr. Sharma is the doctor. These are fictional demo identities, not enrolled patients.

## Solution

A short proactive phone call asks about prescribed doses using familiar descriptions and routines. It confirms spoken numbers, records uncertainty, and asks about symptoms and mood. A normal result produces a family summary; a warning creates an ASHA task; a red flag interrupts the call and starts doctor handoff plus tracked acknowledgement.

The patient needs no app, data plan, reading, or typing. The browser dashboard serves the care team and judges. In no-key mode, judges replay synthetic Hindi conversations and see exactly what records and follow-up actions they produce. This replay is clearly labelled simulation.

## Goals

1. Deliver a complete, key-free judging experience through one Docker Compose command.
2. Make each confirmed answer traceable to a call, with explicit unknown and unmeasured states.
3. Route warnings and red flags through deterministic rules, including immediate during-call alerts.
4. Demonstrate the three specified scenarios and failure paths without contacting anyone.
5. Complete one real seven-step Hindi call with an explicitly authorized test contact if providers and credentials are available. Track this separately from demo readiness.

## Non-goals

No diagnosis, medication recommendation, dose change, advice to stop or catch up a dose, or autonomous medical decision. No patient app, DTMF fallback, multilingual launch, ASHA audio briefing, family voice-note playback, lab booking, billing, broad enrollment system, or production deployment. No claim of clinical validation, legal compliance, measured health impact, or guaranteed emergency response.

## Users and jobs

| User | Main job | Result they need |
| --- | --- | --- |
| Kamla | Answer a familiar short call | Be heard without reading or learning an app |
| Rakesh | Know what changed today | A concise, factual update with missing data visible |
| Sunita | Decide whom to visit | Prioritized tasks with reason, age, and completion status |
| Dr. Sharma | Respond to reported danger signs | Immediate incident with evidence and explicit acknowledgement |
| Judge/operator | Understand and test Ovoz | Main screen, repeatable scenarios, visible records and routing |

## Key features

Plan 1 implements the P1 foundation; see [the tracker](tracker.md) for verification. P2–P7 are planned.

| ID | Feature | Required behavior | User flow |
| --- | --- | --- | --- |
| P1 | Key-free startup | Docker Compose exposes Ovoz on 3000 with no `.env`, keys, or hosted database | [UF1](Userflow.md#uf1-key-free-judge-entry) |
| P2 | Daily Hindi check-in | Greeting, identity, consent, doses, reasons, readings, symptoms/mood, close | [UF2](Userflow.md#uf2-patient-check-in) |
| P3 | Structured record | Store dose opportunities, confirmed readings with units, symptoms, uncertainties, call outcome, provenance | [UF3](Userflow.md#uf3-confirmation-and-unclear-answers) |
| P4 | Follow-up routing | Family summary, ASHA warning, immediate doctor incident, acknowledgement and timeout | [UF4](Userflow.md#uf4-results-and-follow-up), [UF5](Userflow.md#uf5-red-flag-interruption-and-handoff) |
| P5 | Care-team dashboard | Patient context, Call now, scenarios, transcript, structured result and three recipient panels | [UF1](Userflow.md#uf1-key-free-judge-entry), [UF4](Userflow.md#uf4-results-and-follow-up) |
| P6 | Retries and scheduling | 09:00 Asia/Kolkata, at most two 30-minute retries, no duplicate daily check-in | [UF6](Userflow.md#uf6-scheduling-retries-and-opt-out) |
| P7 | Optional live voice | In-house Pipecat and provider integrations behind explicit live configuration | [UF7](Userflow.md#uf7-optional-live-test) |

## Call and data requirements

Target a call under three minutes while allowing long pauses and interruptions. Identify Ovoz as AI and verify identity before health questions. First-call consent covers daily check-ins and the named recipients; refusal ends the call and prevents future scheduling. Honour later withdrawal too.

Use the prescribed schedule as entered by the care team. The synthetic seed uses Metformin 500 mg, `safed lambi goli`, after breakfast and dinner; Amlodipine 5 mg, `choti gulabi goli`, after tea; Glimepiride 1 mg, `peeli goli`, before breakfast. These fixtures are not prescribing advice. Ask only about due dose opportunities. A morning call must not count the future dinner dose as missed.

Each dose is taken, missed, or unclear. Missed reasons include forgot, ran_out, side_effect, cost, felt_not_needed, and unknown. A reading stores type, value or BP components, unit, confirmation state, timestamp, and source event. Save mood as self-report, never a diagnosis. A dropped call preserves partial data and remains incomplete.

## Routing contract for synthetic tests

Use [the source review's assumptions](references/README.md#resolved-differences-and-implementation-assumptions). These thresholds define prototype behavior only and need clinical review before real deployment.

| Priority | Trigger | Required action |
| --- | --- | --- |
| Red | Reported chest pain, breathlessness, fainting, or stroke signs; confirmed BP systolic >=180 OR diastolic >=120; confirmed glucose <70 or >400 mg/dL | Open one incident immediately, attempt doctor handoff, track acknowledgement |
| Warning | Any missed dose, side effect, unclear required answer, two consecutive local dates with no confirmed reading; confirmed BP systolic 160-179 OR diastolic 100-119; glucose 250-400 mg/dL, when no red rule matches | Create or update ASHA follow-up task and include accurate family summary |
| Normal | Complete check-in with no matching red/warning rule | Family summary; no ASHA warning or doctor incident |
| Incomplete | Wrong person, unanswered, busy, refused, disconnected, or unfinished | Preserve actual outcome; retries or opt-out follow UF6. Keep any existing red incident in UF5 instead of scheduling routine callbacks; never label an incomplete check-in reassuringly normal |

Red outranks warning. Red detection runs during the call; post-call extraction cannot delay it. An unconfirmed number stays unconfirmed and prompts clarification. A report of a red-flag symptom still interrupts immediately even if readings are unavailable. The language model does not select severity or invent missing fields.

Use durable event IDs and unique actions so retries, repeated clicks, or duplicate provider events cannot duplicate a check-in, incident, or recipient action. Distinguish created, simulated, attempted, delivered, failed, acknowledged, and resolved outcomes where relevant. Sending an alert is not acknowledgement.

## Delivery and technical direction

Use Next.js for the dashboard and FastAPI/Python for records, deterministic dialogue state, rules, and scheduling. Local SQLite uses a named Docker volume. Eigi is the selected managed voice provider; the backend owns validated observations, reading confirmation and routing. The old direct Plivo/Pipecat adapter remains a historical offline checkpoint. See [Eigi integration](eigi-integration.md) for configuration, prompt research, verification and remaining live acceptance. Supabase remains optional. For prototype notifications the user selected a Telegram bot in #17; WhatsApp is deferred.

Default to synthetic contacts and simulated messages. Missing live credentials show `key not set` without blocking startup. Secrets remain server-side. Live calls and Telegram messages require explicit authorization for the actual recipients. Live webhooks need provider authentication, event deduplication, and validated payloads. Store no raw recordings by default, and avoid real health data in the public demo.

## Hackathon acceptance

- Public GitHub repository with `main` as default and work integrated through `development` PRs.
- Root `docker-compose.yml` supports `docker compose up --build`; published port 3000 shows the real main screen.
- Clean checkout starts without `.env` or keys. `.env.example` documents optional values with placeholders.
- Normal, Ran out, and Chest pain + BP 190/110 simulations produce saved records and appropriate recipient panels within one minute.
- Normal scenario has no warning; Ran out produces `ran_out` and an ASHA task; Chest pain interrupts and opens the doctor incident before call completion.
- Identity mismatch, refusal, unclear numbers, provider failure, retry exhaustion, restart, and acknowledgement timeout have observable outcomes.
- Roughly 300 or more lines of original hackathon application code, excluding copied templates, vendor code, docs, skills, and generated files. Avoid padding.
- Live-call success has separate evidence. A simulated transfer or WhatsApp preview never appears delivered to a real person.

## Success metrics

For the build, measure clean startup, scenario correctness, time from event to visible action, duplicate suppression, and data survival after restart. Record commands and observed results.

The source proposes a later six-month, 300-patient pilot with adherence, reach, BP-control, and response-time targets. Those are hypotheses. No pilot has run. Self-report can be wrong, and useful alerts require available humans who act on them. Field metrics, deployment approval, clinical thresholds, and response ownership require separate work.

## Telegram presentation option

A presenter can explicitly send the selected finished fictional scenario summary to the server-configured authorized private Telegram chat. This sample action requires no live operator/attempt details and is disabled by default. Scenario replay never sends automatically. The guide also displays the user-provided receipt from a previous fictional test; it is evidence of that previous receipt, not of a fresh message. Real-call review stays private.

## Homepage language illustrations

The homepage uses local-language positioning and offers Hindi, Telugu and Kannada conversation previews. These are illustrative text examples. The implemented dialogue fixtures and live-call prototype remain Hindi; multilingual STT, TTS, provider prompts and backend dialogue are not introduced by this presentation change. The primary action names the Hindi prototype explicitly.
