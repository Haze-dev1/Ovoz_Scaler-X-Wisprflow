# Dashboard · saved records and scenario replay

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#4 · Design.** After planning integration, establish the [TRD design requirements](../TRD.md#ui-design-and-library-requirements) using both repo design skills. Record hierarchy, states and responsive behavior. Sunita needs a prioritized visit and reason, Dr. Sharma needs the unresolved incident and acknowledge action, and Rakesh needs a concise factual update.

**#5 · Shell.** Requires #2 and #4. Build the responsive layout with keyboard access, visible focus, Hindi text wrapping and reduced motion. Verify empty, loading, error and narrow-screen states.

**#11 · Follow-up actions.** Requires #5, #9 and #10. Read the persisted transcript, due doses, readings, tasks and incidents through the API. Show active urgency, transfer outcome, delivery status and acknowledgement separately. Complete an ASHA task and acknowledge the correct doctor incident, then reload and verify both persisted. Display the configured mode and keep live data access restricted.

**#12 · Replay.** Requires #11 and #8. Add the three scenario controls and feed the following inputs through the shared dialogue and event handlers. Repeated clicks during a run reuse its request key. An intentional replay gets a fresh run ID. Observe saved results in the browser within one minute of event ingestion.

| Scenario | Conversation inputs | Expected result |
| --- | --- | --- |
| Normal | All three due morning doses taken; confirmed glucose 120 mg/dL and BP 130/80 mmHg; no reported symptoms | Complete record, factual family preview, no ASHA warning or doctor incident |
| Ran out | Two of three due doses taken; Glimepiride missed because ran_out; confirmed glucose 210; mild dizziness recorded | Warning with run-out reason, ASHA task, family summary; no doctor red incident from these fixture inputs |
| Chest pain + BP 190/110 | Reported chest pain interrupts collection; a separate confirmed BP event can reinforce the incident | Immediate doctor incident before normal close; transfer simulation; partial record; one incident even with both triggers |

Use distinct event IDs per run and deterministic order. Fixtures submit the same validated events to the same dialogue/rule handlers as live mode; never write final severity directly or maintain a separate mock rule evaluator. A red fixture must demonstrate interruption, not continue through a false normal closing sequence.
