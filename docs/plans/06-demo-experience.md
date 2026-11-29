# Recording flow and capability research

Research date: 2026-11-30. Source baseline: integrated `origin/development` at `43e53ad`. This note supports the frontend recording redesign; it does not claim new runtime or provider verification.

## Product story and entry points

Ovoz collects self-reported medicine doses, home readings and symptoms by Hindi phone call. Kamla needs no app, reading or typing. The browser is for care teams, judges and the operator. Family needs a concise factual summary; Sunita needs whom to visit and why; the doctor view tracks unresolved red incidents. Do not promise complete detection or a guaranteed response. Source: [product](../product.md).

Recommended navigation, as a design inference: Home → three clearly visible synthetic scenario choices → existing care-team workspace; a separate live role-play guide → private saved-call review at `/live`. Explain the sequence as phone conversation → confirmed record → human follow-up. Keep the safe no-key synthetic path the primary recording entry. The existing [scenario controls](../../frontend/app/scenarios.tsx) already persist runs, handle retry with stable keys and use the shared backend dialogue; reuse that behavior.

## Three synthetic scenarios

These are fixed fixture outcomes, not live-call expectations. Identity and consent are accepted before the following answers. Sources: [fixture implementation](../../frontend/app/scenarios.tsx), [Hindi script](../../scripts/hi.json), [scenario acceptance](03-dashboard-scenarios.md#browser-acceptance-cases).

| Scenario | Scripted answers | Expected saved output |
| --- | --- | --- |
| Normal | Three due morning doses taken; sugar 120 with explicit read-back agreement; BP 130/80 with agreement; no dizziness, chest pain, breathlessness or swelling; mood fine | Complete; 3/3 due doses; confirmed readings; normal; family preview; no new warning task or red incident |
| Ran out | Yellow pill not taken because medicine ran out; other two morning doses taken; sugar 210 confirmed; BP not measured; dizziness yes; other listed symptoms no; mood fine | Complete; 2/3; Glimepiride `ran_out`; confirmed glucose 210; BP unmeasured; warning; Sunita task and family preview. Do not invent fasting context or a BP value |
| Chest pain + BP 190/110 | Report chest pain during first dose question; volunteer BP 190/110; explicitly agree to read-back; disconnect | Chest-pain event immediately opens one red incident before BP confirmation; confirmed BP reinforces the same incident; partial/interrupted record; simulated handoff and acknowledgement state. Missing fields remain missing |

Suggested spoken Hindi examples for explaining fixtures: “हाँ, ली थी”; “नहीं, दवा खत्म हो गई है”; “शुगर दो सौ दस आई थी”; “आज बीपी नहीं नापा”; “हाँ, थोड़ा चक्कर आया था”; “मेरे सीने में दर्द हो रहा है”; “बीपी एक सौ नब्बे और एक सौ दस है”; read-back agreement “हाँ, सही है।” These are role-play examples derived from the fixture, not prescribing advice or a requirement that exact wording must be recognized.

## Recommended live role-play for the recording

Use the previously observed working warning case as the guide's main example. The live provider prompt asks **four doses**, including the dinner white pill. Synthetic scenarios use **three due morning doses**, excluding dinner. Do not display a synthetic 2/3 expected result for this live script. Sources: [current provider prompt](../../scripts/eigi-system-prompt.txt), [observed call evidence](../eigi-integration.md#prompt-only-call-design-current).

| When Ovoz asks | Role-player says |
| --- | --- |
| Identity | “हाँ, मैं कमला बोल रही हूँ।” |
| Daily calls and sharing consent | “हाँ, मैं अनुमति देती हूँ।” |
| Yellow pill before breakfast | “हाँ, ली थी।” |
| Pink pill after tea | “हाँ, ली थी।” |
| White pill after breakfast | “हाँ, ली थी।” |
| White pill after dinner | “नहीं, नहीं ली।” |
| Why missed | “दवा खत्म हो गई है।” |
| Measured sugar? | “हाँ, नापी थी।” |
| Sugar number | “एक सौ बीस।” |
| Sugar read-back | “हाँ, सही है।” |
| Measured BP? | “हाँ, नापा था।” |
| BP numbers | “ऊपर एक सौ तीस, नीचे अस्सी।” |
| BP read-back | “हाँ, दोनों सही हैं।” |
| Dizziness, chest pain, breathlessness, swelling (separately) | “नहीं।” to each |
| Mood | “आज मेरा मन ठीक है।” |

Wait for one question at a time and every read-back. Expected after call reconciliation: three of four doses taken; after-dinner Metformin missed with `ran_out`; glucose 120 and BP 130/80 confirmed; warning plus ASHA/family follow-up. This exact general outcome was observed on the 2026-11-29 test; a new run still needs its own evidence. Sources: [Eigi prompt](../../scripts/eigi-system-prompt.txt), [call evidence](../eigi-integration.md#prompt-only-call-design-current).

The guide is for a consenting teammate playing a fictional Kamla, not real patient enrollment. An authorized operator places the call separately, reconciles the exact provider conversation after it ends, then loads the saved attempt in `/live`. If provider analysis is pending, reconciliation may return 409 and require retry later. The public page must not imply that its CTA dispatches a phone call. Sources: [authorized handset workflow](../eigi-integration.md#authorized-handset-test), [TRD migration](../TRD.md#eigi-migration--2026-11-29).

## Honest capability labels

- Synthetic replays create saved records and simulated recipient actions; they contact nobody. Source: [UF1](../Userflow.md#uf1-key-free-judge-entry).
- Current Eigi calls are prompt-only. Answers reach shared dialogue on **post-call reconciliation**. Synthetic red interruption is immediate; current live red routing is delayed until reconciliation. Do not advertise live real-time doctor alerts. Some older user-flow wording still describes in-call tools; current TRD and integration evidence take precedence. Sources: [TRD](../TRD.md#eigi-migration--2026-11-29), [current call design](../eigi-integration.md#prompt-only-call-design-current).
- Doctor transfer is deferred. The synthetic doctor incident and acknowledgement actions can demonstrate workflow without implying a clinician was contacted. Source: [future live wiring](../eigi-integration.md#demo-configuration-and-future-live-wiring).
- Telegram receipt was confirmed for the authorized prototype chat. Sending is an explicit operator action after a finished/reconciled live attempt; replay and reconciliation do not automatically send. A successful API response means sent, not read or doctor acknowledgement. WhatsApp is excluded. Source: [Telegram contract and evidence](../eigi-integration.md#telegram-prototype-summary-17--pr-32).
- Keep token, real contact information and attempt identifiers out of public screen recordings. `/live` remains an operator workspace; missing provider keys must not impair the synthetic demo. Source: [product delivery requirements](../product.md#delivery-and-technical-direction).

## Accessibility checks for the redesign

Use native links for navigation and buttons for replay. Preserve keyboard focus through retry and announce running/saved/failed states without moving focus. W3C requires a visible keyboard focus indicator and programmatically exposed status messages. Sources: [Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html), [Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Use severity words alongside color. Normal-size text needs at least 4.5:1 contrast; large text 3:1. Verify Hindi text wraps, and ensure the layout reflows at 320 CSS pixels without horizontal page scrolling. Sources: [Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).

Use comfortable targets (44px recommended for the main controls); WCAG 2.2 AA defines 24px minimum with exceptions. Respect reduced motion for optional reveal, waveform or scrolling effects; do not animate important instructions out of view. Sources: [Target Size Minimum](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html), [Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).

## Verification limits

This research inspected source files and official W3C guidance. It placed no calls, sent no messages, ran no scenarios, and read no secrets or participant health records. Runtime verification belongs to the implementation task and tracker.

## Implemented visual direction and interactions

The user pinned [Potpie](https://potpie.ai/) as the reference and chose samples before an optional real call. Visual inspection on 2026-11-30 found warm `#fbfaf6` surfaces, deep `#002f2c` type, lime actions, fine borders and a generous centred hero. Ovoz uses that palette and spacing with its own content, audio motif and care-team panels. Self-hosted Manrope replaces the system Latin face; the existing local Noto Sans Devanagari serves Hindi. The SIL OFL is committed with the font. No new npm dependency, remote font runtime, image service or component framework is needed. The generic UI/UX search suggested wellness neumorphism/testimonials; those do not fit the pinned reference or available evidence and were not applied.

Shared Home / Demo workspace / Demo guide navigation makes the sequence findable. Scenario buttons state expected inputs and outcomes; the actual outcome strip reads saved detail. Follow-up defaults to the selected record, with an explicit Include earlier check-ins control for the full queue. Native transcript disclosure keeps facts and actions visible. Keyboard focus, 44px main controls, semantic status text, responsive stacking and reduced-motion support are preserved.

## Verification — 2026-11-30

Verified runtime candidate: `be22252`, delivered in [PR #34](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/34). Later documentation-only changes do not alter that runtime.

- `npm run build --prefix frontend` passed locally; a production `docker compose --env-file /dev/null ... up --build -d --wait` passed in project `ovoz-frontend33`, with a ports-only override (frontend 3002, backend unpublished) and a fresh SQLite volume. No `.env` or provider credentials were supplied. Docker was initially manually paused; the user unpaused it before verification. Default port 3000 was occupied and was not replaced.
- A temporary Playwright/Chrome harness exercised the real production frontend/proxy/backend: Normal, Ran out, chest pain + confirmed BP 190/110; ASHA completion note; separate doctor acknowledgement and resolution; selected history and source evidence; reload; connection failure/retry; and a lost successful creation response followed by retry with exactly one saved run. All passed without page errors.
- After restarting both services, API snapshots of all three check-ins, ASHA note and doctor receipts matched exactly.
- All four routes were checked at 1440, 768, 390 and 320px without horizontal overflow. Home and guide navigation/anchors, one h1 per route, keyboard skip link, guide operator disclosure and eight Hindi reply groups passed. Desktop and mobile screenshots were visually reviewed after saved data loaded.
- A separate route-mocked live-review check passed loading, keyboard Telegram action, reload deduplication, disabled repeat, 1440/390px layouts and no page errors. One mocked send occurred. No real call, message or hosted write occurred in this task. Private invalid-token/off-mode error and sign-out were checked against the no-key backend.
- Palette contrast calculations: muted text on ground 5.68:1; secondary hero text 4.74:1; green ink on lime 9.93:1; normal/warning/red status text each over 7:1. This is a bounded browser/accessibility review, not a screen-reader audit.
- 143 changed-document local links/anchors and `git diff --check` passed. No remote CI is configured. Backend implementation and API contracts are unchanged; the earlier 61 backend-test evidence remains separate from this frontend verification.

Repeated runs initially matched multiple fictional completion notes and acknowledgement receipts after enabling the full queue; the harness was narrowed to the first matching item. This was a selector ambiguity, not an application error. Harnesses were temporary external test tools using Playwright Core and installed Chrome; no test-only dependency was added to the runtime. Research documents and screenshots do not count toward original application-code requirements. Review and acceptance of the PR remain pending.

## Browser evidence

[Homepage screenshot](../evidence/frontend-33-home.png) · [Saved scenario workspace screenshot](../evidence/frontend-33-workspace.png). Both contain fictional sample content only. The workspace example shows a red incident after separate acknowledgement and resolution; the check-in’s original red severity remains part of its history.

## Telegram without live IDs — #35

The user requested a fresh sample-send button and provided the [original Telegram receipt](../../frontend/app/instructions/telegram-receipt.png). The guide embeds the unmodified PNG as previous fictional-test evidence, with its four-dose example clearly separate from current three-dose morning samples. The workspace now sends the selected finished sample explicitly to the existing configured private chat; no operator token or attempt ID is entered. The user can then switch to the actual bot chat to demonstrate receipt. [Ready-to-send UI](../evidence/telegram-35-ready.png).

Both Telegram flags are required on the server; no-key startup remains disabled. The public sample route cannot access live records or accept a recipient/message. Shared saved summary construction, durable send claims, no retry for uncertain outcomes, a 15-second cooldown and 10 new claims per UTC day bound this presentation option. Private live-call authorization is preserved. The local preview on port 3002 has been recreated with only the existing Telegram settings and the explicit demo flag; voice mode stays off. Source `.env` and unrelated `.env.example` changes in the original worktree were preserved.

### Verification of the sample-send extension

- Production Compose/Next.js/TypeScript builds passed, first without any environment file and later with Telegram-only local configuration. No runtime dependency or schema migration added.
- **67 backend tests passed in the production image with networking disabled.** Includes new concurrent claim/restart, ambiguous hold, origin/completion/configuration gates, daily budget/cooldown, destination override and private-live-record rejection checks, alongside prior live/dialogue/routing/jobs regressions.
- Chrome with the real frontend/proxy/backend and only Telegram network I/O replaced passed one keyboard-triggered send, saved result/reload, duplicate HTTP replay, 403 for absent/foreign Origin, 422 for destination override, private-chat redaction and desktop/mobile layouts. Both services were restarted; the persisted mock provider count stayed exactly one.
- Separate intercepted-response UI checks passed rejected, ambiguous, rate-limited, unconfigured and transport-uncertain results. Held outcomes disabled repeats; pre-send configuration/rate errors remained recoverable. No real provider was contacted in these tests.
- The actual no-key preview showed disabled sending, a successfully served original receipt, working guide navigation, and no overflow at 1440/390/320px. The configured preview showed an enabled sample button with live mode off; a read-only browser check observed zero POSTs. **No real message or call was sent by the agent for this extension.** The historical receipt is user-supplied evidence; a new actual delivery awaits the user’s button action.
- The first HTTP/browser integration pass caught Next.js standalone using its container origin instead of the external Docker port; the proxy comparison was corrected to use external Host/protocol. Initial test-fixture errors omitted the routing hook’s required accelerated flag and reused a unique recipient-action tuple for budget seeding; corrected fixtures passed. Browser harnesses were corrected to wait for a finished/enabled sample before keyboard input and to drain intercepted polling requests before closing pages.
- 151 local Markdown links/anchors and whitespace checks passed. No remote CI exists. Hosted storage was not exercised for this extension; the shared transaction path and existing schema are used. User review of PR #34 / issue #35 remains pending.

## Homepage positioning and team refinement

The user requested clearer differentiation, supplied three team roles, asked for a more visible real-call guide and removed the long “Explain the prototype honestly” UI block. The homepage now leads with daily Hindi check-ins on an ordinary phone. Specific copy comes from [product requirements](../product.md#solution), [prescription/routine descriptions](../product.md#call-and-data-requirements), [missed reasons and confirmation](../Userflow.md#uf2-patient-check-in), and [recipient jobs](../Userflow.md#uf4-results-and-follow-up). The historical [Ovoz narrative](../references/Ovoz.md) supplies the fictional Kamla/far-away-son context; its statistics, old WhatsApp/provider choices and unimplemented transfer claims were not used.

The differentiators are an interface that does not require a patient screen, pills described by colour and routine, reported reasons for missed doses, explicit reading confirmation and different follow-up views for family/ASHA/doctor. The team uses only the user-supplied names and roles. The real-call guide now has a full-width callout and lime action below scenario controls. The requested long warning block is removed from the guide; backend behavior is unchanged. Dris and anti-slop were used for the copy; the skill’s independent verifier reported no missed patterns or unsupported copy claims.

Production Compose/Next.js/TypeScript passed for this refinement. Chrome verified the new hero, all three names and exact supplied roles, homepage layouts at 1440/768/390/320px, the 48px real-call action and its guide anchor, removed explanation block, preserved receipt image, zero page errors and zero POSTs. Updated the committed homepage/workspace screenshots. The backend runtime did not change, so the earlier 67-test result was not rerun. The first browser harness incorrectly waited for an enabled Telegram button while reviewing an existing selected record; it was changed to wait for the saved record instead.

## Direction contract: family hook and Potpie frame

**Thesis:** Speak to an adult child who hears “I am fine” but still worries about medicine doses and regular readings. The user chose an entirely English headline. Show a specific call-to-follow-up story immediately below it.

**Own-world:** Potpie-inspired warm white, deep green and lime. Continuous outer rails, faint ruled/perspective lines around the hero, registration marks and rectilinear product panels. Keep records on solid readable surfaces.

**Story:** A familiar reassurance leaves practical questions. A Hindi call records doses, reasons and confirmed readings; family and care workers see the context for follow-up. The prototype does not track clinic appointments.

**First viewport:** Compact framed navigation; centred emotional hook and concrete product description; primary sample CTA; one three-lane sample window showing conversation, saved facts and a human task.

**Form:** The user pinned Potpie as visual authority. Keep the team, guide, sample scenarios and Telegram receipt/send behavior. Compact workspace utilities so scenario controls and saved evidence share the first desktop view.

**Finish:** Verify the complete page and no-key scenario flow at desktop/mobile widths, preserve reduced motion, update screenshots and PR #34. No external calls/messages during verification.

### Family-frame verification and final review

The implemented hero uses the user’s parent/child motivation and an English headline: “I’m fine” leaves a lot unanswered. Subhead: Ovoz checks in by phone in Hindi about medicines, sugar and BP, showing what was reported and what needs follow-up. The user-pinned Potpie linework is expressed as continuous rails, a faint ruled/perspective plane and registered product-window corners. The static sample uses actual Ran out fixture values. The independent copy verifier identified “A person follows up” as implying completed action; it was changed to “A task for the care team.”

Final no-key production Compose/TypeScript and Chrome acceptance passed: all three real synthetic replays, lost-response recovery, saved ASHA/doctor actions, history/source links, reload, connection recovery, private invalid-token/sign-out, guide content, four routes at 1440/768/390/320px and no page errors. The saved-record heading appears at 733px in the 1440×1000 desktop check. Hero/Telegram/real-call anchors, receipt loading, reduced-motion behavior and disabled no-key sending passed. A first visual check exposed a margin-collapsed body that let the hidden skip-link background peek into view; flow-root corrected it and keyboard/hidden-state checks passed. Removed obsolete call-scene/full-width role-play styles. No backend runtime change or new external call/message.

The user then requested Devansh’s full role and a better clinician note. The note is a left-aligned split responsibility panel with a stethoscope icon, separate Ovoz/clinician rows and restrained green surface. The team now displays Forward Deployed Engineer @ eigi.ai. Current visual rules are recorded in [DESIGN.md](../DESIGN.md). Verdict: the requested frame, English hook, evidence hierarchy and responsive behavior are implemented; human acceptance remains pending on PR #34. Screenshot provenance: Chrome production captures with fictional sample data, no generated clinical imagery.

### Local-language homepage presentation

The user asked the homepage to say local language and show Hindi, Telugu and Kannada. A client-only button group switches the conversation text, with native language labels, language attributes and announced panel updates. The headline remains English. The primary action says Try the Hindi prototype; the examples explicitly distinguish that prototype from Telugu/Kannada previews. No runtime language/provider behavior changes. Two scoped Noto fonts and their OFL licenses are self-hosted so the native scripts do not rely on the viewer’s installed fonts or external requests. Sources: [Telugu font](https://github.com/google/fonts/tree/main/ofl/notosanstelugu), [Kannada font](https://github.com/google/fonts/tree/main/ofl/notosanskannada). Native phrases are illustrative translations of the same missed-dose example, not clinically reviewed call scripts.

Current production build/TypeScript passed. Chrome verified keyboard selection and native-script text/font families for all three examples at 1440/768/390/320px, with no horizontal overflow, page errors, POSTs or external requests. The full Devansh role and two-row clinician panel passed at those widths too. [Telugu preview](../evidence/language-preview-telugu.png) and [Kannada preview](../evidence/language-preview-kannada.png) are Chrome captures of illustrative text, not proof of provider calls. The independent copy verifier reported no remaining unsupported-language/human-action claims. No backend changes or extra runtime dependencies were added.

## User acceptance

On 2026-11-30 the user accepted the prototype and authorized PR #34 to merge into `development`. The verified runtime is `a31029d`; the acceptance commit changes documentation only. #33 and #35 meet the observed frontend and bounded/mocked sample-notification criteria. No remote CI is configured. Existing real-provider limitations and the distinction between language previews and the Hindi runtime remain recorded separately; this is hackathon prototype acceptance, not clinical/production certification.
