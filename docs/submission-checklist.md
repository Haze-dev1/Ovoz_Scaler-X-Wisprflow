# No-key submission verification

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
