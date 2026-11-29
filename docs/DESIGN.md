# Ovoz frontend design

Current direction for PR #34, 2026-11-30. [Product](product.md) owns behavior; [tracker](tracker.md) owns verification. The initial dashboard checkpoint is preserved in [Plan 3](plans/03-dashboard-design.md).

## Visual structure

The user selected [Potpie](https://potpie.ai/) as reference, including its linework and background. Ovoz uses a 1200px outer frame with continuous vertical rails, a 1088px content width, warm white surfaces, pale ruled/perspective lines behind the homepage hero, and thin green borders. The framed sample has registration marks and three lanes: conversation, saved facts, follow-up task. Decorative lines never sit over data panels.

| Token | Value / use |
| --- | --- |
| Ground | `#fbfaf6` |
| Ink | `#002f2c` |
| Muted text | `#506962` |
| Rules | `#d5dfd8` |
| Primary action | Lime `#b8e544`, dark green text |
| Type | Local Manrope; local Noto script fonts for Hindi, Telugu and Kannada examples |

## Homepage

Address an adult child worried about a parent who says “I am fine.” The English hook leads; the subhead describes a check-in in a familiar local language, reported doses/readings and follow-up. The sample has keyboard-operable Hindi/Telugu/Kannada language preview controls, while its primary action explicitly opens the working Hindi prototype. Telugu/Kannada text is illustrative and does not imply runtime support. It does not claim to track clinic appointments. Keep the fictional sample, concrete differentiation, scenario entry, user-supplied team and clinician boundary in that order. The boundary is a calm, left-aligned split panel: Ovoz records self-reports; clinicians make diagnosis/prescription decisions. Devansh’s role is written in full as Forward Deployed Engineer @ eigi.ai.

## Workspace and guide

Use compact scenario controls above two columns of actual saved follow-up and record data. The real-call guide is a visible lime action in the top toolbar. Telegram has a top anchor and an action beside the selected record. Native history, transcript disclosure, status labels and evidence links remain functional. The guide carries operator steps and the original historical Telegram receipt.

## Responsive and interaction rules

Stack the sample lanes and workspace below their desktop breakpoints. Preserve 44px controls, visible keyboard focus, semantic headings and a skip link. All essential content is visible without animation; a short preview reveal runs only when reduced motion is not requested. Keep backgrounds still. Samples and actual provider actions retain their distinct labels and gates.

Screenshot provenance: committed evidence is captured in Chrome from the production build using fictional sample records. The Telegram receipt is the user-supplied unmodified image. The background/connector geometry is authored SVG; no stock or generated clinical imagery is used.
