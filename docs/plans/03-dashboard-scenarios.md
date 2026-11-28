# Dashboard · saved records and scenario replay

Follow the [shared implementation instructions](README.md). This assignment delivers #4, #5, #11 and #12 in **one** PR from `feature/frontend-dashboard-scenarios` into `development`. Open it as a draft at #4. At each checkpoint fetch `origin/development`, verify external prerequisites are integrated there, and bring that base into this branch before implementation; earlier Plan 3 checkpoints stay in this PR. Do not pull peer branches, create a replacement shell or evaluator, merge the draft, or close issues. The coordinator reviews and owns final merge/closure.

**#4 · Design.** See the [care-team design specification](03-dashboard-design.md) for task flows, layout, states, and token/library decisions. This is reviewable without application code and uses the [TRD design requirements](../TRD.md#ui-design-and-library-requirements).

**#5 · Shell.** Requires #2 and #4. Build the responsive layout with keyboard access, visible focus, Hindi text wrapping and reduced motion. Verify empty, loading, error and narrow-screen states.

**#11 · Follow-up actions.** Requires #5, #9 and #10. Read the persisted transcript, due doses, readings, tasks and incidents through the API. Show active urgency, transfer outcome, delivery status and acknowledgement separately. Complete an ASHA task and acknowledge the correct doctor incident, then reload and verify both persisted. Display the configured mode and keep live data access restricted.

**#12 · Replay.** Requires #11 and #8. Add the three scenario controls and feed the following inputs through the shared dialogue and event handlers. Repeated clicks during a run reuse its request key. An intentional replay gets a fresh run ID. Observe saved results in the browser within one minute of event ingestion.

| Scenario | Conversation inputs | Expected result |
| --- | --- | --- |
| Normal | All three due morning doses taken; confirmed glucose 120 mg/dL and BP 130/80 mmHg; no reported symptoms | Complete record, factual family preview, no ASHA warning or doctor incident |
| Ran out | Two of three due doses taken; Glimepiride missed because ran_out; confirmed glucose 210; mild dizziness recorded | Warning with run-out reason, ASHA task, family summary; no doctor red incident from these fixture inputs |
| Chest pain + BP 190/110 | Reported chest pain interrupts collection; a separate confirmed BP event can reinforce the incident | Immediate doctor incident before normal close; transfer simulation; partial record; one incident even with both triggers |

Use distinct event IDs per run and deterministic order. Fixtures submit the same validated events to the same dialogue/rule handlers as live mode; never write final severity directly or maintain a separate mock rule evaluator. A red fixture must demonstrate interruption, not continue through a false normal closing sequence.

## Delivery and acceptance checklist

Checked means observed in this plan branch, not merged or issue closed. Replace pending runtime locations with actual code/test paths and cite the exact candidate SHA and commands/results in [verification evidence](#verification-evidence). Use browser and API evidence together; don't count docs as runtime proof.

| Done | Criterion | Location and evidence |
| --- | --- | --- |
| [x] | #4 ASHA visit priorities, doctor acknowledgement, family uncertainty, judge scenario path | [Tasks and proof](03-dashboard-design.md#tasks-and-proof); inspected against UF1/UF4/UF5 |
| [x] | #4 desktop and narrow layout, loading/empty/error | [Layout](03-dashboard-design.md#layout-and-hierarchy) and [states](03-dashboard-design.md#component-states); design review only |
| [x] | #4 design tokens, contrast/focus/reduced motion, compatible library choices | [Tokens](03-dashboard-design.md#design-tokens-and-accessibility) and [libraries](03-dashboard-design.md#library-choices); token ratios and package metadata/files below; [TRD](../TRD.md#ui-design-and-library-requirements) |
| [x] | #4 focused verification and maintenance docs | Below; [tracker](../tracker.md#m3-dashboard-scenarios), [TRD](../TRD.md#ui-design-and-library-requirements), [changelog](../../CHANGELOG.md#development) |
| [ ] | #5 actual Ovoz shell on desktop/narrow with keyboard navigation | Pending #2; integrated root route and browser keyboard/width checks |
| [ ] | #5 Hindi wrapping, visible focus, severity text, reduced motion | Pending #2; CSS and browser checks incl. 320px/390px, 1440px, zoom and emulated reduced motion |
| [ ] | #5 backend loading, empty and error; no invented delivery | Pending #2; capability API plus browser delayed/unavailable and unconnected states |
| [ ] | #5 focused verification and maintenance docs | Pending; build and observed browser result, TRD/tracker/changelog |
| [ ] | #11 saved record and recipient panels show patient, reason, source, age, mode and action outcomes | Pending #5/#9/#10; actual API route/component paths, saved transcript/doses/readings/task/incident assertions and browser review |
| [ ] | #11 task completion and correct incident acknowledgement survive reload; separate resolution | Pending; API persistence assertions plus browser reload and explicit resolve |
| [ ] | #11 duplicate/error handling and usable keyboard flow | Pending; repeat submission and injected read/mutation failure checks in browser/API |
| [ ] | #11 focused verification and maintenance docs | Pending; focused checks, TRD/tracker/changelog |
| [ ] | #12 Normal, Ran out and Chest pain + BP 190/110 use shared handlers and yield distinct saved results | Pending #11/#8; fixture and shared handler paths, chronological API events vs browser records/history, red interrupted partial record and one incident |
| [ ] | #12 no-key event-to-visible action within one minute; refresh/reconnect and double clicks do not duplicate | Pending; record ingestion-to-visible timing for each run, assert persisted IDs/counts, exercise deliberate fresh replay |
| [ ] | #12 browser/API evidence for all three, early acknowledgement, labelled timeout fallback and at least one unclear/refused/failed-transfer branch | Pending; actual browser run/test paths, saved deadline and ordered fallback assertions, ack cancels unsent work |
| [ ] | #12 focused verification and maintenance docs | Pending; actual no-key commands/results, TRD/tracker/changelog |

## Verification evidence

### #4 design checkpoint (base `aaffcfefbd43d7c48dcdd9668d3d7096a8e2895c`)

- `git fetch origin` and `git rev-parse HEAD origin/development`: both matched the planning merge. GitHub REST `GET /pulls/1` confirmed it merged; `GET /issues/{2,4,5,8,9,10,11,12}` returned the live acceptance criteria and dependency notes. `mise exec gh@2.106.0 -- gh pr list --state all --base development --json number,title,state,headRefName,mergeCommit` showed only merged PR #1 at inspection. No #2, #8, #9 or #10 implementation on the integrated base.
- `.agents/skills/impeccable/scripts/impeccable context --target docs/plans/03-dashboard-scenarios.md` loaded `docs/product.md` and confirmed no incumbent UI. Operate/Shape guidance applied to the proposed brief; no design approval, render, or detector run is claimed.
- `python "$PWD/.agents/skills/ui-ux-pro-max/scripts/search.py" 'healthcare care-team operations dashboard' --design-system -p Ovoz` returned grid/high-contrast guidance; rejected the sales funnel. `--domain ux` searches `focus not obscured` and `reduced motion` returned matching guidance. `--stack nextjs` search `responsive layout mobile` returned package-entry typography guidance and an unused image recommendation.
- Python `urllib.request` against `registry.npmjs.org` verified Lucide React `1.83.0` peers cover React 18/19 (Next’s supported stable peers in queried metadata) and Fontsource `5.3.0` has no framework peer. Python `tarfile` verified the four Lucide declarations, `devanagari-400.css`, and its WOFF2 in the published tarballs. Official Lucide, Next.js CSS, MDN details/reduced motion, and Fontsource general install docs returned HTTP 200; the Fontsource per-face install page returned 403, so used the package tarball and general docs. Exact integrated build compatibility waits for #2.
- Python sRGB relative luminance check of token pairs: text minimum 6.68:1, control boundaries 3.46:1 minimum, focus 6.82:1 minimum on intended light surfaces. This measures tokens, not rendered UI.
- Python `pathlib`/`urlsplit` validation resolved 53 local Markdown links and heading anchors across the five changed docs; `git diff --check` passed.
- `gh` on plain PATH failed (127); `mise exec gh@2.106.0 -- gh auth status` succeeded. `mise exec gh@2.106.0 -- gh pr checks 19` reported no checks, not a CI pass. No production build, Docker launch, browser, API mutation, live call, or message delivery run at this checkpoint.
