# Plan 5: Clean-checkout verification and submission readiness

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

Verify the repository the way judges will receive it. Fix release-blocking startup and flow defects, provide reproducible evidence, and prepare a PR into `development`. Keep `main` as the default branch; promotion to it is a separate user-authorized release step.

**Prerequisites:** Plans 1-3 are implemented. Plan 4 may have recorded external blockers, but the key-free app must be complete. Read [hackathon acceptance](../product.md#hackathon-acceptance), all [user flows](../Userflow.md), and root [workflow](../../README.md#development-workflow).

## Scope

Use the actual Docker app and saved records. Add only checks that prove the judging contract and critical state transitions. Fix discovered defects at their shared cause and rerun affected checks. Do not pad the code count, add unrelated features, or claim clinical/production readiness.

## Clean-checkout startup verification

1. Inspect the diff, branch base, untracked files, dependency locks, and public repo metadata. Confirm `main` remains default, `development` is the integration branch, and no local-only source is needed to build.
2. Create a disposable clean checkout or worktree of the candidate commit. Do not read a developer's `.env` or borrow their data volume. Give Compose a unique project name and fresh named volume to avoid touching another run.
3. With provider variables unset and no `.env`, run `docker compose config`, build, and start. Confirm the command needs no credentials, account creation, SQL setup, or manually copied file.
4. Open port 3000 and confirm the actual Ovoz main screen. Confirm browser requests reach the backend. Check Compose health, runtime errors, and integration readiness.
5. Restart containers and confirm saved synthetic records survive. A fresh volume must initialize successfully without duplicate seed rows.
6. Check `.env.example` has placeholders for every optional setting used in docs, and no live credential is accidentally required through Compose interpolation or validation.

## Product verification matrix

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

## Security and repository checks within this scope

- Review tracked files and staged diff for credential values, actual contact details, real health records, generated output, caches, and private machine paths. Use a scanner if already available; do not dump sensitive matches into logs.
- Confirm provider keys are absent from frontend bundles. Verify untrusted transcript text renders as text, requests are validated, SQL is parameterized, and live call creation is gated to approved recipients.
- If Supabase exists, review its RLS and server credentials. A disabled/unimplemented live integration should remain clearly unavailable.
- Verify optional callbacks reject invalid signatures. No public app endpoint may make arbitrary live calls.
- Run production builds and the focused regression suite. Recheck only affected areas after fixes unless new failures justify broader testing.

## Original-code and submission evidence

Use a reproducible line-count command over tracked authored application source. State included paths and exclude generated clients, lockfiles, copied templates/skills, tests if presenting application-only count, docs, and vendored dependencies. Inspect representative core files and commit history to support authorship during the hackathon. Raw line count alone cannot prove authorship. Report the count honestly; do not inflate it with blank lines or copied boilerplate.

Update README with the exact verified startup command, exposed URL, no-key scenario instructions, optional live configuration, persistence behavior, and known limits. Create a concise `docs/submission-checklist.md` listing commit SHA, check date, pass/fail/pending evidence, original-code counting method, and live-integration blockers. Avoid including real personal data in screenshots.

## PR and release procedure

1. Review the final diff against the latest `origin/development`, fix confirmed blockers, and stage intended files explicitly.
2. Commit with a scoped conventional subject under 72 characters; push the task branch and open the PR with base `development` when authorized.
3. Use the user's PR template, filling relevant checks with actual evidence and explaining inapplicable checks. Separate passing demo checks from pending live ones.
4. Inspect available CI results. If there is no CI configured, say so; local verification is not a CI pass.
5. Leave the PR open for review. Once authorized and accepted, merge into `development` with a merge commit. Do not merge as part of this verification prompt without that authorization.
6. Prepare release-promotion evidence for a later `development` to `main` PR. Judges run the submitted ref, so rerun or confirm the exact candidate SHA after promotion. This plan does not authorize promotion or change the default branch.
7. Stop only the disposable Compose project created for verification. Preserve any other running app, volume, and uncommitted user change.

## Finish line

Submission-ready means the exact candidate commit passes clean-checkout key-free Docker startup, all three scenarios and critical failure branches, persistence and duplicate checks, and the original-code requirement is supported by evidence. README and submission checklist match observed results. The PR targets `development`; default `main` is unchanged. An unavailable live call remains an explicit separate limitation. Report any unmet judging requirement as a blocker rather than marking this plan done.
