# Ovoz

Ovoz is a Hindi voice check-in assistant for older Indians with diabetes or high blood pressure. It records self-reported doses, readings, and symptoms, then routes follow-up to family, an ASHA worker, or a doctor. It never diagnoses or changes a prescription.

## Current status

This repository contains product documentation, user flows, implementation plans, and local agent skills. The application, Docker setup, and live integrations have not been implemented. It is not yet ready for hackathon execution.

Start with [the docs index](docs/README.md), [product requirements](docs/product.md), [user flows](docs/Userflow.md), and [technical requirements](docs/TRD.md). The [implementation handoffs](docs/plans/README.md) map each issue to its prerequisites and verification steps.

## Development workflow

[AGENTS.md](AGENTS.md) defines the complete agent workflow. Use [the issue backlog](docs/issues.md) to choose a small, reviewable work item; track actual progress in [docs/tracker.md](docs/tracker.md).

- `main` is the default and release branch.
- `development` is the integration branch.
- Start each task from the latest `origin/development` on a new `<type>/<layer>-<short-description>` branch, such as `feature/infra-docker-demo`.
- Review the diff, run the checks appropriate to the change, commit intended files, push the task branch, and open a pull request with base `development`.
- Merge accepted task PRs into `development` with a merge commit. Promote `development` to `main` through a separate PR when the user approves the release.
- Never push task changes directly to `development` or `main`, force-push shared history, or merge a PR without authorization.

## Documentation maintenance

Use [docs/tracker.md](docs/tracker.md) as the single implementation status record. Read it before work and update the affected milestone, verification evidence, blockers, and next action after every meaningful change. Keep its activity log append-only. Use `pending`, `in_progress`, `blocked`, or `completed`; completion requires evidence.

Maintain [CHANGELOG.md](CHANGELOG.md) under `Development` with concise changes and PR links. Update an existing entry when refining the same work. Keep [the TRD](docs/TRD.md), product requirements, and user flows consistent with implementation decisions. Reference source documents as historical inputs rather than editing them to match later choices.

Use scoped conventional commits, such as `docs(infra): add product and implementation plans`. Keep secrets and generated output out of commits.

## Hackathon startup contract

The implemented app must start with `docker compose up --build` from the repository root, without a `.env` file or any provider keys. The planned exposed URL is `http://localhost:3000`, showing the Ovoz main screen and synthetic demo scenarios. Live features may report `key not set`; the rest of the app must remain usable. Plan 1 implements this contract and plan 5 verifies it from a clean checkout.

The submission must contain roughly 300 or more lines of original application code written during the hackathon. Documentation, generated files, copied skills, and starter templates are not evidence of that requirement.
