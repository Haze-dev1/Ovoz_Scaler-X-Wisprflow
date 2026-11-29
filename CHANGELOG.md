# Changelog

Record meaningful repository and product changes under `Development` until a release is promoted. Entries describe actual changes; implementation plans do not count as shipped features.

## Development

### Added

- Added Eigi configuration, researched budget Hindi agent/prompt, authenticated in-call HTTP/MCP observations, durable dispatch claims, exact-conversation reconciliation, restricted ingress, private operator review, bounded live jobs, deadline escalation, voice-alert receipts and guarded transfer intents. Added explicit Supabase persistence with scoped access and RLS, and a disconnected frontend phone-check-in option. Existing synthetic scenarios remain key-free. Live tool assignment, regular calls and doctor transfers remain disconnected for the demo; handset behavior and external delivery remain unverified. See [integration guide](docs/eigi-integration.md) and [PR #29](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/29).

- Added a private Plivo readiness command that checks account access and the configured account number through read-only requests. Reports contain only status labels. [Issue #13](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/13)

- Recorded exact-commit no-key submission verification, browser timings and restart evidence, authored-code counting, and live limitations. [Issue #18](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/18)

- Added the responsive care-team shell, saved records and Hindi transcript, persisted follow-up actions, and three key-free replays through shared dialogue and routing. [PR #19](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/19)

- Added opt-in Plivo reservations, signed status callbacks and an offline Pipecat adapter that reuses shared dialogue, records and routing. Public demo APIs exclude live records. Compose keeps live dispatch, media ingress and provider dependencies disabled. [PR #23](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/23)

- Atomic synthetic routing and immediate red interruption, persistent incident evidence, due-dose family previews, and a durable SQLite worker for daily scheduling, retries, acknowledgement and timeout fallback. Recipient work is simulated; no external contact. [Draft PR #21](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/21)

- Versioned SQLite check-in records and in-place foundation upgrade; validated, idempotent creation and event ingestion, ordered history, explicit uncertainty, and correction/confirmation provenance. [PR #25](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/25)

- Key-free Ovoz entry screen, locked Next.js and FastAPI services, same-origin readiness and retry, and a persistent synthetic SQLite profile in production Docker Compose. [PR #20](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/20)

- Shared synthetic Hindi dialogue with durable identity and consent gates, due-dose questions, explicit reading confirmation and correction, partial outcomes, and an in-transaction seam for routing. No live dispatch. [PR #22](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/22)

- 17 published GitHub issues #2-#18 and a local backlog index with small implementation topics, acceptance criteria, plan references, and dependency links. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)

- Complete Impeccable and UI/UX Pro Max skill packages with their references, scripts, and local data. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)

- Product requirements, patient and care-team user flows, issue-scoped implementation handoffs for the shared backend, key-free scenarios and live handset demo, and reviewed copies of the six source documents. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)
- Technical requirements covering architecture, no-key Docker startup, records, API contracts, dialogue, deterministic escalation, provider boundaries, and verification. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)
- An implementation tracker with milestone status, completion evidence, blockers, and an append-only activity log. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)

### Changed

- Documented Plivo handoff and acknowledgement evidence, optional Supabase row-access checks, and Twilio WhatsApp delivery versus actual receipt. Added issue-by-issue acceptance and blockers in [Plan 04b](docs/plans/04b-live-follow-up.md); no live capabilities enabled. [PR #24](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/24)

- Expanded AGENTS.md with task startup, branch/commit/push/PR delivery, issue creation and completion, CI verification, authorized merge, release promotion, changelog and tracker rules. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)

- Every plan now requires Ponytail throughout, both design skills for UI work, user-first layouts, modern design libraries with a concrete purpose, and GrillMe for blocked decisions requiring input. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)

- Consolidated Ponytail, GrillMe, Impeccable, and UI/UX Pro Max under `.agents/skills` and removed `.codex` and the skill-discovery symlink. `AGENTS.md` documents the four skills and the complete GitHub/documentation workflow. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)
- Documented feature-branch PRs into `development`, separate promotion to default branch `main`, and ongoing TRD, changelog, and tracker maintenance. [PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1)
