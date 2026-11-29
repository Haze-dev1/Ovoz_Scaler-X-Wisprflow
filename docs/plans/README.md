# Implementation handoffs

Give a worker one issue number and its plan. Start once the dependencies in the [issue index](../issues.md) are integrated. The numbers group related work. Design can start alongside the service skeleton, provider setup can start after Docker and storage, and clean-checkout verification can run while handset access is pending.

| Assignment | Issues | Evidence to return |
| --- | --- | --- |
| [Service skeleton and Docker](01-key-free-foundation.md) | #2, #3 | Browser reaches FastAPI on a fresh no-key launch |
| [Persistent records](02-records-dialogue-rules.md) | #6 | Replayed events survive restart exactly once |
| [Hindi dialogue and confirmation](02b-dialogue.md) | #7, #8 | Saved answers match the confirmed conversation |
| [Routing and deadlines](02c-routing-jobs.md) | #9, #10 | Correct recipient actions under duplicate events, restart and timeout |
| [Dashboard and scenarios](03-dashboard-scenarios.md) | #4, #5, #11, #12 | Three scripted calls produce visible saved outcomes |
| [Provider boundary and handset call](04-live-voice-integrations.md) | #13, #14 | One authorized seven-step Hindi call and its dashboard record |
| [Live follow-up](04b-live-follow-up.md) | #15, #16, #17 | Independent proof for transfer, hosted storage and messaging |
| [Clean-checkout verification](05-submission-verification.md) | #18 | Exact candidate runs on port 3000 without keys |

See also the [recording experience research and redesign](06-demo-experience.md) for the current homepage, scenario presentation and role-play guide.

## Shared implementation instructions

Read [AGENTS.md](../../AGENTS.md), the [tracker](../tracker.md), the issue and its prerequisites. Use the [TRD](../TRD.md) for API and persistence contracts, [user flows](../Userflow.md) for transitions and [product requirements](../product.md) for the synthetic routing policy. Inspect merged code before choosing paths or dependencies. Follow the repository’s skill, PR and evidence requirements. Keep each PR to its assigned issue and update the tracker and changelog with checks actually run.

Build one backend. Scripted Hindi inputs and live speech enter the same dialogue, event storage and deterministic routing code. Both modes render saved records through the same dashboard. Only external I/O changes by mode. Keep the default checkout synthetic and keep live health data out of the public demo. Verify current provider documentation before pinning software or enabling a real call.

Use GPT‑6.2 Sol at medium effort for bounded implementation. Use high effort for transactional retries, callback ordering, incident acknowledgement and cross-PR review, where individually correct changes can conflict. GPT‑6.1 Sol at medium effort is suitable for executing a fixed verification matrix. These are worker settings. The runtime conversation model is configured separately.
