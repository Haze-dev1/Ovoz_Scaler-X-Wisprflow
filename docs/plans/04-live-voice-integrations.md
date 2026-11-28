# Live voice · provider boundary and handset call

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#13 · Provider boundary.** Requires #3 and #6. Verify the current official provider contracts, account access and compatible package versions. Record the selected Plivo media format, public callback URL/signature semantics, Sarvam speech services and configurable conversation model. Keep keys server-side, live scheduling off by default and destinations allowlisted. Test invalid signatures, replay, out-of-order callbacks, missing keys and an unauthorized destination using fixtures. Never retry an ambiguous dial request before reconciling its provider ID.

**#14 · Seven-step handset call.** Requires #13, #8 and #9. Wire authenticated Plivo media through Pipecat to Hindi STT/TTS and the shared dialogue. Handle long pauses, barge-in and mixed-language numbers. The model proposes observations. The backend confirms numbers, records partial progress and routes reported red symptoms immediately. Reconcile final output against existing confirmed events. Keep recording off by default.

**Live acceptance.** With credentials and explicit recipient authorization, complete a seven-step Hindi call on a handset. Check the displayed caller ID, spoken correction and confirmed fields against the saved record. Open it in the same dashboard once #11 lands. Record redacted evidence. Exercise noisy audio and disconnect separately. Missing credentials leave handset evidence pending while fixture and key-free checks proceed.

[Transfer, hosted storage and WhatsApp](04b-live-follow-up.md) each have a separate issue and acceptance check.
