import json
import os
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import datetime, time, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from record_models import (
    AppendEvent, Attempt, AttemptStarted, CallOutcome, CheckInDetail, CheckInSummary,
    Confirmation, Consent, CreateCheckIn, CreatedCheckIn, CurrentDose, CurrentReading,
    Dose, Mode, Patient, Reading, SavedEvent,
)

SCHEMA_VERSION = 2
WORKER_SOURCE = 'routing-worker'
OnEvents = Callable[[sqlite3.Connection, str, tuple[SavedEvent, ...]], bool | None]
DEMO_PATIENT = ('kamla-devi', 'Kamla Devi', 67, 'Sitapur, Uttar Pradesh', 'Asia/Kolkata')
CHECK_IN_COLUMNS = '''c.id, c.patient_id, c.local_date, c.origin, c.scenario_run_id, c.mode,
    c.lifecycle, c.outcome, c.severity, c.rule_reasons, c.created_at, c.updated_at, c.started_at, c.ended_at'''
EVENT_COLUMNS = '''id, check_in_id, attempt_id, source, source_event_id, sequence, speaker,
    payload, occurred_at, recorded_at, corrects_event_id'''
DOSE_SCHEDULE = '''SELECT p.id, p.medicine, p.description, t.routine, t.local_time
    FROM prescriptions p JOIN dose_times t ON t.prescription_id = p.id
    WHERE p.patient_id = ? ORDER BY t.local_time, p.id'''
VISIBLE_CHECK_INS = '''FROM check_ins c JOIN demo_patients p ON p.id = c.patient_id
    WHERE c.mode = 'demo' AND p.synthetic = 1'''


@contextmanager
def connection(path: Path, *, write: bool = False, create: bool = False) -> Iterator[sqlite3.Connection]:
    storage = os.getenv('OVOZ_STORAGE', 'sqlite')
    if storage == 'supabase':
        import postgres_store
        with postgres_store.connection(write=write) as db:
            yield db
        return
    if storage != 'sqlite':
        raise sqlite3.OperationalError('Unknown storage mode')
    uri = path.resolve().as_uri() + ('?mode=rwc' if create else '?mode=rw' if write else '?mode=ro')
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys = ON')
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db


def migrate(db: sqlite3.Connection, filename: str) -> None:
    # executescript would commit the current transaction before running the migration.
    statement = ''
    for line in Path(__file__).with_name(filename).read_text().splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            db.execute(statement)
            statement = ''
    if statement.strip():
        raise RuntimeError(f'Incomplete migration: {filename}')


def seed(db: sqlite3.Connection) -> None:
    db.execute('''INSERT INTO demo_patients (id, name, age, location, timezone)
        VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING''', DEMO_PATIENT)
    patient_id = DEMO_PATIENT[0]
    db.executemany('INSERT INTO recipients VALUES (?, ?, ?)', (
        (patient_id, 'family', 'Rakesh'), (patient_id, 'asha', 'Sunita'),
        (patient_id, 'doctor', 'Dr. Sharma'),
    ))
    db.executemany('INSERT INTO prescriptions VALUES (?, ?, ?, ?)', (
        ('metformin', patient_id, 'Metformin 500 mg', 'safed lambi goli'),
        ('amlodipine', patient_id, 'Amlodipine 5 mg', 'choti gulabi goli'),
        ('glimepiride', patient_id, 'Glimepiride 1 mg', 'peeli goli'),
    ))
    db.executemany('INSERT INTO dose_times VALUES (?, ?, ?)', (
        ('glimepiride', '07:30', 'before breakfast'), ('amlodipine', '08:00', 'after tea'),
        ('metformin', '08:30', 'after breakfast'), ('metformin', '20:00', 'after dinner'),
    ))


def initialize(path: Path) -> None:
    if os.getenv('OVOZ_STORAGE', 'sqlite') == 'supabase':
        with connection(path, write=True) as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version != SCHEMA_VERSION:
                raise sqlite3.OperationalError('Hosted schema migration required')
            if not db.execute('SELECT 1 FROM demo_patients WHERE id=?', (DEMO_PATIENT[0],)).fetchone():
                seed(db)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with connection(path, write=True, create=True) as db:
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version == SCHEMA_VERSION:
            return
        if version == 0:
            migrate(db, 'records.sql')
            seed(db)
        elif version != 1:
            raise RuntimeError(f'Unsupported SQLite schema version: {version}')
        migrate(db, 'records_v2.sql')
        db.execute('PRAGMA user_version = 2')


def ready(db: sqlite3.Connection) -> bool:
    return db.execute('PRAGMA user_version').fetchone()[0] == SCHEMA_VERSION and db.execute('''
        SELECT 1 FROM demo_patients p WHERE p.id = ? AND p.synthetic = 1
        AND EXISTS (SELECT 1 FROM recipients r WHERE r.patient_id = p.id)
        AND EXISTS (SELECT 1 FROM prescriptions d WHERE d.patient_id = p.id)''',
        (DEMO_PATIENT[0],)).fetchone() is not None


def patient_row(db: sqlite3.Connection, patient_id: str, *, mode: Mode = 'demo') -> sqlite3.Row:
    row = db.execute('SELECT * FROM demo_patients WHERE id = ? AND synthetic = ?',
                     (patient_id, mode == 'demo')).fetchone()
    if row is None:
        raise HTTPException(404, 'Demo patient not found')
    return row


def read_patient(db: sqlite3.Connection, patient_id: str) -> Patient:
    row = patient_row(db, patient_id)
    return Patient(**dict(row), recipients=[dict(r) for r in db.execute(
        'SELECT role, name FROM recipients WHERE patient_id = ? ORDER BY role', (patient_id,))],
        dose_schedule=[dict(r) for r in db.execute(DOSE_SCHEDULE, (patient_id,))])

def utc_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds')

def create_check_in(db: sqlite3.Connection, key: str, request: CreateCheckIn, now: datetime,
                    *, scheduled_for: datetime | None = None) -> CreatedCheckIn:
    return _create_check_in(db, key, request, now, patient_row(db, request.patient_id),
                            mode='demo', scheduled_for=scheduled_for)


def create_manual_live_check_in(db: sqlite3.Connection, key: str, patient_id: str, now: datetime) -> CreatedCheckIn:
    # Private entry point; the live boundary authenticates and authorizes before calling it.
    patient = patient_row(db, patient_id, mode='live')
    if patient['consent_state'] in ('refused', 'withdrawn'):
        raise HTTPException(403, 'Live patient has opted out')
    local_date = now.astimezone(ZoneInfo(patient['timezone'])).date()
    request = CreateCheckIn(patient_id=patient_id, local_date=local_date, origin='manual', mode='live')
    return _create_check_in(db, key, request, now, patient, mode='live')


def _create_check_in(db: sqlite3.Connection, key: str, request: CreateCheckIn, now: datetime,
                     patient: sqlite3.Row, *, mode: Mode, scheduled_for: datetime | None = None) -> CreatedCheckIn:
    canonical = request.model_dump_json()
    prior = db.execute('''SELECT c.id, c.created_at, c.request_json, a.id AS initial_attempt_id
        FROM check_ins c JOIN attempts a ON a.check_in_id = c.id AND a.number = 1
        WHERE c.patient_id = ? AND c.idempotency_key = ? AND c.mode = ?
        ''',
        (request.patient_id, key, mode)).fetchone()
    if prior is not None:
        if prior['request_json'] != canonical:
            raise HTTPException(409, 'Creation key already used with different input')
        return CreatedCheckIn(**request.model_dump(), id=prior['id'], created_at=prior['created_at'],
                              initial_attempt_id=prior['initial_attempt_id'])
    if request.mode != mode:
        raise HTTPException(403, 'Live records are disabled')

    check_in_id, attempt_id = uuid4().hex, uuid4().hex
    created_at = utc_text(now)
    inserted = db.execute('''INSERT INTO check_ins
        (id, patient_id, local_date, origin, scenario_run_id, mode, idempotency_key, request_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING''',
        (check_in_id, request.patient_id, request.local_date.isoformat(), request.origin, request.scenario_run_id,
         request.mode, key, canonical, created_at, created_at))
    if inserted.rowcount == 0:
        raise HTTPException(409, 'Scheduled date or scenario run already has a check-in')

    tz = ZoneInfo(patient['timezone'])
    scheduled = datetime.combine(request.local_date, time(9), tzinfo=tz)
    due_at = utc_text(scheduled_for or (scheduled if request.origin == 'scheduled' else now))
    db.execute('INSERT INTO attempts (id, check_in_id, patient_id, number, due_at) VALUES (?, ?, ?, 1, ?)',
               (attempt_id, check_in_id, request.patient_id, due_at))
    cutoff = due_at
    for dose in db.execute(DOSE_SCHEDULE, (request.patient_id,)):
        due = utc_text(datetime.combine(request.local_date, time.fromisoformat(dose['local_time']), tzinfo=tz))
        if due <= cutoff:
            db.execute('INSERT INTO dose_opportunities VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                       (uuid4().hex, check_in_id, request.patient_id, dose['id'], dose['medicine'],
                        dose['description'], dose['routine'], due))
    return CreatedCheckIn(**request.model_dump(), id=check_in_id, initial_attempt_id=attempt_id, created_at=now)


def summary(row: sqlite3.Row) -> dict:
    return dict(row) | {'rule_reasons': json.loads(row['rule_reasons'])}


def list_check_ins(db: sqlite3.Connection, patient_id: str | None, mode: Mode | None,
                   limit: int, offset: int) -> list[CheckInSummary]:
    rows = db.execute(f'''SELECT {CHECK_IN_COLUMNS} {VISIBLE_CHECK_INS}
        AND (? IS NULL OR c.patient_id = ?) AND (? IS NULL OR c.mode = ?)
        ORDER BY c.created_at DESC, c.id DESC LIMIT ? OFFSET ?''', (patient_id, patient_id, mode, mode, limit, offset))
    return [CheckInSummary(**summary(row)) for row in rows]


def check_in_row(db: sqlite3.Connection, check_in_id: str, *, mode: Mode = 'demo') -> sqlite3.Row:
    row = db.execute(f'''SELECT {CHECK_IN_COLUMNS} FROM check_ins c JOIN demo_patients p ON p.id = c.patient_id
        WHERE c.id = ? AND c.mode = ? AND p.synthetic = ?''', (check_in_id, mode, mode == 'demo')).fetchone()
    if row is None:
        raise HTTPException(404, 'Check-in not found')
    return row


def event_from_row(row: sqlite3.Row) -> SavedEvent:
    return SavedEvent(**(dict(row) | {'payload': json.loads(row['payload'])}))


def read_check_in(db: sqlite3.Connection, check_in_id: str, *, mode: Mode = 'demo') -> CheckInDetail:
    check_in = check_in_row(db, check_in_id, mode=mode)
    args = (check_in_id,)
    attempts = [Attempt(**dict(row)) for row in db.execute('''SELECT id, number, due_at, started_at, ended_at,
        provider_call_id, outcome FROM attempts WHERE check_in_id = ? ORDER BY number''', args)]
    events = {row['id']: event_from_row(row) for row in db.execute(f'''SELECT {EVENT_COLUMNS}
        FROM events WHERE check_in_id = ? ORDER BY sequence''', args)}
    doses = [CurrentDose(**dict(row), response=events[row['source_event_id']].payload if row['source_event_id'] else None)
             for row in db.execute('''SELECT o.id, o.prescription_id, o.medicine, o.description, o.routine, o.due_at,
        d.event_id AS source_event_id FROM dose_opportunities o LEFT JOIN dose_responses d
        ON d.check_in_id = o.check_in_id AND d.opportunity_id = o.id
        WHERE o.check_in_id = ? ORDER BY o.due_at, o.prescription_id''', args)]
    readings = []
    for row in db.execute('SELECT kind, event_id, confirmation_event_id FROM readings WHERE check_in_id = ? ORDER BY kind', args):
        observation = events[row['event_id']].payload
        readings.append(CurrentReading(kind=row['kind'], candidate=observation, source_event_id=row['event_id'],
                                       confirmation_event_id=row['confirmation_event_id'],
                                       state='confirmed' if row['confirmation_event_id'] else observation.state))
    actions = [dict(row) | {'payload': json.loads(row['payload'])} for row in db.execute('''
        SELECT action_key, incident_id, recipient_role, purpose, mode, status, provider_id, failure_reason,
            created_at, updated_at, payload FROM recipient_actions
        WHERE check_in_id = ? AND mode = ? ORDER BY sequence''', (check_in_id, mode))]
    return CheckInDetail(**summary(check_in), attempts=attempts, events=list(events.values()),
                         doses=doses, readings=readings, actions=actions)


def require_replacement(current: sqlite3.Row | None, target: str | None) -> None:
    if target is not None and (current is None or current['event_id'] != target):
        raise HTTPException(422, 'Correction must reference the current observation of the same field')
    if target is None and current is not None:
        raise HTTPException(409, 'Replacing this observation requires corrects_event_id')


def project_event(db: sqlite3.Connection, check_in: sqlite3.Row, event: SavedEvent,
                  attempt: sqlite3.Row | None) -> None:
    payload = event.payload
    check_in_id = event.check_in_id
    if isinstance(payload, Dose):
        args = (check_in_id, payload.opportunity_id)
        if db.execute('SELECT 1 FROM dose_opportunities WHERE check_in_id = ? AND id = ?', args).fetchone() is None:
            raise HTTPException(422, 'Dose opportunity does not belong to this check-in')
        current = db.execute('SELECT event_id FROM dose_responses WHERE check_in_id = ? AND opportunity_id = ?', args).fetchone()
        require_replacement(current, event.corrects_event_id)
        db.execute('''INSERT INTO dose_responses VALUES (?, ?, ?)
            ON CONFLICT(check_in_id, opportunity_id) DO UPDATE SET event_id = excluded.event_id''', (*args, event.id))
    elif isinstance(payload, Reading):
        args = (check_in_id, payload.kind)
        current = db.execute('SELECT event_id FROM readings WHERE check_in_id = ? AND kind = ?', args).fetchone()
        require_replacement(current, event.corrects_event_id)
        db.execute('''INSERT INTO readings VALUES (?, ?, ?, NULL) ON CONFLICT(check_in_id, kind)
            DO UPDATE SET event_id = excluded.event_id, confirmation_event_id = NULL''', (*args, event.id))
    elif isinstance(payload, Confirmation):
        row = db.execute('''SELECT e.payload, r.confirmation_event_id FROM readings r JOIN events e ON e.id = r.event_id
            WHERE r.check_in_id = ? AND r.event_id = ?''', (check_in_id, payload.candidate_event_id)).fetchone()
        if row is None or row['confirmation_event_id'] is not None or not Reading.model_validate_json(row['payload']).can_confirm():
            raise HTTPException(422, 'Confirmation requires a current, complete, unconfirmed candidate')
        db.execute('UPDATE readings SET confirmation_event_id = ? WHERE check_in_id = ? AND event_id = ?',
                   (event.id, check_in_id, payload.candidate_event_id))
    elif isinstance(payload, Consent):
        occurred_at = utc_text(event.occurred_at)
        db.execute('''UPDATE demo_patients SET consent_state = ?, consent_script_version = ?, consent_at = ?, consent_event_id = ?
            WHERE id = ? AND (consent_at IS NULL OR consent_at <= ?)''',
            (payload.state, payload.script_version, occurred_at, event.id, check_in['patient_id'], occurred_at))
    elif isinstance(payload, (AttemptStarted, CallOutcome)):
        occurred_at = utc_text(event.occurred_at)
        if attempt['ended_at'] is not None or check_in['lifecycle'] == 'completed':
            raise HTTPException(409, 'Attempt or check-in already finished')
        if isinstance(payload, AttemptStarted):
            if attempt['started_at'] is not None or db.execute('''SELECT 1 FROM attempts
                WHERE patient_id = ? AND started_at IS NOT NULL AND ended_at IS NULL''', (check_in['patient_id'],)).fetchone():
                raise HTTPException(409, 'Patient already has an active attempt')
            db.execute('UPDATE attempts SET started_at = ? WHERE id = ?', (occurred_at, attempt['id']))
            db.execute('''UPDATE check_ins SET lifecycle = 'in_progress', started_at = coalesce(started_at, ?),
                ended_at = NULL, outcome = NULL WHERE id = ?''', (occurred_at, check_in_id))
        else:
            if attempt['started_at'] is not None and occurred_at < attempt['started_at']:
                raise HTTPException(422, 'Outcome cannot precede attempt start')
            db.execute('UPDATE attempts SET ended_at = ?, outcome = ? WHERE id = ?', (occurred_at, payload.outcome, attempt['id']))
            lifecycle = 'completed' if payload.outcome == 'completed' else 'partial'
            db.execute('UPDATE check_ins SET lifecycle = ?, ended_at = ?, outcome = ? WHERE id = ?',
                       (lifecycle, occurred_at, payload.outcome, check_in_id))


def append_event(db: sqlite3.Connection, check_in_id: str, request: AppendEvent, now: datetime,
                 *, on_events: OnEvents | None = None, mode: Mode = 'demo') -> SavedEvent:
    check_in = check_in_row(db, check_in_id, mode=mode)
    canonical = request.model_dump_json()
    prior = db.execute(f'''SELECT {EVENT_COLUMNS}, request_json FROM events
        WHERE check_in_id = ? AND source = ? AND source_event_id = ?''',
        (check_in_id, request.source, request.source_event_id)).fetchone()
    if prior is not None:
        if prior['request_json'] != canonical:
            raise HTTPException(409, 'Source event key already used with different input')
        return event_from_row({key: prior[key] for key in prior.keys() if key != 'request_json'})

    attempt = None
    if request.attempt_id is not None:
        attempt = db.execute('SELECT * FROM attempts WHERE check_in_id = ? AND id = ?',
                             (check_in_id, request.attempt_id)).fetchone()
        if attempt is None:
            raise HTTPException(422, 'Attempt does not belong to this check-in')
    for reference in (request.corrects_event_id,
                      request.payload.candidate_event_id if isinstance(request.payload, Confirmation) else None):
        if reference is not None and db.execute('SELECT 1 FROM events WHERE check_in_id = ? AND id = ?',
                                                (check_in_id, reference)).fetchone() is None:
            raise HTTPException(422, 'Referenced event does not belong to this check-in')
    sequence = db.execute('SELECT coalesce(max(sequence), 0) + 1 FROM events WHERE check_in_id = ?', (check_in_id,)).fetchone()[0]
    event = SavedEvent(**request.model_dump(), id=uuid4().hex, check_in_id=check_in_id, sequence=sequence, recorded_at=now)
    db.execute('''INSERT INTO events (id, check_in_id, attempt_id, source, source_event_id, sequence, speaker,
        payload, occurred_at, recorded_at, corrects_event_id, confirms_event_id, request_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (event.id, check_in_id, event.attempt_id, event.source, event.source_event_id, event.sequence, event.speaker,
         event.payload.model_dump_json(), utc_text(event.occurred_at), utc_text(now), event.corrects_event_id,
         event.payload.candidate_event_id if isinstance(event.payload, Confirmation) else None, canonical))
    project_event(db, check_in, event, attempt)
    db.execute('UPDATE check_ins SET updated_at = ? WHERE id = ?', (utc_text(now), check_in_id))
    if on_events is not None:
        on_events(db, check_in_id, (event,))
    return event
