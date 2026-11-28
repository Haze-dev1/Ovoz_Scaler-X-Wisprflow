# Implementation plans

These five files are complete execution prompts, structured using the Opus prompt skill: whole task, context, scope, sequence, stopping rules, durable progress, verification, and an observable finish line. They do not require a particular model or invoke one automatically.

Run in order. Each plan starts by inspecting what earlier plans actually delivered. All are pending as of 2026-11-28.

| Plan | Outcome | Flow coverage | Depends on |
| --- | --- | --- | --- |
| [1. Key-free foundation](01-key-free-foundation.md) | One-command Docker startup and working Ovoz main screen | UF1 | None |
| [2. Records, dialogue, rules](02-records-dialogue-rules.md) | Confirmed data, deterministic routing, durable jobs and acknowledgement | UF2, UF3, UF5, UF6 | 1 |
| [3. Dashboard scenarios](03-dashboard-scenarios.md) | Complete synthetic judging experience and care-team actions | UF1, UF4, UF5 | 1, 2 |
| [4. Live voice integrations](04-live-voice-integrations.md) | Authorized real Hindi call with individually verified live capabilities | UF2, UF3, UF5, UF7 | 1, 2, 3 |
| [5. Submission verification](05-submission-verification.md) | Clean-checkout evidence, original-code review, and integration PR | UF1-UF7 | 1-3; records plan 4 limits |

The key-free demo is mandatory. A working real call is the source spec's additional goal and depends on provider access. Missing keys must not prevent plans 1-3 or key-free verification in plan 5.

Keep execution state in docs/tracker.md when implementation starts. These plans record no completed implementation. Product decisions are in [product.md](../product.md), detailed paths in [Userflow.md](../Userflow.md), and unresolved assumptions in [source review](../references/README.md).

Every plan requires Ponytail throughout, both Impeccable and UI/UX Pro Max for design work, and GrillMe for a blocked decision requiring user input. Follow the skill links and user-perspective requirements in each execution contract.
