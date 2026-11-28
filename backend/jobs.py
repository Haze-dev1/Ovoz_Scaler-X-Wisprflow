"""One SQLite-backed synthetic worker. No provider dispatch is installed."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException

import follow_up
import records
from record_models import AppendEvent, AttemptStarted, CallOutcome, Consent, CreateCheckIn, CreatedCheckIn, Dose, SavedEvent

LEASE = timedelta(seconds=30)
RETRY = timedelta(minutes=30)
DAILY = time(9)
SCHEDULE_PREFIX = 'worker/'
RETRY_OUTCOMES = ('busy', 'no_answer', 'wrong_person', 'disconnected', 'failed')


def queue_call(db, attempt_id):
    attempt = db.execute('SELECT * FROM attempts WHERE id = ?', (attempt_id,)).fetchone()
    if attempt['started_at'] is None and attempt['ended_at'] is None:
        follow_up.enqueue(db, 'call', f'call:{attempt_id}', attempt['check_in_id'], attempt['due_at'],
                          attempt_id=attempt_id)


def register_scheduled(db, call: CreatedCheckIn, now: datetime) -> None:
    patient = records.patient_row(db, call.patient_id)
    if (patient['consent_state'] == 'granted'
            and call.local_date >= now.astimezone(ZoneInfo(patient['timezone'])).date()):
        queue_call(db, call.initial_attempt_id)


def schedule(db, patient, day: date, now: datetime, *, reminder: bool = False):
    routine = time.fromisoformat(patient['routine_time']) if reminder else DAILY
    daily = routine == DAILY
    key = f'{SCHEDULE_PREFIX}{"daily" if daily else "reminder"}/{day}'
    if daily:
        existing = db.execute('''SELECT a.id FROM check_ins c JOIN attempts a ON a.check_in_id = c.id AND a.number = 1
            WHERE c.patient_id = ? AND c.local_date = ? AND c.origin = 'scheduled' AND c.mode = 'demo' ''',
            (patient['id'], day.isoformat())).fetchone()
        if existing is not None:
            queue_call(db, existing['id'])
            return
    call = records.create_check_in(db, key, CreateCheckIn(patient_id=patient['id'], local_date=day,
        origin='scheduled' if daily else 'manual'), now,
        scheduled_for=datetime.combine(day, routine, tzinfo=ZoneInfo(patient['timezone'])))
    queue_call(db, call.initial_attempt_id)


def cancel_calls(db, check_in_id):
    db.execute('''UPDATE due_jobs SET state = 'cancelled', lease_until = NULL, outcome = 'superseded'
        WHERE check_in_id = ? AND kind = 'call' AND state IN ('pending', 'claimed')''', (check_in_id,))


def cancel_patient(db, patient_id, now):
    db.execute('''UPDATE due_jobs SET state = 'cancelled', lease_until = NULL, outcome = 'opted_out'
        WHERE state IN ('pending', 'claimed') AND kind IN ('call', 'deadline') AND check_in_id IN
        (SELECT id FROM check_ins WHERE patient_id = ? AND mode = 'demo')''', (patient_id,))
    follow_up.cancel_unsent(db, records.utc_text(now), patient_id=patient_id)


def after_outcome(db, check_in, consent, attempt_id, outcome, now):
    if outcome in ('completed', 'refused') or check_in['severity'] == 'red':
        cancel_calls(db, check_in['id'])
    if outcome not in RETRY_OUTCOMES or check_in['severity'] == 'red' or consent in follow_up.OPTED_OUT:
        return
    attempt = db.execute('SELECT number FROM attempts WHERE id = ?', (attempt_id,)).fetchone()
    number = attempt['number']
    if number < 3:
        new_id = uuid4().hex
        db.execute('''INSERT INTO attempts (id, check_in_id, patient_id, number, due_at)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(check_in_id, number) DO NOTHING''',
            (new_id, check_in['id'], check_in['patient_id'], number + 1, records.utc_text(now + RETRY)))
        successor = db.execute('SELECT id FROM attempts WHERE check_in_id = ? AND number = ?',
                               (check_in['id'], number + 1)).fetchone()
        queue_call(db, successor['id'])
    elif consent == 'granted':
        for role in ('family', 'asha'):
            follow_up.enqueue_action(db, check_in, role, 'contact_unsuccessful', records.utc_text(now),
                                     payload={'attempts': number, 'outcome': outcome})


def on_events(db: sqlite3.Connection, check_in_id: str, events: tuple[SavedEvent, ...], *, accelerated: bool) -> bool:
    if not events:
        return False
    red = follow_up.route_events(db, check_in_id, events, accelerated=accelerated)
    check_in = records.check_in_row(db, check_in_id)
    patient = records.patient_row(db, check_in['patient_id'])
    consent = patient['consent_state']
    now = events[-1].recorded_at
    if consent in follow_up.OPTED_OUT and any(isinstance(event.payload, Consent) for event in events):
        cancel_patient(db, patient['id'], now)
    if red:
        cancel_calls(db, check_in_id)
    for event in events:
        payload = event.payload
        if isinstance(payload, AttemptStarted):
            attempt = db.execute('SELECT due_at FROM attempts WHERE id = ?', (event.attempt_id,)).fetchone()
            job = db.execute("SELECT state FROM due_jobs WHERE job_key = ?", (f'call:{event.attempt_id}',)).fetchone()
            if consent in follow_up.OPTED_OUT or check_in['severity'] == 'red' or (job and job['state'] == 'cancelled'):
                raise HTTPException(409, 'Call is no longer eligible to start')
            if job and attempt['due_at'] > records.utc_text(now):
                raise HTTPException(409, 'Call attempt is not due yet')
            db.execute('''UPDATE due_jobs SET state = 'completed', lease_until = NULL, outcome = 'started_manually'
                WHERE job_key = ? AND state IN ('pending', 'claimed')''', (f'call:{event.attempt_id}',))
        elif isinstance(payload, CallOutcome):
            after_outcome(db, check_in, consent, event.attempt_id, payload.outcome, now)
        elif isinstance(payload, Dose) and payload.reason == 'forgot' and consent == 'granted' and not red and check_in['origin'] != 'scenario':
            tomorrow = now.astimezone(ZoneInfo(patient['timezone'])).date() + timedelta(days=1)
            schedule(db, patient, tomorrow, now, reminder=True)
    return red


@dataclass(frozen=True)
class Claim:
    key: str
    generation: int


class Worker:
    def __init__(self, path: Path, clock: Callable[[], datetime]):
        self.path, self.clock = path, clock

    def schedule_daily(self) -> None:
        now = self.clock()
        with records.connection(self.path, write=True) as db:
            for patient in db.execute("SELECT * FROM demo_patients WHERE synthetic = 1 AND consent_state = 'granted'"):
                local = now.astimezone(ZoneInfo(patient['timezone']))
                if local.time() >= DAILY:
                    schedule(db, patient, local.date(), now)

    def claim(self) -> Claim | None:
        now = self.clock()
        at = records.utc_text(now)
        with records.connection(self.path, write=True) as db:
            job = db.execute('''SELECT j.job_key, j.attempts FROM due_jobs j
                JOIN check_ins c ON c.id = j.check_in_id JOIN demo_patients p ON p.id = c.patient_id
                LEFT JOIN recipient_actions r ON r.action_key = j.action_key
                WHERE c.mode = 'demo' AND p.synthetic = 1 AND j.kind IN ('call', 'deadline', 'action')
                AND j.due_at <= ? AND (j.state = 'pending' OR (j.state = 'claimed' AND j.lease_until <= ?))
                AND (j.kind != 'call' OR NOT EXISTS (SELECT 1 FROM attempts a WHERE a.patient_id = p.id
                    AND a.started_at IS NOT NULL AND a.ended_at IS NULL))
                ORDER BY j.due_at, coalesce(r.sequence, 0), j.job_key LIMIT 1''', (at, at)).fetchone()
            if job is None:
                return None
            generation = job['attempts'] + 1
            db.execute('''UPDATE due_jobs SET state = 'claimed', claimed_at = ?, lease_until = ?, attempts = ?
                WHERE job_key = ?''', (at, records.utc_text(now + LEASE), generation, job['job_key']))
            return Claim(job['job_key'], generation)

    def finish(self, claim: Claim) -> bool:
        now = self.clock()
        at = records.utc_text(now)
        with records.connection(self.path, write=True) as db:
            job = db.execute('''SELECT j.* FROM due_jobs j JOIN check_ins c ON c.id = j.check_in_id
                JOIN demo_patients p ON p.id = c.patient_id WHERE j.job_key = ? AND j.state = 'claimed'
                AND j.attempts = ? AND j.lease_until > ? AND c.mode = 'demo' AND p.synthetic = 1''',
                (claim.key, claim.generation, at)).fetchone()
            if job is None:
                return False
            check_in = records.check_in_row(db, job['check_in_id'])
            consent = records.patient_row(db, check_in['patient_id'])['consent_state']
            if consent in follow_up.OPTED_OUT:
                cancel_patient(db, check_in['patient_id'], now)
                return False
            if job['kind'] == 'deadline':
                outcome = follow_up.expire_incident(db, job['incident_id'], check_in, at)
            elif job['kind'] == 'action':
                action = db.execute('''UPDATE recipient_actions SET status = 'simulated', updated_at = ?
                    WHERE action_key = ? AND mode = 'demo' AND status = 'created' RETURNING purpose''',
                    (at, job['action_key'])).fetchone()
                if action is not None and action['purpose'] == follow_up.HANDOFF:
                    db.execute("UPDATE incidents SET handoff_state = 'simulated' WHERE id = ?", (job['incident_id'],))
                outcome = 'simulated' if action is not None else 'superseded'
            else:
                outcome = self.simulate_call(db, job, check_in, now)
                if outcome == 'busy_guard':
                    db.execute("UPDATE due_jobs SET state = 'pending', lease_until = NULL WHERE job_key = ?", (claim.key,))
                    return False
            db.execute("UPDATE due_jobs SET state = 'completed', outcome = ?, lease_until = NULL WHERE job_key = ?",
                       (outcome, claim.key))
            return True

    def simulate_call(self, db, job, check_in, now):
        attempt = db.execute('SELECT * FROM attempts WHERE id = ?', (job['attempt_id'],)).fetchone()
        if attempt['started_at'] is not None or attempt['ended_at'] is not None or check_in['severity'] == 'red' or check_in['lifecycle'] == 'completed':
            return 'superseded'
        if db.execute('SELECT 1 FROM attempts WHERE patient_id = ? AND started_at IS NOT NULL AND ended_at IS NULL',
                      (check_in['patient_id'],)).fetchone() is not None:
            return 'busy_guard'
        # Autonomous demo calls have no handset; persist a simulated no-answer rather than inventing a patient response.
        for payload in ({'type': 'attempt_started'}, {'type': 'call_outcome', 'outcome': 'no_answer'}):
            event = records.append_event(db, check_in['id'], AppendEvent(source=records.WORKER_SOURCE,
                source_event_id=f'{attempt["id"]}:{payload["type"]}', speaker='system', occurred_at=now,
                attempt_id=attempt['id'], payload=payload), now)
        on_events(db, check_in['id'], (event,), accelerated=False)
        return 'simulated_no_answer'

    def tick(self) -> None:
        self.schedule_daily()
        for _ in range(32):
            claim = self.claim()
            if claim is None or not self.finish(claim):
                break
