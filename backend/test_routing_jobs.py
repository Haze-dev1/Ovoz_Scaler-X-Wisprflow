import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from unittest.mock import patch

from fastapi import HTTPException

import dialogue
import follow_up
import jobs
import records
from record_models import AppendEvent, CreateCheckIn
from test_dialogue import Call
from test_records import BASE, race, server


class RoutingJobsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'routing.sqlite3'
        self.now = datetime(2026, 11, 27, 3, 30, tzinfo=timezone.utc)
        self.worker = jobs.Worker(self.path, lambda: self.now)
        self.serial = 0
        records.initialize(self.path)

    def create(self, origin='manual'):
        self.serial += 1
        key = f'check-{self.serial}'
        with records.connection(self.path, write=True) as db:
            return records.create_check_in(db, key, CreateCheckIn(patient_id=BASE['patient_id'],
                local_date=self.now.astimezone(timezone(timedelta(hours=5, minutes=30))).date(),
                origin=origin, scenario_run_id=key if origin == 'scenario' else None), self.now)

    def hook(self, db, check_in_id, events):
        return jobs.on_events(db, check_in_id, events, accelerated=self.accelerated)

    accelerated = False

    def turn(self, call, kind, after=None, *, key=None, **kwargs):
        self.serial += 1
        with records.connection(self.path, write=True) as db:
            return dialogue.handle_turn(db, call.id, dialogue.Turn(attempt_id=call.initial_attempt_id,
                key=key or str(self.serial), after_turn_id=after, observation={'kind': kind, **kwargs}),
                self.now, on_events=self.hook)

    def post(self, call, event_type, *, attempt=None, key=None, corrects=None, speaker='patient', **fields):
        self.serial += 1
        with records.connection(self.path, write=True) as db:
            return records.append_event(db, call.id, AppendEvent(source='test', source_event_id=key or str(self.serial),
                occurred_at=self.now, speaker=speaker, attempt_id=attempt, corrects_event_id=corrects,
                payload={'type': event_type, **fields}), self.now, on_events=self.hook)

    def grant(self):
        call = self.create()
        self.post(call, 'consent', state='granted', script_version='1')
        return call

    def open_incident(self):
        call = self.create('scenario')
        self.post(call, 'symptom', symptom='chest_pain', reported=True)
        incident, = self.incidents()
        return call, incident

    def incidents(self):
        with records.connection(self.path) as db:
            return follow_up.visible_incidents(db)

    def detail(self, call):
        with records.connection(self.path) as db:
            return records.read_check_in(db, call.id)

    def rows(self, sql, *args):
        with records.connection(self.path) as db:
            return [tuple(row) for row in db.execute(sql, args)]

    def ack(self, incident):
        with records.connection(self.path, write=True) as db:
            return follow_up.acknowledge(db, incident.id, self.now)

    def test_immediate_chest_pain_late_bp_and_acknowledgement_http(self):
        with server(self.path) as http:
            early = Call(http, 21)
            early.turn('start')
            early.turn('red_symptom', symptom='chest_pain')
            early.submit(early.request('bp', systolic=190, diastolic=110), 409)
            self.assertEqual(early.read()['readings'], [])
            early.turn('disconnect')
            preconsent = Call(http, 22)
            self.assertEqual(preconsent.start()['step'], 'consent')
            preconsent.turn('red_symptom', symptom='chest_pain')
            preconsent.submit(preconsent.request('bp', systolic=190, diastolic=110), 409)
            self.assertEqual(preconsent.read()['readings'], [])
            preconsent.turn('disconnect')

            call = Call(http)
            self.assertEqual(call.start()['step'], 'consent')
            self.assertEqual(call.turn('yes')['step'], 'dose')
            request = call.request('red_symptom', symptom='chest_pain')
            first = call.submit(request)
            self.assertEqual(first['step'], 'red')
            self.assertEqual(call.submit(request), first)
            incident = lambda: next(i for i in http('/api/incidents') if i['check_in_id'] == call.detail.rsplit('/', 1)[1])
            initial = incident()
            action, = call.read()['actions']
            self.assertEqual(action['purpose'], 'doctor_handoff')
            self.assertEqual(initial['rule_reasons'], ['chest_pain'])
            self.assertIsNone(call.read()['outcome'])

            self.assertEqual(call.turn('bp', systolic=190, diastolic=110)['step'], 'red_bp_confirm')
            self.assertEqual(call.read()['readings'][0]['state'], 'candidate')
            self.assertEqual(incident(), initial)
            self.assertEqual(call.read()['actions'], [action])
            confirm = call.request('yes')
            confirmed = call.submit(confirm)
            self.assertEqual(confirmed['step'], 'red')
            self.assertEqual(call.submit(confirm), confirmed)
            updated = incident()
            self.assertEqual(updated['id'], initial['id'])
            self.assertEqual(updated['source_event_id'], initial['source_event_id'])
            self.assertEqual(updated['acknowledgement_due_at'], initial['acknowledgement_due_at'])
            self.assertEqual(updated['rule_reasons'], ['chest_pain', 'bp_red'])
            self.assertEqual(updated['evidence'][1]['event_id'], call.read()['readings'][0]['confirmation_event_id'])
            self.assertEqual(call.read()['actions'], [action])
            call.submit(call.request('yes'), 409)
            again = call.request('red_symptom', symptom='breathlessness')
            self.assertEqual(call.submit(again)['step'], 'red')
            self.assertEqual(call.submit(again)['step'], 'red')
            self.assertEqual(incident()['rule_reasons'], ['chest_pain', 'bp_red', 'breathlessness'])
            final = call.request('disconnect')
            closed = call.submit(final)
            self.assertEqual(call.submit(final), closed)
            self.assertEqual((call.read()['severity'], call.read()['outcome']), ('red', 'disconnected'))
            self.assertEqual(call.read()['actions'], [action])
            self.assertEqual(len(call.read()['attempts']), 1)
            endpoint = '/api/incidents/' + updated['id'] + '/acknowledge'
            acknowledged = http(endpoint, body={})
            self.assertEqual(acknowledged['acknowledgement']['actor'], 'demo-doctor')
            self.assertIsNone(acknowledged['resolution'])
            self.assertEqual(http(endpoint, body={}), acknowledged)
            contract = http('/openapi.json')
            self.assertIn('ActionPayload', contract['components']['schemas'])
            self.assertIn('/api/incidents/{incident_id}/acknowledge', contract['paths'])
        with server(self.path) as http:
            self.assertEqual(http(endpoint, body={}), acknowledged)

    def test_numeric_confirmation_interrupts_and_correction_cannot_erase_incident(self):
        with server(self.path) as http:
            call = Call(http)
            call.readings()
            call.turn('yes')
            self.assertEqual(call.turn('glucose', value=401)['step'], 'glucose_confirm')
            self.assertEqual(http('/api/incidents'), [])
            self.assertEqual(call.turn('glucose', value=210)['step'], 'glucose_confirm')
            self.assertEqual(call.turn('yes')['step'], 'bp_measured')
            call.turn('yes')
            self.assertEqual(call.turn('bp', systolic=14)['step'], 'bp_value')
            call.submit(call.request('yes'), 422)
            self.assertEqual(call.turn('bp', systolic=190, diastolic=110)['step'], 'bp_confirm')
            self.assertEqual(http('/api/incidents'), [])
            self.assertEqual(call.turn('yes')['step'], 'red')
            incident, = http('/api/incidents')
            self.assertEqual(incident['rule_reasons'], ['bp_red'])
            self.assertEqual(call.turn('bp', systolic=120, diastolic=80)['step'], 'red_bp_confirm')
            self.assertEqual(call.turn('yes')['step'], 'red')
            self.assertEqual(http('/api/incidents'), [incident])
            self.assertEqual(call.read()['severity'], 'red')
            self.assertEqual(call.read()['readings'][0]['candidate']['systolic'], 120)
            self.assertEqual(len(call.read()['actions']), 1)

    def test_failed_doctor_action_rolls_back_event_incident_and_prompt(self):
        call = self.create('scenario')
        started = self.turn(call, 'start')
        before = self.detail(call)
        with records.connection(self.path, write=True) as db:
            db.execute('''CREATE TRIGGER fail_route BEFORE INSERT ON recipient_actions
                BEGIN SELECT RAISE(ABORT, 'injected action failure'); END''')
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'injected action failure'):
            self.turn(call, 'red_symptom', started.turn_id, key='red', symptom='chest_pain')
        self.assertEqual(self.detail(call), before)
        self.assertEqual(self.incidents(), [])
        self.assertEqual(self.rows('SELECT job_key FROM due_jobs'), [])
        with records.connection(self.path, write=True) as db:
            db.execute('DROP TRIGGER fail_route')
        accepted = self.turn(call, 'red_symptom', started.turn_id, key='red', symptom='chest_pain')
        self.assertEqual(self.turn(call, 'red_symptom', started.turn_id, key='red', symptom='chest_pain'), accepted)
        self.assertEqual(accepted.step, 'red')
        self.assertEqual(len(self.incidents()), 1)
        self.assertEqual(len(self.detail(call).actions), 1)

    def test_partial_dates_and_summary_distinguish_unknown_from_denied(self):
        self.grant()
        first = self.create()
        self.post(first, 'call_outcome', attempt=first.initial_attempt_id, outcome='disconnected')
        self.now += jobs.RETRY
        retry = self.detail(first).attempts[-1]
        self.post(first, 'call_outcome', attempt=retry.id, outcome='disconnected')
        self.assertIsNone(self.detail(first).severity)
        self.now += timedelta(days=1) - jobs.RETRY
        second = self.create()
        self.post(second, 'symptom', symptom='dizziness', reported=False)
        self.post(second, 'symptom', symptom='swelling', reported=None)
        self.post(second, 'reading', kind='glucose', state='candidate', value=401, unit='mg/dL')
        self.post(second, 'call_outcome', attempt=second.initial_attempt_id, outcome='completed')
        detail = self.detail(second)
        self.assertEqual(detail.rule_reasons, ['unclear_required_answer', 'missing_readings'])
        family = next(a.payload for a in detail.actions if a.purpose == 'family_summary')
        self.assertEqual(family['doses'], {'taken': 0, 'missed': 0, 'unclear': 0, 'unanswered': 3})
        self.assertEqual(family['readings']['glucose'], {'state': 'candidate'})
        self.assertEqual((family['symptoms']['dizziness'], family['symptoms']['swelling'], family['symptoms']['chest_pain']),
                         ('denied', 'unclear', 'not_asked'))
        self.assertEqual(self.incidents(), [])

    def test_no_warning_normal_summary_only_on_completion(self):
        call = self.grant()
        candidate = self.post(call, 'reading', kind='bp', state='candidate', systolic=120, diastolic=80, unit='mmHg')
        self.post(call, 'reading_confirmation', candidate_event_id=candidate.id)
        self.assertIsNone(self.detail(call).severity)
        self.assertEqual(self.detail(call).actions, [])
        self.post(call, 'call_outcome', attempt=call.initial_attempt_id, outcome='completed')
        detail = self.detail(call)
        action, = detail.actions
        self.assertEqual((detail.severity, action.purpose, action.payload['readings']['bp']),
                         ('normal', 'family_summary', {'state': 'confirmed', 'systolic': 120, 'diastolic': 80, 'unit': 'mmHg'}))
        self.assertEqual(self.rows('SELECT id FROM asha_tasks'), [])

    def test_daily_and_reminder_merge_at_nine_and_active_guard(self):
        self.now -= timedelta(seconds=1)
        manual = self.grant()
        self.worker.schedule_daily()
        self.assertEqual(self.rows("SELECT id FROM check_ins WHERE origin = 'scheduled'"), [])
        self.now += timedelta(seconds=1)
        race(lambda _: self.worker.schedule_daily())
        daily, = self.rows("SELECT id, local_date FROM check_ins WHERE origin = 'scheduled'")
        self.assertEqual(daily[1], '2026-11-27')
        self.post(manual, 'attempt_started', attempt=manual.initial_attempt_id)
        with self.assertRaises(HTTPException) as conflict:
            self.turn(self.create('scenario'), 'start')
        self.assertEqual(conflict.exception.status_code, 409)
        self.assertIsNone(self.worker.claim())
        dose = self.detail(manual).doses[0]
        self.post(manual, 'dose', opportunity_id=dose.id, status='missed', reason='forgot')
        pending, = self.rows("SELECT c.id, a.due_at FROM check_ins c JOIN attempts a ON a.check_in_id = c.id WHERE c.local_date = '2026-11-28'")
        self.assertEqual(pending[1], '2026-11-28T03:30:00.000000+00:00')
        self.post(manual, 'call_outcome', attempt=manual.initial_attempt_id, outcome='completed')
        self.now += timedelta(days=1)
        race(lambda _: self.worker.schedule_daily())
        self.assertEqual(self.rows("SELECT c.id, j.state FROM check_ins c JOIN due_jobs j ON j.check_in_id = c.id WHERE c.local_date = '2026-11-28'"),
                         [(pending[0], 'pending')])

    def test_attempt_budget_survives_restart_and_midnight(self):
        self.now = self.now.replace(hour=17, minute=45)  # 23:15 local.
        call = self.grant()
        self.post(call, 'call_outcome', attempt=call.initial_attempt_id, outcome='busy')
        self.now += jobs.RETRY
        second = self.worker.claim()
        self.assertTrue(self.worker.finish(second))
        attempts = self.detail(call).attempts
        self.assertEqual([a.outcome for a in attempts], ['busy', 'no_answer', None])
        self.assertEqual(attempts[-1].due_at, self.now + jobs.RETRY)
        self.now = attempts[-1].due_at - timedelta(microseconds=1)
        records.initialize(self.path)
        restarted = jobs.Worker(self.path, lambda: self.now)
        self.assertIsNone(restarted.claim())
        self.now = attempts[-1].due_at
        third = restarted.claim()
        self.assertEqual(third.key, f'call:{attempts[-1].id}')
        self.assertTrue(restarted.finish(third))
        self.assertFalse(restarted.finish(third))
        restarted.tick()
        done = self.detail(call)
        self.assertEqual([a.id for a in done.attempts], [a.id for a in attempts])
        self.assertEqual([a.outcome for a in done.attempts], ['busy', 'no_answer', 'no_answer'])
        self.assertIsNone(done.severity)
        self.assertEqual([(a.recipient_role, a.purpose, a.status) for a in done.actions],
                         [('family', 'contact_unsuccessful', 'simulated'), ('asha', 'contact_unsuccessful', 'simulated')])

    def test_expired_claim_recovers_durable_attempt_once(self):
        self.grant()
        self.worker.schedule_daily()
        first = self.worker.claim()
        self.assertIsNotNone(first)
        restarted = jobs.Worker(self.path, lambda: self.now)
        self.now += jobs.LEASE - timedelta(microseconds=1)
        self.assertIsNone(restarted.claim())
        self.now += timedelta(microseconds=1)
        again = restarted.claim()
        self.assertEqual((again.key, again.generation), (first.key, first.generation + 1))
        self.assertFalse(self.worker.finish(first))
        self.assertTrue(restarted.finish(again))
        self.assertIsNone(jobs.Worker(self.path, lambda: self.now).claim())
        self.assertEqual(self.rows("SELECT outcome FROM attempts WHERE id = ?", first.key.split(':')[1]), [('no_answer',)])
        self.assertEqual(self.rows("SELECT count(*) FROM events WHERE source = ?", records.WORKER_SOURCE), [(2,)])

    def test_completion_cancels_queued_retry(self):
        call = self.grant()
        self.post(call, 'call_outcome', attempt=call.initial_attempt_id, outcome='no_answer')
        retry = self.detail(call).attempts[-1]
        self.post(call, 'call_outcome', attempt=retry.id, outcome='completed')
        self.now += jobs.RETRY
        self.assertEqual(self.rows('SELECT state FROM due_jobs WHERE attempt_id = ?', retry.id), [('cancelled',)])
        claim = self.worker.claim()
        self.assertTrue(claim.key.startswith('action:'))
        self.assertTrue(self.worker.finish(claim))
        self.assertIsNone(self.worker.claim())

    def test_refusal_and_withdrawal_cancel_existing_claimed_and_pending_work(self):
        for withdrawal in (False, True):
            with self.subTest(withdrawal=withdrawal):
                self.path = self.path.with_name(f'opt-out-{withdrawal}.sqlite3')
                records.initialize(self.path)
                self.worker = jobs.Worker(self.path, lambda: self.now)
                previous = self.grant() if withdrawal else self.create()
                self.post(previous, 'call_outcome', attempt=previous.initial_attempt_id, outcome='wrong_person')
                self.now += jobs.RETRY
                claimed = self.worker.claim()
                self.assertIsNotNone(claimed)
                if withdrawal:
                    self.worker.schedule_daily()
                red, incident = self.open_incident()
                request = self.create('scenario')
                started = self.turn(request, 'start')
                identified = self.turn(request, 'yes', started.turn_id)
                done = self.turn(request, 'withdraw' if withdrawal else 'no', identified.turn_id)
                self.assertEqual(done.step, 'closed')
                self.assertEqual(self.detail(request).actions, [])
                self.assertEqual(self.detail(red).actions[0].status, 'cancelled')
                self.assertEqual(self.incidents()[0].handoff_state, 'cancelled')
                self.assertEqual(self.incidents()[0].id, incident.id)
                self.assertFalse(self.worker.finish(claimed))
                self.now += timedelta(days=1)
                restarted = jobs.Worker(self.path, lambda: self.now)
                restarted.tick()
                self.assertTrue(all(state == 'cancelled' for (state,) in self.rows('SELECT state FROM due_jobs')))
                self.assertEqual(self.rows("SELECT count(*) FROM events WHERE source = ?", records.WORKER_SOURCE), [(0,)])
                with self.assertRaises(HTTPException):
                    self.turn(self.create('scenario'), 'start')

    def test_deadline_persists_with_ordered_fallback_and_no_implicit_ack(self):
        for accelerated, seconds in ((False, 900), (True, 60)):
            with self.subTest(accelerated=accelerated):
                self.accelerated = accelerated
                self.path = self.path.with_name(f'deadline-{accelerated}.sqlite3')
                records.initialize(self.path)
                self.worker = jobs.Worker(self.path, lambda: self.now)
                call, incident = self.open_incident()
                self.assertEqual(incident.accelerated_demo, accelerated)
                self.assertEqual(incident.acknowledgement_due_at, self.now + timedelta(seconds=seconds))
                self.assertTrue(self.worker.finish(self.worker.claim()))
                self.assertIsNone(self.incidents()[0].acknowledgement)
                self.assertEqual(self.incidents()[0].handoff_state, 'simulated')
                self.now = incident.acknowledgement_due_at - timedelta(microseconds=1)
                records.initialize(self.path)
                restarted = jobs.Worker(self.path, lambda: self.now)
                self.assertIsNone(restarted.claim())
                self.assertEqual(self.incidents()[0].acknowledgement_due_at, incident.acknowledgement_due_at)
                self.now = incident.acknowledgement_due_at
                deadline = restarted.claim()
                self.assertTrue(restarted.finish(deadline))
                self.assertFalse(restarted.finish(deadline))
                self.assertEqual([(a.recipient_role, a.status) for a in self.detail(call).actions],
                                 [('doctor', 'simulated'), ('asha', 'created'), ('family', 'created')])
                first = restarted.claim()
                self.assertIn(':asha:', first.key)
                self.assertTrue(restarted.finish(first))
                attempted = 'delivered' if accelerated else 'failed'
                with records.connection(self.path, write=True) as db:
                    # Represent an already attempted adapter action; acknowledgement must not rewrite it.
                    db.execute("UPDATE recipient_actions SET status = ? WHERE incident_id = ? AND recipient_role = 'asha'",
                               (attempted, incident.id))
                self.ack(incident)
                self.assertEqual([(a.recipient_role, a.status) for a in self.detail(call).actions],
                                 [('doctor', 'simulated'), ('asha', attempted), ('family', 'cancelled')])
                self.assertIsNone(jobs.Worker(self.path, lambda: self.now).claim())

    def test_acknowledgement_and_timeout_serialize_in_both_orders(self):
        for ack_first in (True, False):
            with self.subTest(ack_first=ack_first):
                self.path = self.path.with_name(f'race-{ack_first}.sqlite3')
                records.initialize(self.path)
                self.worker = jobs.Worker(self.path, lambda: self.now)
                call, incident = self.open_incident()
                self.assertTrue(self.worker.finish(self.worker.claim()))
                self.now = incident.acknowledgement_due_at
                deadline = self.worker.claim()
                entering = Event()
                changed = Event()
                expire = follow_up.expire_incident

                def timeout_after_ack():
                    entering.set()
                    return self.worker.finish(deadline)

                def timeout_holding_lock(*args):
                    result = expire(*args)
                    changed.set()
                    if not entering.wait(3):
                        raise TimeoutError('acknowledgement thread did not reach transaction')
                    return result

                with ThreadPoolExecutor(max_workers=2) as pool:
                    if ack_first:
                        with records.connection(self.path, write=True) as db:
                            receipt = follow_up.acknowledge(db, incident.id, self.now)
                            timeout = pool.submit(timeout_after_ack)
                            self.assertTrue(entering.wait(3))
                        self.assertFalse(timeout.result(timeout=3))
                        expected = [('doctor', 'simulated')]
                    else:
                        with patch.object(follow_up, 'expire_incident', timeout_holding_lock):
                            timeout = pool.submit(self.worker.finish, deadline)
                            self.assertTrue(changed.wait(3))
                            entering.set()
                            receipt = self.ack(incident)
                            self.assertTrue(timeout.result(timeout=3))
                        expected = [('doctor', 'simulated'), ('asha', 'cancelled'), ('family', 'cancelled')]
                self.assertEqual([(a.recipient_role, a.status) for a in self.detail(call).actions], expected)
                self.now += timedelta(seconds=1)
                self.assertEqual(self.ack(incident), receipt)
                self.assertIsNone(receipt.resolution)
                self.assertIsNone(jobs.Worker(self.path, lambda: self.now).claim())

    def test_version_one_upgrade_preserves_existing_event_and_file(self):
        old = self.path.with_name('pre-routing.sqlite3')
        with records.connection(old, write=True, create=True) as db:
            records.migrate(db, 'records.sql')
            records.seed(db)
            call = records.create_check_in(db, 'before-routing', CreateCheckIn(**BASE), self.now)
            prior = records.append_event(db, call.id, AppendEvent(source='prior', source_event_id='1', speaker='assistant',
                occurred_at=self.now, payload={'type': 'utterance', 'text': 'Namaste'}), self.now)
            db.execute('PRAGMA user_version = 1')
        inode = old.stat().st_ino
        records.initialize(old)
        records.initialize(old)
        with records.connection(old) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 2)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(records.read_check_in(db, call.id).events, [prior])
        self.assertEqual(old.stat().st_ino, inode)
