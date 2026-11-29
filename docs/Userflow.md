---
project: Ovoz
doc: userflow
updated: 2026-11-28
---
# Ovoz user flows

Status: planned. IDs below connect implementation plans to product requirements. All demo participants and contacts are synthetic. [Product](product.md) defines the scope; [source review](references/README.md) records assumptions.

## UF1: Key-free judge entry

Plan 1 implements steps 1–2 and the backend retry state. The scenario and history steps are planned.

**Entry point:** A judge clones the public repository and runs `docker compose up --build`.

1. Compose starts the backend and dashboard with local storage and no required environment file.
2. The judge opens `http://localhost:3000` and sees Ovoz, Kamla's synthetic profile, integration status, and a clear Demo label.
3. Normal, Ran out, and Chest pain + BP 190/110 buttons launch distinct synthetic check-ins. Disable repeat submission while creation is pending and use server-side idempotency.
4. The transcript advances through the same dialogue transitions used by live mode. The structured record and recipient panels reflect saved server events.
5. Reloading the screen restores the record. Starting a new scenario keeps prior sessions separate. Any reset is explicitly limited to synthetic demo data.

**Success state:** A judge understands the product and can complete all three scenarios without configuration.

**Errors:** Backend unavailable produces a visible retry state. Missing provider credentials affect live controls only. Scenario failure shows partial progress and an error rather than a fabricated success.

## UF2: Patient check-in

**Entry point:** A due daily call, operator Call now, or synthetic scenario.

1. Say `Namaste, main Sharma Clinic se Ovoz bol rahi hoon, ek AI sahayak. Kya aap Kamla ji hain?` Caller-ID display is a live-provider capability to verify, not a guaranteed clinic label.
2. Verify identity. A wrong person gets a neutral callback message, no medicine names or health questions.
3. On first consent ask permission for daily medicine questions and sharing with Rakesh and Sunita, including doctor escalation when needed. Record the answer and script version. Refusal ends the call and opts the patient out. Later calls skip repeat consent while keeping withdrawal possible.
4. Ask about each due prescribed dose by appearance and routine: `Aaj subah chai ke baad choti gulabi goli li?` A positive answer marks that dose taken. Future dinner doses are excluded from the morning denominator.
5. For a missed dose ask why without blame. Map the answer to forgot, ran_out, side_effect, cost, felt_not_needed, or unknown. A run-out response creates ASHA follow-up. A forgotten dose can create a next-day routine reminder; give no catch-up instruction.
6. Ask whether sugar and BP were measured. Read every captured number back and ask for confirmation. `Doso das` becomes a candidate 210, then `Do sau das, sahi suna?` Only agreement makes it confirmed. Record units and measurement context if known; do not invent fasting status.
7. Ask about dizziness, chest pain, breathlessness, swelling, and mood in short Hindi turns. Any reported red flag diverts immediately to UF5.
8. Close warmly, persist completion, and run normal/warning follow-up. Example: `Shukriya Kamla ji. Kal chai ke baad phir baat karenge.`

**Success state:** A complete self-reported check-in with confirmed or explicitly missing fields, plus traceable recipient actions.

**Errors:** A medical question gets `Yeh Dr. Sharma batayenge, main unhe bata deti hoon.` Record a human follow-up request. A disconnect saves partial answers, marks incomplete, and continues through the remaining retry budget in UF6.

## UF3: Confirmation and unclear answers

**Entry point:** Silence, noise, low confidence, ambiguous number, or patient correction at any dialogue step.

1. Repeat the question shorter and slower. Allow the long pauses expected from Kamla.
2. After a second recognition failure ask a simpler question. Use yes/no only where it preserves the question's meaning.
3. After the third failed attempt save the field as unclear and move on: `Koi baat nahi, Sunita didi aapse mil lengi.` Create warning follow-up.
4. A model/STT confidence below 0.8 triggers clarification when that confidence is available. If the provider exposes no calibrated confidence, use explicit confirmation for every number anyway.
5. `BP 14` stays unconfirmed. Ask whether the patient meant fourteen or one hundred forty, then request both BP components. Never silently expand it.
6. A corrected 120 to 210 supersedes the candidate value, preserves the correction event, and requires fresh confirmation.
7. `Nahi naapa` is unmeasured, not zero. Check consecutive Asia/Kolkata dates to determine the two-day missing-reading warning.

**Success state:** The saved result matches what the patient confirmed, with uncertainty visible.

**Errors:** Never turn silence into taken, no symptom, consent, or normal. Reported red symptoms bypass remaining clarification attempts and enter UF5.

## UF4: Results and follow-up

**Entry point:** A completed check-in, partial record needing attention, or new warning event.

1. The backend evaluates deterministic rules using confirmed readings and explicit symptom reports.
2. Produce a factual family summary. Include due-dose counts, missed reasons, confirmed values, and uncertainty. Do not include advice or infer that the patient is well.
3. A warning creates or updates Sunita's task with patient, reason, event time, priority, and source check-in. A red incident remains visibly higher priority.
4. Sunita opens the task, reviews the reason and context, records a short follow-up note, and marks it completed when she has acted. Completion is auditable and does not rewrite the original report.
5. The doctor panel shows red incidents with evidence, transfer status, acknowledgement state, and elapsed time. Authorized acknowledgement records actor and timestamp. Resolution is a separate human action.
6. Demo mode displays family-summary previews and simulated calls. Optional Telegram delivery to the user is implemented in PR #32: after an authorized role-play call is saved, the operator chooses Send summary to Telegram in `/live`. Repeated clicks do not resend; WhatsApp is deferred. Live mode reports actual provider attempt/delivery/failure state. A failure remains visible for operator follow-up.

**Success state:** Every action has the correct recipient, reason, provenance, and status; the care team can see unresolved work.

**Errors:** Duplicate events update the existing action. Family delivery failure does not erase ASHA or doctor actions. Refresh and restart retain task state.

## UF5: Red-flag interruption and handoff

**Entry point:** A reported red symptom at any synthetic step or a confirmed reading matching a red rule in [product](product.md#routing-contract-for-synthetic-tests). In live mode, red routing starts only after identity is verified and consent is granted; earlier live reports do not route pending the policy decision.

1. Interrupt routine questions immediately. Persist one incident and emit a doctor action before the call ends.
2. Explain simply that Ovoz is contacting the doctor. The old prompt includes an emergency-number line; verify the approved wording and locality before live use. The no-key demo can show a clearly scripted handoff without providing individualized medical advice.
3. Attempt a live transfer only in authorized live mode. In demo mode, display the simulated transfer result.
4. If transfer fails or is unanswered, retain the incident and attempt the configured doctor alert. Do not equate an answered phone with a human acknowledgement.
5. Capture an explicit doctor acknowledgement, such as the scripted `theek hai` on the correct incident, or the dashboard action. Record actor, method, time, and incident ID.
6. Start the 15-minute deadline at incident creation. Accelerated demo mode uses 60 seconds and labels the changed clock.
7. At the deadline, if still unacknowledged, create Sunita's and then Rakesh's actions in that order. This same-deadline fallback is a documented prototype assumption; there is no invented second timeout.
8. Acknowledgement cancels unsent timeout actions. Existing sent or failed actions remain in the audit trail. Acknowledgement does not automatically resolve the incident.

In the synthetic demo, an identified consenting participant may volunteer a full BP pair after interruption. Ovoz reads it back without resuming routine questions. Only explicit confirmation adds numeric evidence to the same incident; it does not create a second handoff.

**Success state:** The red event has visible, durable handoff and acknowledgement evidence, or an unresolved status with the fallback actions.

**Errors:** Hangup, duplicate webhooks, worker restart, and transfer failure must not drop the incident or resend duplicate alerts. No unverified model interpretation may downgrade a reported red flag.

## UF6: Scheduling, retries, and opt-out

**Entry point:** A patient due at 09:00 Asia/Kolkata, a callback, or consent withdrawal.

1. Create one scheduled check-in per patient and local date with a unique idempotency key.
2. Skip opted-out patients and avoid starting a second call while one is active. Manual calls use the same active-call guard; repeated button requests reuse the same creation key.
3. Busy, no answer, wrong person, or incomplete disconnect schedules a callback 30 minutes later within the same three-attempt budget. If a red incident already interrupted the call, preserve the incident and follow UF5 instead of reopening routine questions.
4. After the initial attempt plus at most two retries, mark contact unsuccessful and notify Rakesh and Sunita. This is an operational follow-up, not a clinical red flag.
5. A completed call cancels remaining retries. A next-day routine reminder joins the next day's scheduled check-in when times coincide.
6. Refusal or later withdrawal cancels unsent scheduled calls and retries. Preserve the minimum consent/outcome record, with no family health summary from a refused conversation.
7. Restart reloads pending work from storage. A worker must claim a due attempt once, rather than making duplicate calls after restart.

**Success state:** Every daily job has a traceable outcome and bounded retries; opted-out patients receive no more calls.

**Errors:** Use timezone-aware timestamps, persisted deadlines, and stable attempt IDs. Do not let a retry budget reset on process restart or midnight.

## UF7: Optional live test

**Entry point:** An operator explicitly enables live mode after configuring provider access and authorizing the intended test recipients.

1. Show backend readiness for telephony, speech, dialogue, storage, and messaging. Missing keys appear as `key not set` without disabling demos.
2. Verify actual provider APIs, model availability, KYC, reachable callback URLs, and the caller ID on the test handset. Keep the daily scheduler off until test authorization covers it.
3. Place one call to the allowlisted consenting teammate. Follow UF2 and UF3 through Eigi and Ovoz’s shared application dialogue.
4. Persist provider IDs and authenticated events. Stream red reports through UF5 immediately, then reconcile partial/final results without duplicate actions.
5. Use the same rule evaluator and action records as synthetic mode. If the Telegram prototype recipient has not been configured and authorized, keep messages simulated and label them separately from the live call.
6. Record which capabilities were actually observed: audio, number correction, completion, transfer, acknowledgement, and message delivery. Return to demo mode safely.

**Success state:** One real seven-step Hindi call creates the matching record; any untested handoff or message capability remains explicitly unverified.

**Errors:** Provider outage, missing keys, unavailable model, denied microphone if a browser test is added, or failed callback configuration never prevents key-free startup. Preserve partial records and show an actionable integration error without exposing secrets.

## Hackathon recording entry flow

The browser is for the care team, judges and the role-playing operator. Start at the homepage, open Demo workspace and replay Normal, Ran out, then Chest pain + BP 190/110. Scenario descriptions explain expected outcomes; the saved record remains the source of actual state. The Demo guide at `/instructions` explains which follow-up actions to show and provides optional Hindi role-play replies. Existing tasks and incidents remain visible across runs.

Optional live review is separate at `/live`, after operator dispatch and post-call reconciliation. The live guide uses four doses, unlike the three morning sample doses. It does not ask Kamla to read, type or operate a screen. Telegram is sent explicitly after loading the saved live call; doctor transfer is deferred.

### Show Telegram without live-call details

Run a sample scenario and wait for it to finish. If optional sample Telegram sending is configured, choose **Send sample to Telegram** in the care-team workspace, then switch to the configured bot chat to show receipt. No operator token or attempt ID is required for this sample action. Repeated clicks/reloads return the same send result. A new finished sample is needed for a new send, subject to the shared budget. With no configuration, show the historical screenshot under Demo guide → Telegram delivery instead. It does not assert a current-run delivery.
