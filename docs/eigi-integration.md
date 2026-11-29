# Eigi integration

Eigi is the selected live voice provider. The existing SQLite records, Hindi dialogue, deterministic rules, synthetic worker and key-free dashboard remain the application core. Legacy Plivo/Pipecat modules are offline historical checkpoints and are not selected by the current Compose configuration.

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

## Local setup

1. Copy [`.env.example`](../.env.example) to `.env` only if `.env` does not exist. Set `EIGI_API_KEY`; preserve existing secrets. `EIGI_BASE_URL=https://api.eigi.ai` is Eigi's API origin, not Ovoz's callback URL.
2. Generate two different random secrets with `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` for `OVOZ_OPERATOR_TOKEN` and `OVOZ_EIGI_TOOL_TOKEN`. Keep `.env` private and uncommitted.
3. Set `OVOZ_EIGI_ENABLED=1`. Keep `OVOZ_EIGI_TOOL_READY=0` until actual discovery/assignment works. No scheduler or background dialer is enabled.
4. Run `docker compose --profile live up --build -d --wait`. Dashboard: port 3000, private backend: loopback 8000, restricted Eigi ingress: loopback 8001. Without the `live` profile or any environment file, the synthetic app still starts normally.
5. Run `ngrok http 8001 --log=stdout --inspect=false`. Put its HTTPS URL in `OVOZ_PUBLIC_BASE_URL` and recreate the services. Do not tunnel port 8000: it includes private application routes. The public ingress has no docs, demo reads, private operator controls or unsigned lifecycle webhook.
6. Run `python3 scripts/eigi-operator.py connection`. This writes a private `.data/eigi-mcp-connection.json` with the remote MCP URL and Authorization header. It is git-ignored. Do not include that file in tickets, screenshots or PRs.
7. In the signed-in Eigi Studio, add an HTTP MCP integration using that private connection file's URL/header; discover and assign only `ovoz_observe` to the Ovoz agent. Its schema is returned by `tools/list`. No public API for assigning server integrations was verified; do not confuse browser/device `client_tools` with a server tool for a telephone call.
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

Doctor transfer, live deadline dispatch, automated live retry/scheduling, WhatsApp and Supabase remain disabled/unverified. Saved recipient actions are `created`, never labelled delivered. Existing synthetic deadlines/retries and simulated recipient panels remain functional. The private live view records operator acknowledgement and resolution; it does not establish real doctor receipt or clinical validation. Production enrollment, individual clinician authentication and approved emergency wording remain outside this role-play prototype.

Eigi lifecycle webhooks are documented as post-call, multipart events and do not document a signing scheme on the reviewed page. This implementation therefore uses authenticated exact-conversation reconciliation instead of accepting unauthenticated clinical updates. Immediate red handling uses the in-call tool. See [Eigi webhooks](https://docs.eigi.ai/webhooks/introduction) and [tool integrations](https://docs.eigi.ai/features/tools-integrations).
