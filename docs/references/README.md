# Reviewed source material

All six files originally beside the repository were reviewed. Copies here preserve the input without editing the originals.

| Source | What it contributes | Treatment in the build docs |
| --- | --- | --- |
| [Ovoz.md](Ovoz.md) | Patient problem, Kamla example, family/ASHA/doctor roles, why phone calls matter | Product narrative; omit unverified population statistics |
| [Solution overview PDF](Ovoz_%20Solution%20Overview.pdf) | Eight-page idea, broader feature list, pilot, business assumptions, pivots and risks | Text reviewed across all eight pages; future features and claims kept separate from prototype scope |
| [Voice-agent research](Ovoz%20Voice%20Agent%20Research.md) | Managed Sarvam/Bolna alternatives, caller-ID limits, confirmations, deduplication, local storage option | Reuse reliability lessons; managed hosting is an alternative to the later in-house choice |
| [Build prompt](ovoz_prompt.md) | In-house stack, seven call steps, scripts, sample medicines, escalation, demo scenarios | Main technical intent, reconciled with current no-key startup requirements |
| [Activity 2 prompt](activity2_prompt.md) | Submission version of the build prompt and its finish line | Confirms user flow and intended live-call outcome |
| [Activity 3 impact](activity3_impact.md) | Pilot targets, adherence measurement, self-report and response-capacity risks | Targets only; no measured impact or clinical validation claimed |

## Resolved differences and implementation assumptions

1. **Voice hosting.** Later build prompts select in-house Python/Pipecat, FastAPI, and Plivo. Preserve that direction. Managed Sarvam/Bolna hosting remains background research.
2. **Keys and storage.** The hackathon requires a useful main screen with no credentials. Use deterministic scenarios and local SQLite by default. Supabase and speech/telephony providers are optional live integrations. This is a new implementation assumption required by the supplied judging rules.
3. **Scope.** ASHA voice briefings, family voice-note playback, lab recalls, billing, extra languages, and public-health rollout remain future work from the overview PDF.
4. **BP ambiguity.** `BP >=180/120` is ambiguous and conflicts with the red-flag demo `190/110`. For synthetic tests, use systolic >=180 OR diastolic >=120. Warnings use systolic 160-179 OR diastolic 100-119 when no red rule matches. This is a demo policy assumption, pending clinical review before real use.
5. **Sugar boundaries.** Preserve source test values: below 70 or above 400 is red; 250 through 400 is warning. Use mg/dL explicitly. These are source-derived prototype rules, not clinical guidance.
6. **Handoff timing.** The source gives a 15-minute doctor acknowledgement timeout but no later timeout. For the demo, open one incident, attempt doctor transfer immediately, then notify Sunita and Rakesh in order at the same deadline if nobody acknowledges. Any staggered later timer requires a decision. Accelerated mode changes that deadline to 60 seconds and is visibly synthetic.
7. **Reminders.** A forgotten dose creates a next-day callback at the recorded routine time. If no time exists, use the normal 09:00 Asia/Kolkata check-in and avoid a duplicate call. Never advise a catch-up dose.
8. **Privacy and uncertainty.** Unknown is separate from no. Wrong-person answers disclose no health details. Synthetic records use no dialable real contacts. Actual caller ID, provider access/KYC, legal compliance, and clinical suitability remain unverified.
9. **Statistics and costs.** Do not copy market, epidemiology, compliance, competitor, or pricing claims into the app as verified facts. The PDF's call-cost arithmetic also needs recalculation before reuse.
10. **Model availability.** The old prompts name `claude-opus-5-5` and Sarvam models. Those are requested intent, not verified API identifiers. Plan 4 must check official documentation and account availability before choosing and pinning a working model.

The PDF was reviewed for content using text extraction. Its visual layout was not assessed because this task produces Markdown rather than a revised PDF.
