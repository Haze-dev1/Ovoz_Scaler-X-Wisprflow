# Shared backend · routing and durable deadlines

Follow the [shared implementation instructions](README.md). Issues #9 and #10 share [draft PR #21](https://github.com/Haze-dev1/Ovoz_Scaler-X-Wisprflow/pull/21) and use the merged records and dialogue contracts at `a0d182dd8ea0b3b42cf58dc7e154b94c0f60d8d2`.

**#9 · Immediate routing.** Requires #6 and #7. Implement the [synthetic policy](../product.md#routing-contract-for-synthetic-tests) in Python. Persist event, rule reasons and resulting recipient actions atomically. Red interrupts immediately even without a reading. Preserve the incident through disconnect, repeated triggers and final reconciliation. Build family summaries from actual due doses and confirmed facts.

**#10 · Jobs and acknowledgement.** Requires #6 and #9. Use one durable worker, a transactional claim and an injected clock. Schedule at 09:00 Asia/Kolkata, one scheduled check-in per local date, one active attempt, initial plus two retries at 30-minute intervals. Merge coincident next-day jobs. Cancel pending attempts on completion or withdrawal. Persist an incident-specific 15-minute deadline (60 seconds in labeled demo mode). On expiry enqueue Sunita then Rakesh. An explicit acknowledgement that wins the race cancels unsent fallback actions.

**Proof by issue.** Run routing cases in #9 and clock/restart cases in #10. Use persisted events to verify one incident and one action per recipient/purpose.

Run the pure boundary matrix and integrated backend checks from the repository root: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:backend python3 -m unittest -v test_records test_dialogue test_routing_jobs backend.tests.test_routing`. The suite uses temporary SQLite files and injected clocks; HTTP regressions use a local Uvicorn child with its automatic worker disabled.

| Case | Expected result |
| --- | --- |
| BP 179/119, 180/80, 120/120, 190/110 | Warning, red, red, red respectively |
| BP 159/99, 160/80, 120/100 | No BP rule, warning, warning |
| Glucose 69, 70, 249, 250, 400, 401 | Red, no glucose rule, no glucose rule, warning, warning, red |
| Unconfirmed 401 | Clarification/uncertainty handling; no confirmed-reading red rule |
| Chest pain during greeting or dose step | One immediate red incident before call completion |
| `BP 14`, then corrected reading | No guessed expansion; final value requires confirmation |
| Morning call with future dinner dose | Future dose excluded from missed counts |
| Two consecutive local dates without a confirmed reading | Warning after second date, not after two attempts in one day |
| Duplicate creation/event/acknowledgement | Same record/action, no duplicate side effect |
| Timeout racing acknowledgement | Consistent incident state; no unsent escalation after acknowledgement wins |
| Restart after second failed attempt | Only the remaining retry is available |
| Wrong person/refusal/withdrawal/disconnect | Correct outcome, no disclosure, no reassuring normal result |

## Integration acceptance cases

Use a temporary SQLite database, an injected clock, and simulated actions only. For the races, force both transaction orderings on separate connections with barriers rather than sleeps; assert committed state through a fresh connection, including action counts and stable keys. For restart cases reopen the same file with a new worker and clock, without reseeding or resetting counters.

| Issue | Setup and ordering | Persisted result to assert |
| --- | --- | --- |
| #9 | Submit each explicit red report during greeting or a dose step, without readings. Replay the same event, submit a second red reason, disconnect, then reconcile twice. | Incident and doctor action exist before completion; one incident and one doctor action throughout. Updated evidence does not erase the first trigger; incomplete outcome stays distinct from red severity. |
| #9 | With identity and consent established, report chest pain in the dose step; submit BP 190/110 while interrupted, then affirm its read-back. Try the same BP path before identity or consent. | One incident and doctor action already exist before the BP. The candidate alone changes no reason; explicit confirmation adds `bp_red` and its event to the same incident, deadline and action. Routine never resumes. Late BP before either gate is rejected. |
| #9 | Force a write failure after accepting a red event but before its doctor action is saved; then retry the event. | Before retry, no event, incident, or action from that transaction is visible. After retry all three exist exactly once. |
| #9 | Submit candidate glucose 401, then correct it to a non-red value and confirm; separately confirm a red value. Submit `BP 14` and a corrected BP candidate before explicit confirmation. | No threshold action from any candidate; only the explicitly confirmed values are evaluated. Correction history remains intact. |
| #9 | Fail twice on one local date without a confirmed reading; repeat on the next date. Run the morning fixture with a future dinner dose. | Missing-reading warning starts only on the second consecutive date. Dinner contributes neither a due opportunity nor a missed dose. Wrong-person/refused paths disclose nothing and emit no family health summary. |
| #10 | Run scheduling just before and at 09:00 Asia/Kolkata with concurrent schedule/claim requests; add a coincident next-day reminder and a manual request while the attempt is active. | One scheduled check-in per patient/local date, one merged reminder, and no second active attempt. |
| #10 | Fail initial attempt and first retry; restart before the second retry is due, then advance to its deadline across midnight. Replay the failure after the third attempt. | Nothing runs early; the single remaining attempt keeps its stable ID and 30-minute due time across midnight. No fourth attempt; one operational follow-up per recipient, not a red incident. |
| #10 | Kill the worker after claiming a due attempt but before dispatch; restart before and at claim expiry. Separately restart after persisting the simulated attempt outcome. | No double claim while the lease is valid. Expired work is recoverable under the same attempt ID; committed simulated outcomes are not dispatched again. |
| #10 | Complete or withdraw while a retry is pending; also race cancellation against claim before dispatch, then restart and cross the due time. | Completion cancels remaining retries; withdrawal/refusal also blocks new scheduled work. Cancellation that wins prevents dispatch, including claimed-but-unsent work; attempted work remains auditable. |
| #10 | Restart with an unacknowledged incident at one clock tick before the stored 15-minute deadline; repeat using labelled 60-second demo time. Advance to the exact deadline and run expiry twice. | No early fallback and no deadline reset. At expiry enqueue Sunita then Rakesh once for that incident under stable action keys. |
| #10 | Commit acknowledgement first; then run expiry twice and replay acknowledgement. | One explicit acknowledgement with its original actor/time; no fallback dispatch; incident is not implicitly resolved. |
| #10 | Commit timeout first, then acknowledge before dispatch. Repeat with Sunita already attempted (including failed or delivered), Rakesh still unsent, and restart after acknowledgement. | Unsent actions are cancelled and never dispatched after acknowledgement. Sunita's attempted outcome survives; no duplicate fallback or acknowledgement, no implicit resolution. |
