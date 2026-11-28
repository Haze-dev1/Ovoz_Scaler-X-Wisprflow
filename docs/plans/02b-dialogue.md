# Shared backend · Hindi dialogue and confirmation

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#7 · Identity, consent and seven steps.** Requires #6. Implement the [patient flow](../Userflow.md#uf2-patient-check-in) using Hindi lines in `scripts/hi.json`. Advance the same state machine from synthetic and live input. Confirm identity before health details, obtain first-call consent, collect due doses by routine and appearance, branch on a missed dose, collect readings, symptoms and mood, then close. Allow interruption at every step. Keep wrong-person and refusal paths neutral. Use an identified, consenting participant for live red-flag tests. Record pre-identity or pre-consent symptom routing as unresolved before enabling that live branch. Persist incomplete outcomes on refusal or disconnect. Test wrong-person privacy, returning consent, a missed reason, and exclusion of future dinner doses.

**#8 · Reading confirmation.** Requires #7. Store candidate, read-back, correction and explicit confirmation as ordered events. Preserve units, correction history and unmeasured versus unclear outcomes. Test 120 corrected to 210, incomplete “BP 14”, and three failed recognition attempts. Read the saved record back. Only the confirmed value is eligible for numeric rules.

## Acceptance checklist

- [x] #7: Seven steps, due-only opportunities, returning consent, neutral wrong-person/refusal, saved incomplete outcomes, and medical-question deferral.
- [x] #7: Durable withdrawal blocks new dialogue attempts.
- [ ] #7: Verify cancellation of already queued jobs in [#10](02c-routing-jobs.md) before closing #7.
- [x] #7: Early synthetic red pauses routine without dispatch; pre-identity and pre-consent live routing remains disabled. The in-transaction routing seam passes independent tests; actual evaluator and action writes belong to #9.
- [x] #8: Read back saved 120 → 210 history after restart, require fresh explicit confirmation, and preserve incomplete BP, unmeasured readings, and three-failure outcomes.
