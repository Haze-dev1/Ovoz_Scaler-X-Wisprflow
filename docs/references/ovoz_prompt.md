# Build Ovoz: Hindi voice check-ins for elderly patients

Kamla Devi, 67, can't read her tablet strips, and her son only ever hears "sab theek hai." Build a prototype that phones her each morning in Hindi, logs her doses and readings, and alerts the right person when something is wrong. It never diagnoses or changes a dose.

## How to work
- Use /ponytail:ponytail: the smallest code that fully works.
- Run /grill-me on any ambiguous point in this spec before coding it. Otherwise keep going.
- Track progress in TASKS.md; ask me only for keys, KYC, or before messaging real contacts.

## 1. Users
- **Kamla (patient):** Sitapur, UP. Keypad phone, poor memory, hard of hearing. Speaks slow Awadhi-accented Hindi with long pauses and English health words ("sugar", "BP", "tablet").
- **People told:** son Rakesh in Bengaluru (WhatsApp), ASHA worker Sunita (visit list), Dr. Sharma at the PHC (red flags only).

## 2. Voice flow
Daily 9:00 AM calls or "Call now", caller ID "Sharma Clinic", under 3 minutes.

1. **Greeting.** Ovoz: "Namaste, main Sharma Clinic se Ovoz bol rahi hoon, ek AI sahayak. Kya aap Kamla ji hain?"
2. **Consent (first call only).** Ovoz: "Main roz dawai ke baare mein poochungi aur Rakesh ji aur Sunita didi ko bataungi. Theek hai?" No → end, mark opted out.
3. **Doses, by look and routine.** Ovoz: "Aaj subah chai ke baad choti gulabi goli li?" Kamla: "Haan, le li." Screen: Amlodipine ✓.
4. **Missed dose.** Kamla: "Peeli wali nahi li." Ovoz: "Koi baat nahi. Kya hua tha: bhool gayi, goli khatam ho gayi, ya taklif hoti hai?" Kamla: "Khatam ho gayi." Ovoz tags the reason (forgot/ran_out/side_effect/cost/felt_not_needed) and says "Main Sunita didi ko bata deti hoon." Screen: Glimepiride ✗, ran_out, Warning.
5. **Reading.** Ovoz: "Aaj sugar naapa? Kitna aaya?" Kamla: "Doso das." Ovoz: "Do sau das, sahi suna?" Screen: sugar 210.
6. **Symptoms and mood.** Ovoz: "Chakkar, seene mein dard, saans phoolna, pairon mein soojan?" Kamla: "Thoda chakkar." Then: "Aaj mann kaisa hai?"
7. **Close.** Ovoz: "Shukriya Kamla ji. Kal chai ke baad phir baat karenge." Forgot → reminder call at that time tomorrow.

Rakesh then gets: "Maa ne aaj 3 mein se 2 goliyan li. Peeli goli khatam hai. Sugar 210, thoda chakkar."

**Red flag at any step.** Kamla: "Seene mein dard ho raha hai." Ovoz says "Main abhi Dr. Sharma se jod rahi hoon. Dard badhe toh turant 108 pe call karein," and transfers her live to the doctor. Unanswered → an alert call he confirms by saying "theek hai". No confirmation in 15 minutes goes to Sunita, then Rakesh.

## 3. When things go wrong
- **Noise or silence:** repeat shorter and slower. Second failure: "Haan ya na boliye." Third: "Koi baat nahi, Sunita didi aapse mil lengi," log the field unclear, move on.
- **Misheard numbers:** below 0.8 confidence or impossible ("BP 14"): confirm, never guess: "Ek sau chalis ya chaudah?"
- **Accent and mixed language:** accept Hindi, Awadhi and English in one sentence. Map synonyms (goli/tablet/dawai, sugar/madhumeh, BP/dabaav) and mixed numbers ("ek sau assi by nabbe" = 180/90). Reply in simple Hindi.
- **Busy, no answer, or someone else picks up:** callback in 30 minutes, max twice; three misses alert Rakesh and Sunita.
- **Medical questions** ("goli band kar doon?"): "Yeh Dr. Sharma batayenge, main unhe bata deti hoon."

## 4. Build details
- **Pipeline:** Pipecat (Python) + FastAPI. Plivo telephony, Sarvam Saarika STT, Sarvam Bulbul TTS (Hindi female, pace 0.9), Claude Opus 5.5 (`claude-opus-5-5`, low effort). Silero VAD with Smart Turn tuned for long pauses, RNNoise, barge-in on.
- **Conversation:** Pipecat Flows, one node per step; `red_flag` in every node triggers Plivo's transfer.
- **After the call:** Claude structured output writes the record to Supabase. Escalation is plain Python, not LLM judgment. APScheduler schedules calls. WhatsApp via Twilio sandbox.
- **Languages:** Hindi only; each language gets `scripts/<lang>.json`, a Flows config and a voice.
- **Seed medicines:** Metformin 500 mg "safed lambi goli" (after breakfast, dinner); Amlodipine 5 mg "choti gulabi goli" (after tea); Glimepiride 1 mg "peeli goli" (before breakfast).
- **Escalation:** Red flag (doctor): chest pain, breathlessness, fainting, stroke signs, BP ≥180/120, sugar <70 or >400. Warning (Sunita's list): any missed dose, side effect, BP 160–179/100–119, sugar 250–400, no reading two days running, any unclear field.
- **Dashboard:** Next.js + Supabase realtime: "Call now", test buttons (Normal, Ran out, Chest pain + BP 190/110), live transcript, panels for Family WhatsApp, ASHA list and Doctor alert, and a demo toggle (15 minutes → 60 seconds). No gradients or emoji.

## Done when
A real Plivo call completes all 7 steps in Hindi, and each test button produces the correct record and alerts the right person within a minute. End with three headings: Blocked on me, Changed, Found. Mark anything unverified.
