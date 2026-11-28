# Shared backend · persistent records

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#6 · Durable check-ins and events.** Requires #2. Both the scripted adapter and the handset adapter will submit observations to this backend. Use the [TRD data and HTTP contracts](../TRD.md). Own schema initialization, validated writes, ordered reads and transactional idempotency. Dialogue transitions belong to [#7–8](02b-dialogue.md), derived actions and jobs to [#9–10](02c-routing-jobs.md).

Define validated request/response models and persist at least:

- Patient and named recipient relationships with consent state, script version, timezone, and routine times.
- Prescribed medicine descriptions and due dose opportunities. Count due opportunities, not all prescription rows.
- Check-in local date, mode, lifecycle, attempts, timestamps, and partial/completed outcome.
- Append-only events with stable source/event IDs, speaker, ordering, and correction references.
- Dose taken/missed/unclear status and missed reason; reading candidate, confirmed/unmeasured/unclear state, unit, components, and provenance.
- Reported symptoms, mood, derived severity and rule reasons.
- ASHA follow-up tasks, doctor incident and acknowledgement/resolution events, recipient actions with delivery status, persisted due work and deduplication keys.

Keep unknown values explicit and exclude unconfirmed numeric readings from threshold evaluation. Preserve the original observation when a correction supersedes it. A reported red symptom is actionable without a reading. Avoid storing raw audio by default.

Across #6–10 the API must support create/start check-in, append validated event, read a check-in with ordered events/actions, acknowledge an incident, and complete an ASHA task. Require a stable idempotency key for creation and event submission; scope keys to the correct entity. Return a clear conflict for incompatible reuse instead of overwriting records. Use parameterized SQL and transactions for result/action creation.

**Proof.** Create a check-in and append an event twice using the same keys. Read one record and one ordered event after reopening the database. Reuse a key with conflicting input and observe a conflict with the original preserved. Distinguish a new synthetic run from a repeated request and a scheduled patient/local-date check-in.
