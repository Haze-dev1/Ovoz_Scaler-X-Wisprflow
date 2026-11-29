# Ovoz agent instructions

Ovoz is a Hindi voice check-in assistant for older Indians with diabetes or high BP. It records self-reported doses, readings and symptoms, then involves family, an ASHA worker, or a doctor. It never diagnoses or changes a prescription. The repository currently contains planning documents and skills; runtime features remain unimplemented until the tracker has verification evidence.

## Start each task

1. Read [the tracker](docs/tracker.md) for current status, blockers, and next action.
2. Read [product requirements](docs/product.md), [user flows](docs/Userflow.md), and [the TRD](docs/TRD.md) for the affected behavior. Use [the plans](docs/plans/README.md) for execution order and [the issue backlog](docs/issues.md) for small work items.
3. Inspect the current branch, worktree status, remote, relevant code, and existing GitHub issue/PR before editing. Preserve unrelated user changes. Historical files in `docs/references/` are source material, not current implementation instructions.

## Required skills

Agent assets live only in `.agents/skills`; do not add a duplicate `.codex` folder.

- [Ponytail](.agents/skills/ponytail/SKILL.md): load at the start of every task and keep active throughout every plan. Build the simplest complete solution without sacrificing requested design quality, accessibility, or behavior.
- [Impeccable](.agents/skills/impeccable/SKILL.md) and [UI/UX Pro Max](.agents/skills/ui-ux-pro-max/SKILL.md): always use both for UI design, layout, styling, interactions, animation, and visual review. Start with the actual user's job and context, then choose the clearest layout and polished visual treatment. Modern component, icon, chart, and motion libraries are welcome where they improve a concrete interaction. Verify compatibility, pin versions, preserve reduced-motion/keyboard access, and keep key-free startup working.
- [GrillMe](.agents/skills/grill-me/SKILL.md): use when stuck on an ambiguous decision that needs user input. Inspect available facts first. Ask focused questions with a recommendation, wait before dependent work, and continue independent tasks. Make routine technical choices autonomously.

Sunita needs to know whom to visit and why. Dr. Sharma needs to identify and acknowledge unresolved red incidents. Rakesh needs a concise update that shows uncertainty honestly. Judges need obvious scenario controls and visible outcomes. Kamla's interface is a phone call; never add a screen, reading, or typing requirement to her flow.

## Git and GitHub workflow

The repository is public at [Haze-dev1/Ovoz_Scaler-X-Wisprflow](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow). Keep `main` as the default/release branch and `development` as the integration branch.

1. Fetch `origin` and start each new coherent task from the latest `origin/development`. Use an isolated worktree when other work is active. Continue an existing task on its existing branch/PR rather than opening duplicate PRs.
2. Use `<type>/<layer>-<short-description>`, lowercase with hyphens, for task branches. Types are `feature`, `fix`, `chore`, `refactor`, `test`, `docs`, and `perf`. Use scopes such as `infra`, `data`, `frontend`, `backend`, or `voice`; example `feature/frontend-scenario-panels`.
3. Implement the issue's scope, update affected docs, run meaningful checks, and review the complete diff. Stage intended files explicitly. Never commit secrets, `.env`, caches, generated builds, or unrelated changes.
4. Commit with `<type>(<scope>): <short description>`, using an imperative lowercase description, no final period, and a subject under 72 characters. Example `feat(backend): persist confirmed check-in events`.
5. For implementation or repository-change tasks, the normal delivery workflow is to commit, push the task branch, and open or update a reviewable PR into `development`. Carry this through without re-asking for routine push/PR permission unless the user limits the task to local work. Read-only reviews do not authorize edits or commits.
6. Link the relevant issue(s) in the PR. Describe the resulting behavior, verification actually run, remaining limitations, and migration/configuration needs. Inspect available CI checks, fix confirmed failures in scope, and report missing CI rather than calling it passed.
7. Leave PRs open for review. Merge only when the user authorizes it. Use a merge commit for accepted task PRs into `development`. Never commit or push task changes directly to `development` or `main`.
8. Promote `development` to `main` only through a separate release PR after user approval. Do not change the default branch, force-push shared history, or delete shared branches without explicit direction.

Planning changes for the current documentation task belong on its existing PR #1 until that task is accepted. New implementation tasks start from integrated `development`; if required planning changes are not merged yet, report that dependency rather than silently basing work on stale code.

## Small GitHub issues

- Break accepted implementation scope into small, independently reviewable topics rather than one issue per entire implementation plan. Search existing open and closed issues before creating one; update or reference an existing match instead of duplicating it.
- Include the problem and affected user, proposed scope, observable acceptance criteria, verification, dependencies, and links to the relevant plan/TRD/user flow. Keep optional live integrations separate from mandatory no-key demo work.
- Keep [docs/issues.md](docs/issues.md) as a compact index of issue numbers, scope, and dependencies. The live issue owns its discussion; [docs/tracker.md](docs/tracker.md) owns milestone progress and evidence. Avoid maintaining competing status copies.
- Keep implementation PRs focused on one issue or a small related set. Reference issue numbers in the PR and tracker. Creating a ticket does not mark its feature complete.
- Because `development` is not the default branch, do not rely on `Closes #N` automatically closing an issue after an integration merge. Once a user-authorized merge lands and acceptance evidence is recorded, close the completed issue explicitly and link the merged PR. Never close work merely because code was pushed or a PR opened.
- Discoveries outside current scope become small follow-up issues with concrete evidence. Do not expand the current implementation silently or create speculative backlog unrelated to accepted scope.

## Maintain docs and evidence

Before ending every change task:

- Update affected milestone/checklist entries in [docs/tracker.md](docs/tracker.md) with actual status, evidence, blockers, and next action. Use `pending`, `in_progress`, `blocked`, or `completed`. Completion needs observed evidence. Append to its activity log without rewriting earlier log entries.
- Maintain [CHANGELOG.md](CHANGELOG.md) under `Development` with actual changes and PR links. Refine an existing entry for the same work instead of adding duplicates.
- Update [the TRD](docs/TRD.md) for architecture, API, configuration, durable state, or implementation decisions. Keep product and user flows consistent. Preserve historical source copies.
- Check local document links, whitespace, and relevant code/build/runtime behavior. Record failures and skipped checks honestly. Do not claim a Docker launch, browser review, provider call, or message delivery without observing it.

## Build constraints

The final app must start with `docker compose up --build` from a clean checkout, without `.env` or provider secrets, and show the real Ovoz main screen on port 3000. Document optional settings in `.env.example`. Default to synthetic data and simulated recipient actions; missing provider credentials may show `key not set` without breaking the demo.

Use the TRD's shared dialogue/event/rule path for synthetic and live modes. Preserve confirmed versus unclear data, immediate red interruption, deterministic routing, idempotency, consent, retry limits, and durable deadlines. Keep secrets server-side and authenticate live controls/callbacks. Real calls/messages need explicit authorization for the actual recipients; provider setup alone is not recipient permission.

The hackathon expects roughly 300 or more lines of original application code written during the event. Copied skills, starter templates, generated files, documentation, or padding do not satisfy that requirement. Record evidence separately for demo readiness and real-call readiness.
