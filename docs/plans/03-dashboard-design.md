# Ovoz care-team dashboard design (#4)

This file preserves the initial dashboard checkpoint. See [current frontend design](../DESIGN.md) and [recording experience](06-demo-experience.md) for the user-selected Potpie frame and later presentation changes.

**Operate · `/` · proposal for review.** A Hindi phone check-in becomes a saved record and, when needed, a person’s next action. The signature interaction is **Follow the reason**: a reason in a task or incident links to its saved source in the check-in, identified by speaker, time, and evidence label. A new action appears as soon as saved state is read; it must never wait for the transcript to finish. This is a one-patient demo workspace, not a clinical decision tool, a production role console, or an interface Kamla uses.

## Tasks and proof

| User | First question → action | Visible proof |
| --- | --- | --- |
| Sunita (ASHA) | Who should I visit next, and why? → Start with the highest-priority open task (oldest first at equal priority), inspect the source check-in, add a short follow-up note and complete it. | Patient, reason (e.g. “Glimepiride — ran out”), time and age, priority, saved completion actor/time/note. Completion does not rewrite the original report. |
| Dr. Sharma | Which red incident still needs me? → Find unacknowledged incidents before acknowledged/unresolved incidents; read evidence and acknowledge this incident. Resolve separately. | Reported trigger(s), patient, creation time/age, deadline, handoff outcome, recipient action states, acknowledgement actor/method/time, and resolution status. A simulated transfer or delivered alert is not acknowledgement. |
| Rakesh | What changed today, and what is unknown? → Read the short family preview without scanning the dialogue. | Factual due-dose count, missed reasons, confirmed readings with units, reported symptoms and meaningful missing data. “Preview — not sent” for preview only; show saved transport status separately. No advice or “all well” inference. |
| Judge/operator | What does Ovoz do? → Choose **Normal**, **Ran out**, or **Chest pain + BP 190/110**; see saved results, follow the visible evidence, and return to prior runs. | Persistent Demo/synthetic and simulation labels, call outcome separate from severity, ordered transcript, structured record, and actual saved recipient panels. No real call/message in demo. |

## Layout and hierarchy

**Desktop (≥64rem).** Deep-indigo masthead with Ovoz, “Care team”, and backend-reported mode; no sticky chrome. The white patient strip has Kamla Devi, Sitapur, synthetic identity, and selected check-in/local timestamp. A compact scenario strip below it groups the three labelled buttons equally; **Call now** and integration readiness are secondary and shown only with honest availability text (live controls require authorized mode, not just a configured key). Below that, align two columns (roughly 3:2): **Follow-up** first, **Check-in record** second. In Follow-up, open urgent incidents lead, then open visit tasks, then family preview; keep the section headings in place even when empty. Put the active incident and its primary acknowledgement in this first work area, not in a toast or modal. The record column starts with lifecycle and severity as separate labels, then due doses, readings, symptoms/mood, and the ordered transcript. Provide a native history selector near the selected run so prior runs are reachable without dashboard navigation.

**Narrow (<64rem).** Keep the same document and focus order: patient context → scenario controls/history → urgent and other follow-ups → saved record. Allow scenario buttons to wrap; at <36rem let them fill one row each. Keep contextual actions next to their incident/task; wrap reason/status/note content rather than hide columns or force side-scroll. Use a single page scroll, flat grouped rows, and lists or definition lists for records, not a horizontally scrolling grid. Provide a skip link to main and a labelled jump to the record near Follow-up so task-first order does not bury evidence. Reason links identify their source even when the display switches to that check-in; never bind an action to whichever run is currently selected. Keep live and synthetic records separate server-side.

**Record language.** Use “2 of 3 due doses reported taken”, not a percentage; the denominator is due opportunities only. Label “Confirmed”, “Awaiting confirmation”, “Unclear”, “Not measured”, and “Not collected” distinctly, and leave units attached to values. Show incomplete/interrupted independent of saved urgency; don’t turn absent symptoms into “No symptoms reported” unless explicitly answered. Tag Devanagari `lang="hi"`; use a Hindi face with shaping support and generous leading. Transcript is inert text: preserve turns and break long tokens, not Hindi character clusters intentionally. Render timestamps with clear local zone and relative age where useful; deadlines come from the server, never a browser-triggered escalation.

## Component states

| State | Presentation and interaction |
| --- | --- |
| Empty / unconnected | “No check-ins yet” + a path to a scenario when wired; section-specific “No open incidents” / “No visit tasks” / “No family update for this check-in” only after a successful read. In #5, “Not connected yet” for unimplemented data/actions, not an empty result or worked example. |
| First load / refresh | Reserve section space, show “Loading saved check-in…” with `aria-busy` on the section. On polling keep the last saved view and focused element; announce meaningful state changes in a short status region, not the transcript or each countdown tick. |
| Read error / stale | “Couldn’t load saved results” + Retry. If showing a previously fetched result, label it stale and show the last successful refresh; don't imply successful save, fresh urgency status, or new delivery. Missing live keys are an integration status, not a dashboard error. |
| Available / selected | Native controls, text labels, consistent default/hover/active/focus states. Selected history is marked in the native control; a replay button starts a run (not a toggle). Red/amber/normal labels have plain words; no color-only meaning. |
| Pending / disabled | Label pending verbs (“Starting…”, “Saving…”), suppress repeat submission without dropping focus, and explain disabled controls in adjacent text. Keep stable IDs/keys and reload authoritative results. |
| Mutation success / failure | Only announce completion/acknowledgement/resolution after a successful write and authoritative read. Show inline failure with retry, preserve notes and partial data, reconcile unknown outcomes before repeating. Keep or restore focus to a nearby status/action if the invoking button disappears. Acknowledged remains unresolved until separately resolved. |
| Timeout / simulated delivery | Distinguish configured mode from each action’s state: created, simulated, attempted, delivered, failed, etc. Show the persisted deadline and “Accelerated demo: 60 seconds” only when configured. Keep prior attempts and the saved fallback order visible. |

## Design tokens and accessibility

Cool indigo ground and masthead, bright white work surfaces, numbered transcript turns, and a narrow rule beside source evidence form the visual identity. The light work surface fits a phone in daylight or a clinic desk. No photos, gradients, charts, oversized marketing hero or badge walls. Status color belongs to status only.

| Role | Value / pair (foreground on background) |
| --- | --- |
| Work surface / canvas | `--paper #FFFFFF`, `--ground #F1F4FC` |
| Text / secondary | `--ink #172642`, `--muted #485674` on paper or ground |
| Masthead | `#FFFFFF` on `--masthead #18274B` (non-interactive) |
| Primary / hover / selection | White on `--action #304AA2`; white on `--action-hover #253A86`; action ink on `--selected #E7EDFF` |
| Normal / warning / urgent | `#205842` on `#E6F4ED`; `#734200` on `#FFF1D7`; `#931D38` on `#FCE8ED` |
| Dividers / control boundary / focus | Decorative divider `#D7DFEF`; control boundary `#7483A3` on paper or ground; focus `#304AA2`, 2px outline with 2px surface gap |
| Typography | `system-ui, "Noto Sans Devanagari", sans-serif`; explicitly prefer Noto Sans Devanagari on Hindi spans. 0.875rem metadata, 1rem body/actions, 1.25rem section headers, 1.75rem title; weight 400/600 for Latin; body line-height 1.5 and Hindi 1.65. Tabular numbers where supported. |
| Space / shape | 4/8/12/16/24/32px (rem equivalents), 8px radius, 44×44px minimum control targets with 8px between; 16px narrow and 24px wide gutters, 80rem content max. |
| Motion | A 160ms color transition on interactive affordances; optional single background fade on the target of an explicit source jump. No entrance sequence, scroll animation, pulsing urgency, or simulated progress. Under `prefers-reduced-motion: reduce`, omit transitions; state and focus still update instantly. |

Text target ≥4.5:1; control boundaries and visible focus ≥3:1. Focus lives inside light regions, never clips, and is not covered by chrome. Use native buttons, labels, and one logical Tab order; links for movement, buttons for mutations. Confirm contrast, keyboard, 200% zoom/Hindi wrapping, and narrow-screen layout against rendered UI in #5, not from docs alone.

## Library choices

| Need | Choice and tradeoff |
| --- | --- |
| Components and layout | Extend the integrated Next.js/React/TypeScript shell from #2 with semantic HTML, CSS Grid/normal flow, native controls and, where needed, [native `details`/`summary`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details) for secondary detail. Shared styles are enough; no component runtime, modal library, or alternate shell. |
| Icons | [Lucide React](https://lucide.dev/guide/packages/lucide-react) `lucide-react@1.83.0`: a small set of explicitly imported SVGs (Phone, TriangleAlert, Check, ChevronDown), sized consistently, hidden from assistive tech when paired with text. Published React peers include 18 and 19; do not install unneeded icon sets. |
| Hindi glyphs | [Fontsource](https://fontsource.org/docs/getting-started/install) `@fontsource/noto-sans-devanagari@5.3.0` (OFL-1.1, no framework peer). Import `devanagari-400.css` once in the shared frontend entry using [Next.js package CSS support](https://nextjs.org/docs/app/getting-started/css); local WOFF2, no external font service or key at build/runtime. System Latin keeps payload small. |
| Motion and data | CSS + [`prefers-reduced-motion`](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion), no motion package. Use labelled values/lists, not charts for single check-in values or mocked trends. |

#4 verified package metadata and published files. #5 pinned both packages against the integrated #2 lockfile and verified the production build and local Hindi font loading; see the [shell checkpoint](03-dashboard-scenarios.md#5-shell-checkpoint).

## Design rationale

Impeccable Operate: the operator’s first decision wins the first work area; the signature is the jump from follow-up reason to saved evidence, not ornamental motion. UI/UX Pro Max returned a minimal, high-contrast dashboard style alongside an off-task sales funnel; keep the former and drop the latter. Its focus and reduced-motion guidance informed the unfixed masthead, stable focus, and minimal transitions. Ponytail keeps the surface a single workspace with native primitives and no speculative chart, role switcher, or client-side rule evaluator. The rendered shell and saved follow-up-to-evidence interaction are in the Plan 3 draft for coordinator review; see the [runtime checkpoint](03-dashboard-scenarios.md#follow-up-and-replay-checkpoint).
