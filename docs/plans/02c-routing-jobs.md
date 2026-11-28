# Shared backend · routing and durable deadlines

Follow the [shared implementation instructions](README.md) and take one dependency-ready issue per PR.

**#9 · Immediate routing.** Requires #6 and #7. Implement the [synthetic policy](../product.md#routing-contract-for-synthetic-tests) in Python. Persist event, rule reasons and resulting recipient actions atomically. Red interrupts immediately even without a reading. Preserve the incident through disconnect, repeated triggers and final reconciliation. Build family summaries from actual due doses and confirmed facts.

**#10 · Jobs and acknowledgement.** Requires #6 and #9. Use one durable worker, a transactional claim and an injected clock. Schedule at 09:00 Asia/Kolkata, one scheduled check-in per local date, one active attempt, initial plus two retries at 30-minute intervals. Merge coincident next-day jobs. Cancel pending attempts on completion or withdrawal. Persist an incident-specific 15-minute deadline (60 seconds in labeled demo mode). On expiry enqueue Sunita then Rakesh. An explicit acknowledgement that wins the race cancels unsent fallback actions.

**Proof by issue.** Run routing cases in #9 and clock/restart cases in #10. Use persisted events to verify one incident and one action per recipient/purpose.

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

Verify pending jobs and incident deadlines survive process restart using the same database. Test opt-out while a retry is pending and duplicate final events after an immediate red event.
