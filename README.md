# Ovoz

Ovoz is a Hindi voice check-in assistant for older Indians with diabetes or high blood pressure. It records self-reported doses, readings, and symptoms, then routes follow-up to family, an ASHA worker, or a doctor. It never diagnoses or changes a prescription.

## Current status

This repository contains product documentation, user flows, implementation plans, and local agent skills. The application, Docker setup, and live integrations have not been implemented. It is not yet ready for hackathon execution.

Start with [the docs index](docs/README.md), [product requirements](docs/product.md), and [user flows](docs/Userflow.md). The five [implementation plans](docs/plans/README.md) are ordered prompts for building and verifying the app.

## Development workflow

- `main` is the default and release branch.
- `development` is the integration branch.
- Start each task from the latest `origin/development` on a new `<type>/<layer>-<short-description>` branch, such as `feature/infra-docker-demo`.
- Review the diff, run the checks appropriate to the change, commit intended files, push the task branch, and open a pull request with base `development`.
- Merge accepted task PRs into `development` with a merge commit. Promote `development` to `main` through a separate PR when the user approves the release.
- Never push task changes directly to `development` or `main`, force-push shared history, or merge a PR without authorization.

Use scoped conventional commits, such as `docs(infra): add product and implementation plans`. Keep secrets and generated output out of commits.

## Hackathon startup contract

The implemented app must start with `docker compose up --build` from the repository root, without a `.env` file or any provider keys. The planned exposed URL is `http://localhost:3000`, showing the Ovoz main screen and synthetic demo scenarios. Live features may report `key not set`; the rest of the app must remain usable. Plan 1 implements this contract and plan 5 verifies it from a clean checkout.

The submission must contain roughly 300 or more lines of original application code written during the hackathon. Documentation, generated files, copied skills, and starter templates are not evidence of that requirement.
