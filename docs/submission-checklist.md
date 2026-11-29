# No-key submission verification

## Release verification · 2026-11-29

Runtime candidate: `7365e0a02456581a9bfacb0d9974096d99ce3a2a` (merged Eigi PR #29). The user authorized promotion from `development` to `main` conditional on verification. This gate passed for the key-free synthetic demo; it does not establish clinical or complete live-call readiness. The earlier candidate evidence below remains historical.

- A clean clone contained no `.env`. With a sanitized host environment, `docker compose --env-file /dev/null -p ovoz-release-7365 -f docker-compose.yml -f /private/tmp/ovoz-release-ports.yml config --quiet` and `up --build -d --wait` passed on a fresh SQLite volume. The temporary override published the frontend on 13039 and removed the backend port because the user's existing app occupied 3000. The default 3000 binding was configuration-reviewed, not relaunched. The production Next.js build and TypeScript checks passed; health reported `ready`, `demo`, `sqlite`, and live capability reported `key not set`.
- Production Python 3.13 image, networking disabled and tests mounted read-only: `PYTHONPATH=/app:/app/backend python -m unittest -v test_records test_dialogue test_routing_jobs test_dashboard backend.tests.test_routing backend.tests.test_live_provider_readiness test_eigi_analysis` passed **38 tests**.
- An isolated Python 3.13 venv using the hash-locked requirements plus temporary `httpx2==2.16.2` passed the same suites plus `test_eigi test_live_alerts test_live_jobs`: **56 tests**. Provider calls were mocked. No runtime dependency files changed.
- Chrome opened the new home page and followed its sample-check-in link to `/care-team`. Normal, Ran out and Chest pain + BP 190/110 produced normal, warning and red saved records respectively. ASHA completion with a note, doctor acknowledgement and separate resolution, reload, disabled phone controls and live-disabled operator feedback passed. Desktop 1440px and narrow 390px screenshots were reviewed; no horizontal overflow or page errors were observed.
- After simulated actions settled, a full Compose restart recovered from a transient health 503 to ready. A second browser pass compared all three complete check-in details, tasks and incidents exactly with the settled pre-restart JSON snapshot: unchanged.
- Verification corrections: Docker Desktop was initially paused and the user unpaused it. Host npm failed because the installed default Node binary lacked a system library; the production Docker build passed. The first browser harness expected the wrong live-disabled wording; corrected to the actual response. Its first snapshot comparison also captured expected `created` → `simulated` worker progress; capturing a settled baseline and repeating restart passed. Impeccable context loading was unavailable, so the existing product/design docs were read directly.
- GitHub returned no commit statuses or workflow runs; there is no Actions workflow. No CI pass is claimed. Release evidence changes only Markdown and preserves the tested runtime tree.

No real provider request, call, message or hosted database operation was performed for this release gate. Eigi's accepted prompt-only path routes red symptoms after the call; recording retention, unused dispatch tool/tunnel requirements and automatic conversation metadata matching remain follow-up limitations. Doctor transfer and external delivery remain unverified (#15/#17). This release retains default-off live controls and the user's private `.env` unchanged.

## Earlier candidate · 2026-11-28 UTC

Runtime candidate: `2339a178d1805ede92aee91cffe9be7d5735e5b1` (merged dashboard [PR #19](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/19)). Verified on 2026-11-28 UTC in a clean detached clone with no `.env` and a fresh named volume. This is evidence for the synthetic demo, not a clinical or live-provider readiness claim.

## Observed results

- `docker compose --env-file /dev/null -p <scratch> config --quiet` and `up --build -d --wait` succeeded with a sanitized environment. Chromium opened Ovoz on default port 3000 and observed readiness, `key not set`, and synthetic reads returning 200. Stopping the backend produced 503 and a visible retry; restoring it and retrying by keyboard returned 200.
- In Chromium, the buttons ran real saved dialogue. The measured times below use the saved event's server timestamp and the first matching panel observation in the browser (polling granularity about 50 ms); click-to-visible is separate.

| Scenario | Saved outcome | Click → visible | Event → visible |
| --- | --- | ---: | ---: |
| Normal | Completed, family preview, no ASHA task or doctor incident | 599 ms | 104 ms |
| Ran out | 2 of 3 due doses taken, Glimepiride `ran_out`, ASHA task and family preview | 1,659 ms | 1,523 ms |
| Chest pain + BP 190/110 | One doctor incident before numeric confirmation/finish; confirmed BP reinforced the same incident; call remained partial | 1,595 ms | 1,455 ms |

- Full Compose restart retained the three check-ins and exact saved detail snapshots without rerun, including 49/44/16 ordered events, action keys, saved ASHA completion and separate doctor acknowledgement/resolution. The SQLite inode and single synthetic profile were unchanged. A second incident remained distinct when the first was acknowledged/resolved. Chromium also passed duplicate click, accepted-response-loss retry after reload, fresh intentional run IDs, unclear BP without a fabricated value, and narrow reflow without browser exceptions.
- On a separate fresh project with `OVOZ_DEMO_ACK_ACCELERATED=1` and port 3038, the unacknowledged red incident retained its deadline across restart and produced simulated ASHA then family fallback; early acknowledgement prevented fallback on the other incident. No action was sent externally.
- In the production backend image, with host tests mounted read-only under `/app/backend` and `PYTHONPATH=/app:/app/backend`, `python -m unittest -v test_records test_dialogue test_routing_jobs test_dashboard backend.tests.test_routing` passed **30 tests**. This includes confirmation/correction, identity and opt-out, rule boundaries, retries, lease recovery, both acknowledgement/timeout orders, and deduplication. An initial invocation without the tests mounted failed at import; the corrected run passed. Early browser-harness attempts did not pass; the final two isolated runs exited zero.
- A conservative authored-source sample from `backend/dialogue.py`, `follow_up.py`, `jobs.py`, `record_models.py`, `records.py`, `records.sql`, `records_v2.sql`, and `routing.py` clears the roughly 300-line bar. For a reproducible lower bound, the three new runtime modules below contain more than 300 nonblank non-comment lines alone. Their initial implementation commits are `9d3fa9d` and `8afce6d`; no frontend starter code, tests, fixture data, skills, docs, dependencies, generated artifacts, or lockfiles are counted. Git history corroborates the implementation window, not provenance by itself.

```sh
candidate=2339a178d1805ede92aee91cffe9be7d5735e5b1
for path in backend/dialogue.py backend/follow_up.py backend/jobs.py; do
  git show "$candidate:$path" | awk -v file="$path" 'NF && $0 !~ /^[[:space:]]*#/ {n++} END {print file, n}'
done
```

## Not verified

The candidate does not enable a real Hindi handset call, provider transfer, live doctor acknowledgement, hosted Supabase storage, or WhatsApp delivery. No provider or real recipient was contacted. Live drafts remain separate. No GitHub CI checks were reported on the dashboard acceptance; local verification is not a remote CI pass. Promotion to `main` needs separate approval and verification of the promoted commit.
