# Ovoz

Ovoz is a Hindi voice check-in assistant for older Indians with diabetes or high blood pressure. It records self-reported doses, readings, and symptoms, then routes follow-up to family, an ASHA worker, or a doctor. It never diagnoses or changes a prescription.

## Current status

The key-free app opens the care-team dashboard for fictional patient Kamla Devi. Run **Normal**, **Ran out**, or **Chest pain + BP 190/110** to see saved Hindi call turns, structured results, and simulated follow-up. The ASHA task can be completed with a note; a doctor incident can be acknowledged and then resolved separately. No real call or message is sent. See the [submission verification](docs/submission-checklist.md) for the exact tested commit, browser results, and live limitations.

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

From the repository root, with Docker and the Compose plugin running:

```sh
docker compose up --build
```

Open <http://localhost:3000>. The Ovoz entry screen shows **Demo mode**, then **Ready**, the fictional Kamla Devi profile, and **key not set** for live integrations. No `.env`, keys, hosted database, or speech-model download is needed. The first build needs access to the image and package registries.

| Task | Command |
| --- | --- |
| Validate resolved configuration | `docker compose config` |
| Run in the background | `docker compose up --build -d` |
| Inspect service state and health | `docker compose ps` |
| Tail service logs | `docker compose logs -f frontend backend` |
| Restart while retaining state | `docker compose restart` |
| Stop and remove containers while retaining state | `docker compose down` |

The backend is not published on the host. It stores SQLite at `/data/ovoz.sqlite3` in the Compose project's `sqlite` volume. Only use `docker compose down -v` if you intend to delete that project's local data. If the page reports **Backend unavailable**, inspect the backend logs, restore it with `docker compose start backend` (or `docker compose up -d backend` if it was removed), then select **Retry connection**. [`.env.example`](.env.example) describes the port override and optional 60-second synthetic acknowledgement window; without the override it is 15 minutes. The worker simulates recipients and autonomous calls; it makes no external contact.

Plan 1 verifies the entry screen and persistence; [Plan 5](docs/plans/05-submission-verification.md) verifies the complete submission, including scenario outcomes.

The submission must contain roughly 300 or more lines of original application code written during the hackathon. Documentation, generated files, copied skills, and starter templates are not evidence of that requirement.

## Eigi voice integration

Eigi is the selected live provider. Start with [the Eigi setup and acceptance guide](docs/eigi-integration.md) and [`.env.example`](.env.example). The default app stays key-free. The optional `live` Compose profile starts a restricted ingress for an HTTPS tunnel; private records remain on the local backend. The [operator workspace](http://localhost:3000/live) reviews live role-play calls using an in-memory operator token. No automated real call or message is enabled.

Telegram prototype summaries are available in [PR #32](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/32) through the private call-review workspace; see [setup and observed receipt](docs/eigi-integration.md#telegram-prototype-summary-17--pr-32). Sending is opt-in and separate from the synthetic scenario buttons.

### Recording the frontend demo

Open the homepage on port 3000, choose **Explore the demo**, and run the three sample scenarios. The **Demo guide** at `/instructions` gives the recording sequence, expected saved outcomes, Hindi role-play replies and optional live-call operator steps. Scenario replay needs no `.env` and contacts nobody; optional Telegram sending is a separate explicit action. Private saved-call review remains at `/live`.

To demonstrate a fresh Telegram delivery without live IDs, enable `OVOZ_TELEGRAM_ENABLED=1` and `OVOZ_TELEGRAM_DEMO_ENABLED=1`, with the existing server-only bot token/private-chat settings. Recreate the backend, finish a scenario, choose **Send sample to Telegram**, and show the received message in your bot chat. The guide also includes the user-provided previous receipt for presentations without configuration.
