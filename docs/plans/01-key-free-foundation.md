# Foundation · service skeleton and Docker

Follow the [shared implementation instructions](README.md). Issues #2 and #3 ship together in one foundation PR into `development`.

**#2 · Service skeleton.** After planning PR #1 lands, add locked Next.js/TypeScript and FastAPI services. Serve an Ovoz entry screen and fetch backend readiness through a browser-resolvable same-origin route. Initialize synthetic SQLite seed data idempotently. Return a working browser request and production build. The care-team layout belongs to #5 and check-in storage to #6.

**#3 · Docker startup.** After #2, build production images and a root Compose project with port 3000, internal backend networking, one backend worker and a backend-only SQLite volume. Default to demo. Document startup, logs, shutdown and persistence. List optional settings in `.env.example`; load live SDKs only when needed.

**Proof for #3.** From a fresh volume with no environment file or provider variables, run `docker compose config` and `docker compose up --build -d`. Open the page, observe a successful backend request, restart, and verify stored seed identity and count are stable. Record any step the machine could not execute.
