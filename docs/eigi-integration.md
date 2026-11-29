# Eigi integration

Eigi is the selected live voice provider. The shared SQLite/Supabase records, Hindi dialogue, deterministic rules, synthetic worker and key-free dashboard remain the application core. Legacy Plivo/Pipecat modules are offline historical checkpoints and are not selected by the current Compose configuration.

## Current evidence

- Created `Ovoz Hindi Check-in`, agent ID `6b0c3d023dc9ee273522b03f`, through Eigi MCP. The user subsequently assigned an existing Plivo caller; API readback and private local caller configuration were verified. No call placed.
- Verified the application API key can read this agent. Eigi account access does not establish calling-route readiness.
- Sent one fictional text probe: without the application tool, the agent returned the configured failure response instead of claiming to save a glucose value. This is not a speech or handset test.
- Private reservations, durable one-time dispatch claims, bounded provider API requests, authenticated HTTP/MCP observation tools and exact-conversation reconciliation are implemented. Fixture checks cover lost responses/restart, correction/confirmation, immediate red interruption, call termination, isolation and human acknowledgement.
- Local `/live` operator view uses in-memory bearer credentials. It shows application-owned dialogue and saved facts, rather than claiming a complete speech transcript. An authenticated operator can acknowledge and separately resolve an incident. The shared prototype operator token identifies the actor as `authorized-test-operator`, not an authenticated clinician.
- The public tunnel reaches only `eigi-ingress`, not the app or its private records. Unauthenticated MCP is denied. The ngrok URL is a development tunnel that requires this computer, Docker and the ngrok process to remain running; it is not a hosted production deployment.

## Model selection and prompt sources

Before creating the agent, checked Eigi `list-providers` and `list-voices`, then read:

- [Eigi prompting guide](https://docs.eigi.ai/essentials/prompting-guide): short speech, one question at a time, explicit waiting, branching and tool failure behavior.
- [Google function calling](https://ai.google.dev/gemini-api/docs/function-calling): compact tool schemas reduce input-token overhead and avoid excessive union branching. The MCP schema is compact; the backend still validates every discriminated observation strictly.
- [Google prompt design strategies](https://ai.google.dev/gemini-api/docs/prompting-strategies): explicit constraints, consistent structure, examples and iterative tests.
- [Gemini 2.5 Flash-Lite model](https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-lite) and [pricing](https://ai.google.dev/gemini-api/docs/pricing): small, low-cost model; published direct text rates were $0.10 input and $0.40 output per million tokens on review. Google restricts new direct access to older 2.5 models; the Eigi text probe succeeded, but deployment access must still be checked. Never silently upgrade to an expensive model.
- [Deepgram model/language reference](https://developers.deepgram.com/docs/models-languages-overview): Nova-2 Hindi, also present in Eigi's live catalog. STT has no dialogue system prompt; language and model are configured explicitly.
- [Sarvam TTS reference](https://docs.sarvam.ai/api-reference/text-to-speech/convert) and [pricing](https://docs.sarvam.ai/api/getting-started/pricing): Bulbul v3/Ritu, Hindi, speed 0.9. TTS receives speech text, not a reasoning prompt. Direct v3 pricing was ₹3/1,000 characters; v4 Flash was cheaper at ₹2, but Eigi's returned Hindi female v4 voice was a devotional persona, so the initial budget configuration uses Ritu for conversational fit. Voice quality is not yet audio-tested.

These are vendor reference prices, not an Eigi billing quote. Eigi platform, telephony and speech charges are additional and account-specific. The chosen LLM is `GOOGLE/gemini-2.5-flash-lite` at temperature 0.1, STT `DEEPGRAM/nova-2` in `hi`, TTS `SARVAM/bulbul:v3` in `hi` with `ritu`. See [agent configuration](../scripts/eigi-agent.json) and [versioned system prompt](../scripts/eigi-system-prompt.txt). No post-call model analysis is enabled.

## Prompt-only call design (current)

Three real test calls showed the in-call tool loop is too fragile on `gemini-2.5-flash-lite`: Eigi listed the tools and one `start` call succeeded, but the model paraphrased the returned prompt and never sent the identity answer, so the call went silent. The agent now runs without tools:

- The agent's first message is the exact identity greeting, and [the system prompt](../scripts/eigi-system-prompt.txt) carries the same Hindi lines as the synthetic script: identity, consent, four due doses (white pill also after dinner), missed reasons, sugar and BP with read-back, four symptoms, mood and close. On an urgent symptom it stops, asks for help-seeking (including 108) and ends.
- Post-call analysis `ovoz_checkin_analysis` ([prompt](../scripts/eigi-analysis-prompt.txt)) fills fixed fields: `identity`, `consent`, `withdraw`, `urgent_symptom`, `dose_<time>` and `dose_<time>_reason`, glucose/BP measured, values and `_confirmed`, the four symptoms and `mood`. Eigi returns it as a one-item list with numbers as digit strings.
- `reconcile` replays those answers through `dialogue.handle_turn` step by step, the same path as the dashboard scenarios. Dose answers are matched by the routine named in each prompt. Missing or ambiguous answers and numbers without an explicit read-back agreement are saved as unclear. If a completed call has no analysis yet, reconcile returns 409; retry a minute later.
- The Ovoz MCP server stays registered in Studio but switched off for the agent. Tool requests are logged by method, tool, argument names and token length only.

Verified: call 4 on 2026-11-29 (conversation `7a3c087c…`, 2m13s) reconciled to a completed warning check-in with three doses taken, after-dinner Metformin missed (ran out), glucose 120 and BP 130/80 confirmed, and ASHA plus family follow-up created. Red symptoms now reach Ovoz only after the call ends. Eigi kept call recordings even with agent recording off; resolve retention before any real participant. Dispatch still requires the tunnel URL and tool-ready flag although calls no longer use them.

## Local setup

1. Copy [`.env.example`](../.env.example) to `.env` only if `.env` does not exist. Set `EIGI_API_KEY`; preserve existing secrets. `EIGI_BASE_URL=https://api.eigi.ai` is Eigi's API origin, not Ovoz's callback URL.
2. Generate two different random secrets with `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` for `OVOZ_OPERATOR_TOKEN` and `OVOZ_EIGI_TOOL_TOKEN`. Keep `.env` private and uncommitted.
3. Set `OVOZ_EIGI_ENABLED=1`. Keep `OVOZ_EIGI_TOOL_READY=0` until actual discovery/assignment works. Keep all live automation and transfer flags off for the demo.
4. Run `docker compose --profile live up --build -d --wait`. Dashboard: port 3000, private backend: loopback 8000, restricted Eigi ingress: loopback 8001. Without the `live` profile or any environment file, the synthetic app still starts normally.
5. Run `ngrok http 8001 --log=stdout --inspect=false`. Put its HTTPS URL in `OVOZ_PUBLIC_BASE_URL` and recreate the services. Do not tunnel port 8000: it includes private application routes. The public ingress has no docs, demo reads, private operator controls or unsigned lifecycle webhook.
6. Run `python3 scripts/eigi-operator.py connection`. This writes a private `.data/eigi-mcp-connection.json` with the remote MCP URL and Authorization header. It is git-ignored. Do not include that file in tickets, screenshots or PRs.
7. In the signed-in Eigi Studio, add an HTTP MCP integration using that private connection file's URL/header; discover `ovoz_observe`, `ovoz_authorize_transfer` and `ovoz_alert_receipt`. Tool assignment is deliberately deferred for this demo; do not connect them until the user requests live wiring. Its schema is returned by `tools/list`. No public API for assigning server integrations was verified; do not confuse browser/device `client_tools` with a server tool for a telephone call.
8. Verify the assigned tool responds during a fictional test. Only then set `OVOZ_EIGI_TOOL_READY=1` and recreate services. `python3 scripts/eigi-operator.py readiness` checks agent access and reports the local setup flags; it does not prove remote tool assignment or a callable number.

## Authorized handset test

The scripted live profile is a **fictional Kamla role-play**. The shared dialogue currently contains Kamla, Rakesh, Sunita and Dr. Sharma names. Do not use it for arbitrary real patient enrollment.

- Obtain explicit authorization for the actual participant before adding their number to `OVOZ_LIVE_ALLOWLIST`. Do not put numbers in command arguments, commits, reports or screenshots. Assign an appropriate calling number to the agent in Eigi and verify its route/caller ID. Set `EIGI_FROM_NUMBER` only to a number assigned to this agent.
- `python3 scripts/eigi-operator.py roleplay tester` provisions a separate role-play profile from the synthetic prescription fixture. This is test data, not a clinical chart.
- `python3 scripts/eigi-operator.py reserve tester --key first-test` reserves one attempt; note its ID. Repeating the same key returns it. A second key cannot bypass an unresolved attempt.
- `python3 scripts/eigi-operator.py dispatch ATTEMPT_ID` requires an explicit interactive `CALL` confirmation and contacts only the server-side allowlisted participant. Eigi receives `is_test_call=true`, zero automatic retries, and opaque attempt/session metadata. Test status does not mean the call is free.
- During speech, Eigi calls `ovoz_observe`. It must submit `attempt_id`, per-call `session_token`, unique `key`, `after_turn_id`, and one schema-validated `observation`. The server returns the next Hindi prompts. Only the participant's later explicit agreement confirms a numeric reading. Model self-confidence does not replace confirmation.
- Review the saved attempt at `http://localhost:3000/live`, using the operator token in memory, or `python3 scripts/eigi-operator.py read ATTEMPT_ID`. Live facts never enter public demo reads.
- Find the exact conversation ID in Eigi, then `python3 scripts/eigi-operator.py reconcile ATTEMPT_ID --conversation CONVERSATION_ID`. The backend fetches provider evidence and requires matching agent, channel, direction and opaque attempt metadata. Do not infer identity from a matching phone number/time alone. An inconclusive result remains held and cannot redial. A terminal provider status is not clinical completion: unfinished dialogue is saved as disconnected.

## Remaining acceptance

Eigi Studio tool assignment and a real authorized speech/call have not been observed. Verify recording/retention settings in the Eigi account before using real participants; Ovoz does not download audio recordings. Caller ID, noise, long pauses, barge-in, transcription accuracy, tool latency and seven-step audio behavior need handset evidence. The tunnel URL alone proves none of those.

Live scheduling, bounded retries, acknowledgement deadlines, voice-alert outbox and guarded transfer intents are implemented and fixture-tested. External dispatch and Eigi tool assignment remain disabled by user choice. WhatsApp is excluded; #17 adds explicit Telegram summaries to the user’s authorized private chat in PR #32; see setup below. Supabase is provisioned and verified as described below. Existing synthetic scenarios and simulated recipient panels remain functional. The private live view records operator acknowledgement and resolution; it does not establish real doctor receipt or clinical validation. Production enrollment, individual clinician authentication and approved emergency wording remain outside this role-play prototype.

Eigi lifecycle webhooks are documented as post-call, multipart events and do not document a signing scheme on the reviewed page. This implementation therefore uses authenticated exact-conversation reconciliation instead of accepting unauthenticated clinical updates. Immediate red handling uses the in-call tool. See [Eigi webhooks](https://docs.eigi.ai/webhooks/introduction) and [tool integrations](https://docs.eigi.ai/features/tools-integrations).


## Demo configuration and future live wiring

At the user's request, the main dashboard has a disabled **Start phone check-in · Not connected** option. It has no request handler and cannot place calls. Regular check-ins, external voice alerts and doctor transfers remain off. No patient test call was placed. The updated prompt is published on the existing budget-model agent; the MCP integration form is prepared but unsaved.

The implemented worker persists daily jobs, one initial attempt plus two 30-minute retries, and doctor acknowledgement deadlines. External dispatch requires `OVOZ_LIVE_AUTOMATION_ENABLED=1`, an explicit timezone-aware `OVOZ_LIVE_AUTHORIZED_UNTIL` no more than seven days away, selected `OVOZ_LIVE_SCHEDULE_PATIENTS`, tool-ready flags and per-role destination allowlists. Never enable these as part of the judging demo. An ambiguous provider submission is held for exact-conversation reconciliation rather than redialled.

A red incident queues a doctor handoff and a durable acknowledgement deadline. Expiry records ASHA then family fallback. An acknowledgement cancels unsent timeout work; it does not resolve the incident. The voice-alert path requires explicit spoken receipt before recording delivery, and a separate doctor acknowledgement. Provider call completion alone proves neither. This remains fictional role-play, not clinician authentication.

The native Eigi transfer tool must eventually be configured with the same approved doctor number as the server allowlist. `ovoz_authorize_transfer` only records a request; it cannot prove a bridge. The private `POST /api/live/eigi/incidents/{id}/handoff-report` accepts an operator-reported `connected`, `failed` or `unanswered` outcome plus evidence, with an `Idempotency-Key`. Operator reports remain distinct from provider-confirmed transfer evidence and doctor acknowledgement. No doctor number is configured and the native transfer tool remains off.

## Supabase persistence

Project **ovoz** (`spkhuqrfxhzfecnludjr`) is active in **Mumbai / ap-south-1**, in the existing organization. The local app now uses it as the authoritative store. SQLite remains the default for clean, key-free startup; there is no dual write, automatic data migration or fallback on a hosted connection failure. Existing SQLite history remains in its volume, separate from hosted history.

The private `ovoz` schema contains 19 RLS-enabled tables. The server uses the scoped `ovoz_backend` login without superuser or RLS-bypass rights. Authenticated recipient reads require `recipient_access` membership tied to `auth.uid()`; browser clients cannot mutate records, and anonymous access is denied. No database credentials are sent to the frontend. See [schema](../supabase/schemas/ovoz.sql) and [recipient isolation assertions](../supabase/tests/recipient-isolation.sql).

To configure another environment: apply the schema through a trusted migration workflow, provision its backend login privately, set `OVOZ_STORAGE=supabase`, `OVOZ_WITH_POSTGRES=1` and `OVOZ_DATABASE_URL`, then rebuild. Download the database CA from the project's Database Settings page into `.data/certs/supabase-root.crt`; the ignored directory is mounted read-only. TLS uses `verify-full`. On IPv4-only Docker networks, use the **session pooler** connection string from the project's Connect panel and the scoped role with the project suffix; do not guess the pooler hostname or disable TLS verification. Keep all secrets in `.env`.

Verified hosted evidence: normal, ran-out and red synthetic dialogue scenarios committed through the shared code and survived reopening database connections; transactional recipient-isolation assertions passed; security and health advisors reported no findings. The production container connected through the dashboard-provided IPv4 session pooler with certificate validation, and `/api/health` reported ready with storage `supabase`. Reproduce the scenario check with `scripts/verify-hosted.py` after installing the optional locked requirements; this writes fictional test data to the configured project.

## Telegram prototype summary (#17 / PR #32)

The private `/live` workspace offers **Send summary to Telegram** after loading a finished/reconciled authorized role-play attempt. This is an explicit notification action; scenario replay and call reconciliation never send Telegram messages automatically. The CLI equivalent is `python3 scripts/eigi-operator.py telegram ATTEMPT_ID`. Use the same operator token and allowlisted live caller as the rest of the private workspace.

Set `OVOZ_TELEGRAM_ENABLED=1`, `TELEGRAM_BOT_TOKEN` (or the existing `TG_BOT_TOKEN` alias) and `OVOZ_TELEGRAM_CHAT_ID` in ignored `.env`, then recreate the backend. Only a positive numeric private-chat ID is accepted; clients cannot choose recipients. The user opens their bot and sends `/start` before setup. Leave sending off in clean/demo environments. `.env.example` has placeholders and Compose passes the server-only settings. No extra package, tunnel or webhook is needed.

The sender reuses the saved family payload, or the shared family-summary builder for interrupted red calls. It includes due-dose counts, reasons and uncertainty; only confirmed readings expose numbers. A distinct `telegram_summary` action commits an attempted claim before HTTP. The result is sent (Message response), failed (explicit rejection/rate limit), or ambiguous (timeout, crash or unverifiable response). The private provider ID stores the returned chat/message IDs; public demo reads cannot access it. API success is not a delivered/read receipt and never acknowledges an incident. Successful, failed and ambiguous actions do not automatically resend. Restart preserves this guard; review the chat manually when the outcome is uncertain.

On 2026-11-30 a token check and non-acknowledging update lookup identified the user-authorized private chat. The new sender sent one fictional check-in summary; Telegram returned a matching Message, and the user explicitly confirmed it appeared. No Eigi call, WhatsApp send or hosted database write was made for that check. This was a dedicated local fictional record, not a new handset call. Token and chat ID are kept out of this evidence.

Verification: `PYTHONPATH=.:backend python -m unittest -v test_telegram_summary test_records test_dialogue test_routing_jobs test_dashboard backend.tests.test_routing backend.tests.test_live_provider_readiness test_eigi_analysis test_eigi test_live_alerts test_live_jobs` passed 61 tests in an isolated Python 3.13 environment with locked runtime requirements and temporary `httpx2==2.16.2`. The five Telegram tests passed again after adding separate-process held-claim replay. No-key `docker compose --env-file /dev/null -p ovoz-telegram32 ... config --quiet` and `up --build -d --wait` passed with a temporary ports-only override (frontend 13040; no backend publication), including TypeScript. Chrome passed the three real synthetic scenarios. A separate mocked live-UI pass verified one keyboard-triggered Telegram request, disabled repeat after reload, and 1440/390px layout without page errors. No new CI checks are configured.

## Present Telegram without operator/attempt IDs

For a fictional sample, use `/care-team`: finish a scenario, then choose **Send sample to Telegram**. Enable `OVOZ_TELEGRAM_DEMO_ENABLED=1` in addition to the existing Telegram settings and recreate the backend. No Eigi setup or operator token is needed for this separate sample path. The destination stays server-configured; never paste bot credentials into the browser or recording. The sender allows one claim per sample, at most 10 per UTC day and 15 seconds between fresh claims; failed/uncertain sends also consume that budget and never retry automatically. Existing private call-review/CLI Telegram actions are unchanged.

The guide’s screenshot is the user-supplied receipt from an earlier fictional test. Show it as previous evidence, or demonstrate a fresh send and switch to Telegram to show the new message. The morning sample has three due doses; the screenshot contains a separate four-dose test.
