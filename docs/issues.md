# GitHub implementation backlog

Provider update (2026-11-29): Eigi replaces the direct Plivo/Pipecat path for #13/#14. See [current Eigi implementation and acceptance](eigi-integration.md); the original issue titles below retain their historical wording.

These are small work items derived from the implementation handoffs. Each live issue contains its problem, bounded scope, acceptance criteria, verification requirements, and dependencies. GitHub owns discussion and open/closed state; [the tracker](tracker.md) owns milestone evidence. Creating these tickets does not start implementation.

All implementation depends on integrating [planning PR #1](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/1) into `development`. Follow [AGENTS.md](../AGENTS.md) for branch, commit, push, PR, merge, and issue completion rules.

| Issue | Plan | Dependencies |
| --- | --- | --- |
| [#2: add frontend and backend service skeletons](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/2) | [Plan 1](plans/01-key-free-foundation.md) | Planning PR #1 only |
| [#3: package key-free startup with Docker Compose](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/3) | [Plan 1](plans/01-key-free-foundation.md) | [#2](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/2) |
| [#4: define the care-team design system and layout](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/4) | [Plan 3](plans/03-dashboard-scenarios.md) | Planning PR #1 only |
| [#5: build the responsive care-team dashboard shell](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/5) | [Plan 3](plans/03-dashboard-scenarios.md) | [#2](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/2), [#4](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/4) |
| [#6: persist check-ins and idempotent events in SQLite](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/6) | [Plan 2](plans/02-records-dialogue-rules.md) | [#2](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/2) |
| [#7: implement consent and seven-step Hindi dialogue](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/7) | [Worker plan](plans/02b-dialogue.md) | [#6](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/6) |
| [#8: confirm readings and preserve unclear answers](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/8) | [Worker plan](plans/02b-dialogue.md) | [#7](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/7) |
| [#9: add deterministic warning and red-flag routing](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/9) | [Worker plan](plans/02c-routing-jobs.md) | [#6](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/6), [#7](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/7) |
| [#10: persist retries and acknowledgement deadlines](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/10) | [Worker plan](plans/02c-routing-jobs.md) | [#6](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/6), [#9](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/9) |
| [#11: connect follow-up panels and human actions](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/11) | [Plan 3](plans/03-dashboard-scenarios.md) | [#5](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/5), [#9](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/9), [#10](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/10) |
| [#12: replay the three required judging scenarios](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/12) | [Plan 3](plans/03-dashboard-scenarios.md) | [#11](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/11), [#8](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/8) |
| [#13: gate live mode and authenticate provider callbacks](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/13) | [Plan 4](plans/04-live-voice-integrations.md) | [#3](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/3), [#6](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/6) |
| [#14: connect Pipecat to an authorized Hindi test call](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/14) | [Plan 4](plans/04-live-voice-integrations.md) | [#13](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/13), [#8](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/8), [#9](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/9) |
| [#15: verify doctor transfer and acknowledgement](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/15) | [Worker plan](plans/04b-live-follow-up.md) | [#14](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/14), [#10](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/10) |
| [#16: add optional Supabase persistence](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/16) | [Worker plan](plans/04b-live-follow-up.md) | [#6](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/6), [#13](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/13) |
| [#17: send prototype summaries through a Telegram bot](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/17) | [Worker plan](plans/04b-live-follow-up.md) | [#13](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/13), [#9](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/9) |
| [#18: verify clean-checkout hackathon readiness](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/18) | [Plan 5](plans/05-submission-verification.md) | [#3](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/3), [#12](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/12), [#10](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/10) |

| [#33: make the hackathon demo and role-play easy to present](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/33) | [Frontend experience](plans/06-demo-experience.md) | Integrated #4/#5/#11/#12 and #17 |

| [#35: demonstrate Telegram from a sample without live IDs](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/issues/35) | [Frontend experience](plans/06-demo-experience.md) | Integrated #17; #33 / PR #34 |

## Suggested order

Start the service skeleton and design-system topic after planning is integrated. Follow the dependency links for Docker, records, dialogue, rules, job handling, dashboard panels, and scenario replay. Mandatory submission checks depend on the complete key-free path.

Live readiness, voice calls, and handoff require verified provider access and explicit authorization for actual recipients. Supabase and Telegram are optional integrations and do not block mandatory no-key readiness. A missing provider blocks only its relevant live verification.

Keep each implementation PR focused on one issue or a small related set, link the relevant issue numbers, and record actual checks. After an authorized merge into `development`, close only the issues whose acceptance criteria have observed evidence; do not rely on default-branch auto-closing.
