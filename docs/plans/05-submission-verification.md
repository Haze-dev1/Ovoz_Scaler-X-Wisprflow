# Submission · clean-checkout verification

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#18 · Verify the candidate.** Requires #3, #10 and #12. Start as soon as those land. Record the live handset result separately when available. Use a disposable checkout at the exact candidate SHA, unique Compose project and fresh volume. Unset provider variables, omit `.env`, run `docker compose config` and `docker compose up --build -d`, open port 3000, then verify saved results survive restart. Remove only that disposable project.

| Requirement | Check |
| --- | --- |
| UF1 no-key entry | Main screen and three controls are usable on fresh startup |
| Normal | Complete saved record, family preview, no warning/red action |
| Ran out | Missed Glimepiride with ran_out, ASHA task, accurate due-dose count |
| Chest pain + BP 190/110 | Immediate doctor incident during the call, red precedence, partial outcome where appropriate |
| UF3 uncertainty | Misheard number needs confirmation, correction persists, third failure is unclear |
| Consent/privacy | Wrong person gets no health details; refusal stops; withdrawal cancels pending jobs |
| UF4 action state | Simulated versus delivered stays distinct; task completion and acknowledgement survive reload |
| UF5 timeout | 60-second demo deadline produces ordered Sunita/Rakesh fallback; early acknowledgement prevents unsent fallback |
| UF6 retries | Three total attempts, 30-minute spacing under injected clock, restart retains budget |
| Idempotency | Repeated clicks/webhooks/jobs create no duplicate check-in, incident, or recipient action |
| Live readiness | Missing keys give `key not set`; demo still works |
| UF7 evidence | Real call, transfer, storage, and messaging each marked verified or pending separately |

Measure the time between synthetic event ingestion and visible initial recipient action. Require the three scenarios to show the correct results within a minute; do not confuse the acknowledgement timeout with initial action latency.

Run production builds and focused regression checks. Inspect tracked source, frontend bundles and evidence for credentials and real patient data. Check callback authentication and scoped access for implemented live capabilities.

Record the commit, commands, date, observations and pending checks in `docs/submission-checklist.md`. Count tracked authored application source with a reproducible command and exclusions for generated output, vendored dependencies, skills, tests and docs. Compare with the [submission requirements](../product.md#hackathon-acceptance). Update the README with the startup command actually tested. Recheck the submitted SHA if promotion changes it.
