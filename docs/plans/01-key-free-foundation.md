# Plan 1: Key-free application and Docker foundation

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

Build the first runnable Ovoz slice. A judge must clone the repository, run one command with no environment file or credentials, open port 3000, and see the actual Ovoz dashboard with synthetic patient context and working scenario controls. This plan implements the runtime foundation; it does not claim live telephony.

**Prerequisites:** None beyond a usable local Docker toolchain. Read [P1 and P5](../product.md#key-features), [UF1](../Userflow.md#uf1-key-free-judge-entry), and [source assumptions](../references/README.md#resolved-differences-and-implementation-assumptions).

## Scope and suggested files

- `frontend/`: a small Next.js/TypeScript app, lockfile, production Dockerfile, main page, and backend API client.
- `backend/`: FastAPI app, pinned dependency manifest, Dockerfile, health endpoint, configuration, and SQLite connection/schema initialization.
- Root `docker-compose.yml`, `.env.example`, `.dockerignore` files, and README startup instructions.
- `docs/tracker.md` records evidence. Add a small smoke-check script only if it makes the real startup contract repeatable.

Keep local SQLite in a backend-only named volume. Next.js serves the visible app on container port 3000; FastAPI listens on its container interface. Route browser requests through a same-origin path or Next.js server endpoint so the browser never needs to resolve Docker's internal `backend` hostname. Decide the simplest arrangement and document it.

## Implementation sequence

1. Inspect installed Docker, Node, Python, and package tools. Choose supported compatible versions, pin dependencies and runtime image tags, and record the selected versions. Generate lockfiles with the package manager rather than writing invented lockfile content.
2. Create an application shell with Ovoz identity, a short product explanation, Kamla's fictional profile, a Demo status, integration readiness, transcript space, saved check-in summary, and Family/ASHA/Doctor panels.
3. Seed only synthetic identities and medicine descriptions. Use no dialable phone numbers. Label all demo data as self-report or synthetic as appropriate.
4. Add a backend health/readiness endpoint, local configuration defaults, and durable seed initialization that is safe to rerun. No startup import, validator, or SDK construction may require a secret.
5. Connect the main screen to the backend. Provide scenario selection and a minimal saved scenario-start event/result so the controls have real behavior. Full dialogue and routing arrive in plans 2 and 3; label any unfinished panels honestly.
6. Add Docker builds with deterministic dependency installation and health checks. The frontend must wait or retry when the backend is not yet ready. Persist SQLite outside the image and run a single backend worker for this prototype.
7. Add Compose port mapping `3000:3000`. Keep backend traffic internal unless an optional development override needs exposure. Avoid requiring external database services, downloaded voice models, provider DNS, or hosted auth at startup.
8. Define `.env.example` with placeholders for optional provider credentials and non-secret settings. Compose uses optional defaults, never a required `env_file: .env`. Default runtime mode is demo and real calls are disabled.
9. Document exact startup, shutdown, logs, data persistence, and synthetic-only reset behavior. Explain that provider integrations remain unavailable until configured.

## Verification and evidence

- Start from a checkout with no `.env` and all provider variables unset. Run `docker compose config` then `docker compose up --build -d`.
- Open `http://localhost:3000`; verify the Ovoz main screen, not an image default page. Save an observed UI result or screenshot if available.
- Confirm frontend-to-backend requests succeed in the browser. A passing `/health` alone is insufficient.
- Start a synthetic scenario, reload the page, and confirm the saved start/result persists. Restart the containers and confirm seed data is not duplicated.
- Verify live controls show `key not set`, and no outbound calls or messages occur. Check server logs for secret values without printing sensitive configuration.
- Verify a backend startup delay produces a usable loading/retry state. Run the frontend production build and the smallest backend smoke check.

## Finish line

Done means a clean no-key Docker launch visibly serves Ovoz on port 3000, the UI reaches the backend and persists a synthetic event across restart, dependencies are locked, and README/`.env.example` describe the observed behavior. Full scenario routing and real calls remain pending. If Docker execution is unavailable, leave the runtime acceptance pending and state exactly which checks could run.
