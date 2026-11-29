"""Persist routing decisions; only demo actions are queued for simulation."""

import json
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException

import records
from record_models import (
    CallOutcome, CheckInDetail, Confirmation, Consent, Dose, FollowUp, FollowUpTask, Incident,
    Mood, Reading, SavedEvent, Symptom, SymptomState,
)
from routing import RedSymptom, evaluate_routing

FALLBACK = 'ack_timeout'
HANDOFF = 'doctor_handoff'
OPTED_OUT = ('refused', 'withdrawn')
RED_SYMPTOMS = {symptom.value: symptom for symptom in RedSymptom}


def enqueue(db, kind, key, check_in_id, due_at, *, attempt_id=None, incident_id=None, action_key=None):
    db.execute('''INSERT INTO due_jobs (job_key, kind, check_in_id, attempt_id, incident_id, action_key, due_at, state)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'pending') ON CONFLICT(job_key) DO NOTHING''',
        (key, kind, check_in_id, attempt_id, incident_id, action_key, due_at))


def enqueue_action(db, check_in, role, purpose, at, *, incident_id=None, payload=None):
    key = f'{incident_id or check_in["id"]}:{role}:{purpose}'
    db.execute('''INSERT INTO recipient_actions
        (action_key, check_in_id, patient_id, incident_id, recipient_role, purpose, mode, status, created_at, updated_at, payload)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'created', ?, ?, ?)
        ON CONFLICT(action_key) DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at
        WHERE recipient_actions.status = 'created' AND recipient_actions.payload != excluded.payload''',
        (key, check_in['id'], check_in['patient_id'], incident_id, role, purpose, check_in['mode'], at, at,
         json.dumps(payload or {})))
    if check_in['mode'] == 'demo':
        enqueue(db, 'action', f'action:{key}', check_in['id'], at, incident_id=incident_id, action_key=key)


def cancel_unsent(db, at, *, incident_id=None, patient_id=None, mode='demo'):
    if incident_id is not None:
        where, args = 'incident_id = ? AND purpose = ?', (incident_id, FALLBACK)
    else:
        where, args = 'patient_id = ?', (patient_id,)
    cancelled = db.execute(f'''UPDATE recipient_actions SET status = 'cancelled', updated_at = ?
        WHERE mode = ? AND status = 'created' AND {where}
        RETURNING action_key, incident_id, purpose''', (at, mode, *args)).fetchall()
    db.executemany('''UPDATE due_jobs SET state = 'cancelled', lease_until = NULL, outcome = 'cancelled'
        WHERE action_key = ? AND state IN ('pending', 'claimed')''', ((row['action_key'],) for row in cancelled))
    db.executemany("UPDATE incidents SET handoff_state = 'cancelled' WHERE id = ? AND handoff_state = 'created'",
                   ((row['incident_id'],) for row in cancelled if row['purpose'] == HANDOFF))


def missing_readings(db, detail):
    if detail.origin == 'scenario' or detail.outcome in (None, 'wrong_person', 'refused'):
        return 0
    previous = (detail.local_date - timedelta(days=1)).isoformat()
    current = detail.local_date.isoformat()
    rows = db.execute('''SELECT c.local_date, max(c.ended_at IS NOT NULL) AS ended, max(r.confirmation_event_id IS NOT NULL) AS confirmed
        FROM check_ins c LEFT JOIN readings r ON r.check_in_id = c.id
        WHERE c.patient_id = ? AND c.mode = ? AND c.origin != 'scenario' AND c.local_date IN (?, ?)
        GROUP BY c.local_date''', (detail.patient_id, detail.mode, previous, current))
    days = {day: (ended, confirmed) for day, ended, confirmed in rows}
    return 2 if days.get(previous) == (1, 0) and days.get(current) == (1, 0) else 0


def family_summary(detail: CheckInDetail, reasons: tuple[str, ...], symptoms: dict[str, SymptomState]) -> dict:
    counts = dict.fromkeys(('taken', 'missed', 'unclear', 'unanswered'), 0)
    misses = []
    for dose in detail.doses:
        response = dose.response
        counts[response.status if response else 'unanswered'] += 1
        if response is not None and response.status == 'missed':
            misses.append({'medicine': dose.medicine, 'routine': dose.routine, 'reason': response.reason})
    readings = {kind: {'state': 'not_asked'} for kind in ('bp', 'glucose')}
    for reading in detail.readings:
        item = {'state': reading.state}
        if reading.state == 'confirmed':
            item.update(reading.candidate.model_dump(exclude={'kind', 'state', 'type'}, exclude_none=True))
        readings[reading.kind] = item
    return {'outcome': detail.outcome, 'due': len(detail.doses), 'doses': counts,
            'missed': misses, 'readings': readings, 'symptoms': symptoms, 'reasons': reasons}


def write_incident(db, detail, check_in, evidence, now, accelerated):
    incident = db.execute('SELECT * FROM incidents WHERE check_in_id = ?', (detail.id,)).fetchone()
    if incident is None and not evidence:
        return None
    at = records.utc_text(now)
    incident_id = incident['id'] if incident is not None else uuid4().hex
    previous = json.loads(incident['rule_reasons']) if incident is not None else []
    reasons = list(dict.fromkeys([*previous, *evidence.values()]))
    if incident is None:
        deadline = records.utc_text(now + timedelta(seconds=60 if accelerated else 900))
        db.execute('''INSERT INTO incidents (id, check_in_id, source_event_id, rule_reasons,
            created_at, handoff_state, acknowledgement_due_at) VALUES (?, ?, ?, ?, ?, 'created', ?)''',
            (incident_id, detail.id, next(iter(evidence)), json.dumps(reasons), at, deadline))
        enqueue_action(db, check_in, 'doctor', HANDOFF, at, incident_id=incident_id)
        if detail.mode == 'demo':
            enqueue(db, 'deadline', f'deadline:{incident_id}', detail.id, deadline, incident_id=incident_id)
    elif reasons != previous:
        db.execute('UPDATE incidents SET rule_reasons = ? WHERE id = ?', (json.dumps(reasons), incident_id))
    db.executemany('''INSERT INTO incident_evidence (check_in_id, incident_id, event_id, reason)
        VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING''',
        ((detail.id, incident_id, event_id, reason) for event_id, reason in evidence.items()))
    return reasons


def route_events(db, check_in_id: str, events: tuple[SavedEvent, ...], *, accelerated: bool,
                 mode: records.Mode = 'demo') -> bool:
    if not any(isinstance(event.payload, (CallOutcome, Confirmation, Consent, Dose, FollowUp, Mood, Reading, Symptom))
               for event in events):
        return False
    check_in = records.check_in_row(db, check_in_id, mode=mode)
    consent = records.patient_row(db, check_in['patient_id'], mode=mode)['consent_state']
    if mode == 'live' and consent != 'granted':
        return False
    if consent in OPTED_OUT or check_in['outcome'] == 'refused':
        return False
    detail = records.read_check_in(db, check_in_id, mode=mode)
    confirmed = {r.kind: r for r in detail.readings if r.state == 'confirmed'}
    bp, glucose = confirmed.get('bp'), confirmed.get('glucose')
    symptom_events = {}
    symptoms: dict[str, SymptomState] = dict.fromkeys((*RED_SYMPTOMS, 'dizziness', 'swelling'), 'not_asked')
    unclear = any(r.state == 'unclear' for r in detail.readings)
    medical = False
    for event in detail.events:
        payload = event.payload
        if isinstance(payload, Symptom) and event.speaker == 'patient':
            name = payload.symptom.strip().lower().replace(' ', '_')
            symptoms[name] = 'unclear' if payload.reported is None else 'reported' if payload.reported else 'denied'
            if payload.reported and name in RED_SYMPTOMS:
                symptom_events[event.id] = RED_SYMPTOMS[name]
            unclear |= payload.reported is None
        elif isinstance(payload, FollowUp):
            unclear |= payload.reason == 'unclear'
            medical |= payload.reason == 'medical_question'
        elif isinstance(payload, Mood) and event.speaker == 'patient':
            unclear |= payload.report is None
    responses = [d.response for d in detail.doses if d.response is not None]
    result = evaluate_routing(
        confirmed_bp=(bp.candidate.systolic, bp.candidate.diastolic) if bp else None,
        confirmed_glucose_mg_dl=glucose.candidate.value if glucose else None,
        reported_red_symptoms=set(symptom_events.values()), missed_dose=any(d.status == 'missed' for d in responses),
        side_effect=any(d.reason == 'side_effect' for d in responses),
        unclear_required_answer=unclear or any(d.status == 'unclear' for d in responses),
        missing_reading_streak=missing_readings(db, detail), completed=detail.lifecycle == 'completed',
    )
    evidence = {event_id: symptom.value for event_id, symptom in symptom_events.items()}
    for kind, reading in confirmed.items():
        if f'{kind}_red' in result.reasons:
            evidence[reading.confirmation_event_id] = f'{kind}_red'
    # Preserve the first trigger and every later explicit red observation, even after correction.
    evidence = {e.id: evidence[e.id] for e in detail.events if e.id in evidence}
    now = events[-1].recorded_at
    at = records.utc_text(now)
    incident_reasons = write_incident(db, detail, check_in, evidence, now, accelerated)
    severity = 'red' if incident_reasons else None if result.severity == 'incomplete' else result.severity
    reasons = tuple(dict.fromkeys([*(incident_reasons or []), *result.reasons]))
    db.execute('UPDATE check_ins SET severity = ?, rule_reasons = ? WHERE id = ?',
               (severity, json.dumps(reasons), detail.id))
    if consent != 'granted' or severity == 'red' or detail.outcome == 'wrong_person':
        return severity == 'red'
    if severity == 'warning' or medical:
        details = list(dict.fromkeys([*reasons, *(d.reason for d in responses if d.reason not in (None, 'unknown')),
                                      *(['medical_question'] if medical else [])]))
        reason = ', '.join(details)
        db.execute('''INSERT INTO asha_tasks (id, check_in_id, patient_id, reason, priority, state, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'warning', 'open', ?, ?) ON CONFLICT(check_in_id) DO UPDATE
            SET reason = excluded.reason, updated_at = excluded.updated_at
            WHERE asha_tasks.state = 'open' AND asha_tasks.reason != excluded.reason''',
            (uuid4().hex, detail.id, detail.patient_id, reason, at, at))
        enqueue_action(db, check_in, 'asha', 'asha_follow_up', at, payload={'reasons': details})
    if detail.outcome == 'completed':
        enqueue_action(db, check_in, 'family', 'family_summary', at, payload=family_summary(detail, reasons, symptoms))
    elif severity == 'warning' and detail.outcome is not None:
        enqueue_action(db, check_in, 'family', 'partial_summary', at, payload=family_summary(detail, reasons, symptoms))
    return False


def visible_incidents(db, incident_id=None, *, mode='demo') -> list[Incident]:
    rows = db.execute('''SELECT i.* FROM incidents i JOIN check_ins c ON c.id = i.check_in_id
        JOIN demo_patients p ON p.id = c.patient_id WHERE c.mode = ? AND p.synthetic = ?
        AND (? IS NULL OR i.id = ?) ORDER BY i.created_at DESC, i.id''', (mode, mode == 'demo', incident_id, incident_id))
    incidents = []
    for row in rows:
        data = dict(row)
        receipts = {r['kind']: dict(r) for r in db.execute('''SELECT id, kind, actor, method, occurred_at, note
            FROM incident_events WHERE incident_id = ?''', (row['id'],))}
        elapsed = datetime.fromisoformat(row['acknowledgement_due_at']) - datetime.fromisoformat(row['created_at'])
        data.update(rule_reasons=json.loads(row['rule_reasons']), accelerated_demo=elapsed == timedelta(seconds=60),
                    acknowledgement=receipts.get('acknowledged'), resolution=receipts.get('resolved'),
                    evidence=[dict(r) for r in db.execute('''SELECT e.event_id, e.reason FROM incident_evidence e
                        JOIN events o ON o.id = e.event_id WHERE e.incident_id = ? ORDER BY o.sequence''', (row['id'],))])
        incidents.append(Incident(**data))
    return incidents


def tasks(db, task_id=None, *, mode='demo') -> list[FollowUpTask]:
    return [FollowUpTask(**dict(row)) for row in db.execute('''SELECT t.* FROM asha_tasks t
        JOIN check_ins c ON c.id = t.check_in_id JOIN demo_patients p ON p.id = c.patient_id
        WHERE c.mode = ? AND p.synthetic = ? AND (? IS NULL OR t.id = ?)
        ORDER BY t.created_at DESC, t.id''', (mode, mode == 'demo', task_id, task_id))]


def complete_task(db, task_id, note, now, *, mode='demo', actor='demo-asha') -> FollowUpTask:
    visible = tasks(db, task_id, mode=mode)
    if not visible:
        raise HTTPException(404, 'Demo task not found')
    task = visible[0]
    if task.state == 'completed':
        if task.completion_note != note:
            raise HTTPException(409, 'Task already completed with a different note')
        return task
    at = records.utc_text(now)
    db.execute('''UPDATE asha_tasks SET state = 'completed', completed_at = ?, updated_at = ?,
        completed_by = ?, completion_note = ? WHERE id = ?''', (at, at, actor, note, task_id))
    return tasks(db, task_id, mode=mode)[0]


def acknowledge(db, incident_id, now, *, mode='demo', actor='demo-doctor') -> Incident:
    if not visible_incidents(db, incident_id, mode=mode):
        raise HTTPException(404, 'Demo incident not found')
    at = records.utc_text(now)
    db.execute('''INSERT INTO incident_events (id, incident_id, kind, actor, method, occurred_at)
        VALUES (?, ?, 'acknowledged', ?, 'dashboard', ?) ON CONFLICT(incident_id, kind) DO NOTHING''',
        (uuid4().hex, incident_id, actor, at))
    db.execute('''UPDATE due_jobs SET state = 'cancelled', lease_until = NULL, outcome = 'acknowledged'
        WHERE incident_id = ? AND kind IN ('deadline', 'live-deadline') AND state IN ('pending', 'claimed')''', (incident_id,))
    cancel_unsent(db, at, incident_id=incident_id, mode=mode)
    return visible_incidents(db, incident_id, mode=mode)[0]


def resolve(db, incident_id, now, *, mode='demo', actor='demo-doctor') -> Incident:
    visible = visible_incidents(db, incident_id, mode=mode)
    if not visible:
        raise HTTPException(404, 'Demo incident not found')
    if visible[0].acknowledgement is None:
        raise HTTPException(409, 'Acknowledge this incident before resolving it')
    db.execute('''INSERT INTO incident_events (id, incident_id, kind, actor, method, occurred_at)
        VALUES (?, ?, 'resolved', ?, 'dashboard', ?) ON CONFLICT(incident_id, kind) DO NOTHING''',
        (uuid4().hex, incident_id, actor, records.utc_text(now)))
    return visible_incidents(db, incident_id, mode=mode)[0]


def expire_incident(db, incident_id, check_in, at):
    if db.execute('SELECT 1 FROM incident_events WHERE incident_id = ? AND kind = \'acknowledged\'',
                  (incident_id,)).fetchone() is not None:
        return 'acknowledged'
    for role in ('asha', 'family'):
        enqueue_action(db, check_in, role, FALLBACK, at, incident_id=incident_id)
    return 'fallback_enqueued'
