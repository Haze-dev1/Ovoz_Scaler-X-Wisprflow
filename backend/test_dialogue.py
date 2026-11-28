import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import dialogue
import records
from record_models import CreateCheckIn
from test_records import BASE, CREATE, PATIENT, observation, race, server

FIXTURE = Path(__file__).with_name('tests') / 'fixtures' / 'hi-dialogue.json'


class Call:
    def __init__(self, http, day=27):
        created = http(CREATE, 201, body=BASE | {'local_date': f'2026-11-{day}'}, key=f'call-{day}')
        self.detail = f'{CREATE}/{created["id"]}'
        self.attempt_id = created['initial_attempt_id']
        self.latest = None
        self.serial = 0
        self.http = http

    def request(self, kind, *, confidence=None, **fields):
        self.serial += 1
        return {'attempt_id': self.attempt_id, 'key': f'turn-{self.serial}', 'after_turn_id': self.latest,
                'observation': {'kind': kind, **fields}, 'confidence': confidence}

    def submit(self, request, status=201):
        result = self.http(self.detail + '/dialogue', status, body=request)
        if status == 201:
            self.latest = result['turn_id']
        return result

    def turn(self, kind, **fields):
        return self.submit(self.request(kind, **fields))

    def start(self):
        self.turn('start')
        return self.turn('yes')

    def readings(self):
        if self.start()['step'] == 'consent':
            self.turn('yes')
        for _ in range(3):
            self.turn('yes')

    def read(self):
        return self.http(self.detail)


def payloads(detail, *kinds):
    return [event['payload'] for event in detail['events'] if event['payload']['type'] in kinds]


class DialogueTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'dialogue.sqlite3'

    def test_morning_fixture_runs_all_seven_steps(self):
        fixture = json.loads(FIXTURE.read_text(encoding='utf-8'))
        turns = next(case['turns'] for case in fixture['cases'] if case['id'] == 'seven-steps-morning')
        # Map only these synthetic replies; the production boundary takes typed observations, not guesses.
        replies = {
            'हाँ, मैं कमला बोल रही हूँ।': ('yes', {}),
            'हाँ, रोज़ फ़ोन करिए और मेरे जवाब उन्हें बता दीजिए।': ('yes', {}),
            'हाँ, पीली गोली ली थी।': ('yes', {}), 'हाँ, गुलाबी गोली ली थी।': ('yes', {}),
            'नहीं, सफ़ेद गोली नहीं ली।': ('no', {}), 'वह गोली ख़त्म हो गई।': ('missed_reason', {'reason': 'ran_out'}),
            'आज नहीं नापी।': ('no', {}), 'हाँ, नापा था।': ('yes', {}),
            'ऊपर एक सौ तीस, नीचे अस्सी।': ('bp', {'systolic': 130, 'diastolic': 80}),
            'हाँ, दोनों सही हैं।': ('yes', {}), 'नहीं।': ('no', {}), 'मन ठीक था।': ('mood', {'report': 'मन ठीक था।'}),
        }
        with server(self.path) as http:
            call = Call(http)
            result = call.turn('start')
            for turn in turns:
                values = turn.get('values', {})
                if turn['prompt'] == 'readings.bp_read_back':
                    values = {'systolic': '१३०', 'diastolic': '८०'}
                self.assertEqual(result['prompts'], [dialogue.script_line(turn['prompt'], **values)])
                if 'reply' in turn:
                    kind, fields = replies[turn['reply']]
                    result = call.turn(kind, **fields)
            saved = call.read()
            self.assertEqual((saved['outcome'], saved['lifecycle']), ('completed', 'completed'))
            self.assertEqual(http(PATIENT)['consent_script_version'], '1')
            self.assertEqual([(d['routine'], d['response']['status'], d['response']['reason']) for d in saved['doses']], [
                ('before breakfast', 'taken', None), ('after tea', 'taken', None), ('after breakfast', 'missed', 'ran_out'),
            ])
            bp, glucose = saved['readings']
            self.assertEqual((bp['state'], bp['candidate']['systolic'], bp['candidate']['diastolic'], bp['candidate']['unit']),
                             ('confirmed', 130, 80, 'mmHg'))
            self.assertEqual((glucose['state'], glucose['candidate']['value']), ('unmeasured', None))
            self.assertEqual(len(payloads(saved, 'symptom')), 4)
            self.assertEqual(payloads(saved, 'mood')[0]['report'], 'मन ठीक था।')
            self.assertEqual(saved['severity'], 'warning')
            self.assertEqual([a['purpose'] for a in saved['actions']], ['asha_follow_up', 'family_summary'])
            summary = saved['actions'][1]['payload']
            self.assertEqual((summary['due'], summary['doses']), (3, {'taken': 2, 'missed': 1, 'unclear': 0, 'unanswered': 0}))
            self.assertEqual(summary['missed'][0]['reason'], 'ran_out')
            self.assertEqual(summary['readings']['glucose'], {'state': 'unmeasured'})
            self.assertIn('ran_out', http('/api/tasks')[0]['reason'])

    def test_identity_privacy_refusal_and_durable_opt_out(self):
        with server(self.path) as http:
            wrong = Call(http, 21)
            result = wrong.turn('start')
            for forbidden in ('दवा', 'शुगर', 'बीपी', 'सुनीता', 'राकेश'):
                self.assertNotIn(forbidden, ''.join(result['prompts']))
            wrong.submit(wrong.request('mood', report='निजी जानकारी'), 422)
            self.assertEqual(wrong.turn('no')['prompts'], [dialogue.script_line('identity.wrong_person')])
            saved = wrong.read()
            self.assertEqual((saved['outcome'], saved['lifecycle']), ('wrong_person', 'partial'))
            self.assertFalse(payloads(saved, 'consent', 'reading', 'dose', 'mood', 'symptom'))
            self.assertNotIn('निजी जानकारी', json.dumps(saved, ensure_ascii=False))
            self.assertEqual(http(PATIENT)['consent_state'], 'unknown')

            silent = Call(http, 20)
            silent.start()
            for _ in range(3):
                silent.turn('unclear')
            self.assertEqual(silent.read()['outcome'], 'failed')
            self.assertFalse(payloads(silent.read(), 'consent'))
            self.assertEqual(http(PATIENT)['consent_state'], 'unknown')

            refused = Call(http, 22)
            self.assertEqual(refused.start()['step'], 'consent')
            self.assertEqual(refused.turn('no')['prompts'], [dialogue.script_line('consent.declined')])
            saved = refused.read()
            self.assertEqual((saved['lifecycle'], saved['outcome'], saved['actions']), ('partial', 'refused', []))
            self.assertFalse(payloads(saved, 'dose', 'reading', 'symptom', 'mood'))
            self.assertEqual(http(PATIENT)['consent_state'], 'refused')
            later = Call(http, 23)
            later.submit(later.request('start'), 409)
            self.assertEqual(later.read()['events'], [])

        # A separate synthetic patient database tests withdrawal after granted consent.
        with server(self.path.with_name('returning.sqlite3')) as http:
            first = Call(http, 24)
            first.start()
            first.turn('yes')
            first.turn('disconnect')
            returning = Call(http, 25)
            self.assertEqual(returning.start()['step'], 'dose')
            self.assertFalse(payloads(returning.read(), 'consent'))
            self.assertEqual(returning.turn('withdraw')['prompts'], [dialogue.script_line('interruptions.opt_out')])
            saved = returning.read()
            receipt = http(PATIENT)
            self.assertEqual((receipt['consent_state'], receipt['consent_script_version']), ('withdrawn', '1'))
            self.assertIn(receipt['consent_event_id'], {e['id'] for e in saved['events'] if e['payload']['type'] == 'consent'})
            self.assertEqual((saved['outcome'], saved['actions']), ('refused', []))
            self.assertFalse(payloads(saved, 'dose'))
            later = Call(http, 26)
            later.submit(later.request('start'), 409)

    def test_reading_correction_requires_fresh_confirmation_after_restart(self):
        with server(self.path) as http:
            call = Call(http)
            call.readings()
            call.turn('yes')
            first = call.turn('glucose', value=120)
            self.assertIn('१२०', ''.join(first['prompts']))
            stale = call.request('yes')
            correction = call.request('glucose', value=210)
            results = race(lambda _: http(call.detail + '/dialogue', 201, body=correction))
            self.assertTrue(all(result == results[0] for result in results))
            self.assertIn('२१०', ''.join(results[0]['prompts']))
            call.latest = results[0]['turn_id']
            call.submit(stale, 409)
            call.submit(correction | {'observation': {'kind': 'glucose', 'value': 211}}, 409)
            raw = observation('fake', type='reading', kind='glucose', state='candidate', unit='mg/dL', value=210)
            http(call.detail + '/events', 409, body=raw)
            before = call.read()
            self.assertEqual((before['readings'][0]['state'], before['readings'][0]['confirmation_event_id']), ('candidate', None))

        with server(self.path) as http:
            call.http = http
            self.assertEqual(call.read(), before)
            self.assertEqual(call.submit(correction), results[0])
            call.turn('yes')
            saved = call.read()
            events = saved['events']
            old, new = [e for e in events if e['payload']['type'] == 'reading']
            confirmation, = [e for e in events if e['payload']['type'] == 'reading_confirmation']
            self.assertEqual((old['payload']['value'], new['payload']['value'], new['corrects_event_id']), (120, 210, old['id']))
            self.assertEqual(confirmation['payload']['candidate_event_id'], new['id'])
            for candidate, number, before_event in ((old, '१२०', new), (new, '२१०', confirmation)):
                self.assertTrue(any(e['payload']['type'] == 'utterance' and number in e['payload']['text']
                                    for e in events if candidate['sequence'] < e['sequence'] < before_event['sequence']))
            glucose, = saved['readings']
            self.assertEqual((glucose['state'], glucose['confirmation_event_id']), ('confirmed', confirmation['id']))
            self.assertEqual((glucose['candidate']['unit'], glucose['candidate']['context']), ('mg/dL', None))

    def test_bp_fourteen_recognition_failures_and_disconnect(self):
        with server(self.path) as http:
            call = Call(http)
            self.assertEqual(call.start()['step'], 'consent')
            call.turn('unclear')
            self.assertEqual(http(PATIENT)['consent_state'], 'unknown')
            call.turn('yes')
            for index in range(3):
                result = call.turn('yes', confidence=0.79) if index == 0 else call.turn('unclear')
                self.assertEqual(len(payloads(call.read(), 'dose')), int(index == 2))
            self.assertEqual(len(result['prompts']), 2)  # After the third failure the next due dose is asked.
            call.turn('no')
            result = call.turn('medical_question', missed_reason='forgot')
            self.assertIn(dialogue.script_line('interruptions.medical_question'), result['prompts'])
            call.turn('yes')
            call.turn('yes')
            call.turn('glucose', value=120, context='after breakfast')
            call.turn('yes')
            call.turn('yes')
            bp = call.turn('bp', systolic=14)
            self.assertEqual(bp['step'], 'bp_value')
            self.assertEqual(bp['prompts'], [dialogue.script_line('readings.bp_fourteen')])
            pending = call.read()
            self.assertEqual((pending['readings'][0]['candidate']['systolic'], pending['readings'][0]['candidate']['diastolic']), (14, None))
            call.submit(call.request('yes'), 422)
            call.turn('unclear')
            self.assertEqual(call.turn('unclear')['step'], 'dizziness')
            for _ in range(3):
                call.turn('unclear')
            self.assertEqual(call.turn('disconnect')['prompts'], [])
            saved = call.read()
            self.assertEqual((saved['outcome'], saved['lifecycle'], saved['severity']), ('disconnected', 'partial', 'warning'))
            self.assertEqual([d['response']['status'] for d in saved['doses']], ['unclear', 'missed', 'taken'])
            self.assertEqual(saved['doses'][1]['response']['reason'], 'forgot')
            self.assertEqual(saved['readings'][0]['state'], 'unclear')
            self.assertEqual(saved['readings'][1]['candidate']['context'], 'after breakfast')
            self.assertEqual(payloads(saved, 'symptom'), [{'type': 'symptom', 'symptom': 'dizziness', 'reported': None}])
            self.assertEqual([e['reason'] for e in payloads(saved, 'follow_up')], ['unclear', 'medical_question', 'unclear', 'unclear'])

            partial = Call(http, 28)
            partial.readings()
            partial.turn('yes')
            partial.turn('glucose', value=120)
            partial.turn('disconnect')
            saved = partial.read()
            self.assertEqual(saved['readings'][0]['state'], 'candidate')
            self.assertEqual(saved['doses'][0]['response']['status'], 'taken')
            self.assertEqual((saved['outcome'], saved['actions']), ('disconnected', []))

    def test_early_and_post_consent_synthetic_red_interrupt_without_dispatch(self):
        with server(self.path) as http:
            for day, gate in ((22, 'identity'), (23, 'consent'), (24, 'confirm')):
                with self.subTest(gate=gate):
                    call = Call(http, day)
                    call.turn('start')
                    if gate != 'identity':
                        call.turn('yes')
                    if gate == 'confirm':
                        for _ in range(5):  # Consent, three doses, and glucose measured.
                            call.turn('yes')
                        call.turn('glucose', value=120)
                    result = call.turn('red_symptom', symptom='chest_pain')
                    self.assertEqual(result['step'], 'red')
                    key = 'interruptions.red' if gate == 'confirm' else 'interruptions.synthetic_early_red'
                    self.assertEqual(result['prompts'], [dialogue.script_line(key)])
                    saved = call.read()
                    self.assertEqual([(a['purpose'], a['status']) for a in saved['actions']], [('doctor_handoff', 'created')])
                    self.assertEqual(payloads(saved, 'symptom'), [{'type': 'symptom', 'symptom': 'chest_pain', 'reported': True}])
                    if gate == 'confirm':
                        self.assertEqual(saved['readings'][0]['state'], 'candidate')
                    else:
                        self.assertEqual(http(PATIENT)['consent_state'], 'unknown')
                        self.assertFalse(payloads(saved, 'reading', 'dose', 'consent'))
                    call.submit(call.request('yes'), 409)
                    if gate == 'confirm':
                        self.assertEqual(call.turn('withdraw')['step'], 'closed')
                        self.assertEqual(http(PATIENT)['consent_state'], 'withdrawn')
                    else:
                        call.turn('disconnect')

    def test_atomic_hook_receives_ordered_projections_once_and_rolls_back(self):
        now = datetime(2026, 11, 27, 4, tzinfo=timezone.utc)
        records.initialize(self.path)
        with records.connection(self.path, write=True) as db:
            check_in = records.create_check_in(db, 'hook', CreateCheckIn(**BASE), now)

        def handle(key, kind, after=None, hook=None, **fields):
            with records.connection(self.path, write=True) as db:
                return dialogue.handle_turn(db, check_in.id, dialogue.Turn(
                    attempt_id=check_in.initial_attempt_id, key=key, after_turn_id=after,
                    observation={'kind': kind, **fields}), now, on_events=hook)

        started = handle('start', 'start')
        identified = handle('identity', 'yes', started.turn_id)
        received = []

        def hook(db, check_in_id, events):
            received.append(tuple(event.payload.type for event in events))
            self.assertEqual(records.read_patient(db, BASE['patient_id']).consent_state, 'refused')
            self.assertEqual(records.read_check_in(db, check_in_id).outcome, 'refused')

        def fail(db, check_in_id, events):
            hook(db, check_in_id, events)
            raise RuntimeError('routing write failed')

        with records.connection(self.path) as db:
            before = records.read_check_in(db, check_in.id)
        with self.assertRaisesRegex(RuntimeError, 'routing write failed'):
            handle('consent', 'no', identified.turn_id, fail)
        with records.connection(self.path) as db:
            self.assertEqual(records.read_check_in(db, check_in.id), before)
            self.assertEqual(records.read_patient(db, BASE['patient_id']).consent_state, 'unknown')
        accepted = handle('consent', 'no', identified.turn_id, hook)
        self.assertEqual(handle('consent', 'no', identified.turn_id, hook), accepted)
        self.assertEqual(received, [('consent', 'call_outcome'), ('consent', 'call_outcome')])

    def test_hook_can_stop_next_prompt_on_numeric_confirmation(self):
        now = datetime(2026, 11, 27, 4, tzinfo=timezone.utc)
        records.initialize(self.path)
        turn_id = None
        seen = []

        def on_events(db, check_in_id, events):
            confirmations = [event for event in events if event.payload.type == 'reading_confirmation']
            if confirmations:
                reading, = records.read_check_in(db, check_in_id).readings
                seen.append((reading.state, reading.confirmation_event_id))
            return bool(confirmations)  # Stand-in decision, not a duplicate of #9's thresholds.

        with records.connection(self.path, write=True) as db:
            call = records.create_check_in(db, 'hook-red', CreateCheckIn(**BASE), now)
            observations = [{'kind': kind} for kind in ['start', *(['yes'] * 6)]]
            observations += [{'kind': 'glucose', 'value': 410}, {'kind': 'yes'}]
            for index, observation in enumerate(observations):
                response = dialogue.handle_turn(db, call.id, dialogue.Turn(attempt_id=call.initial_attempt_id,
                    key=str(index), after_turn_id=turn_id, observation=observation), now, on_events=on_events)
                turn_id = response.turn_id
                if observation['kind'] == 'glucose':
                    self.assertEqual(response.step, 'glucose_confirm')
                    self.assertEqual(seen, [])
            self.assertEqual((response.step, response.prompts), ('red', [dialogue.script_line('interruptions.red')]))
            saved = records.read_check_in(db, call.id)
            self.assertEqual(seen, [('confirmed', saved.readings[0].confirmation_event_id)])
            self.assertEqual(saved.actions, [])
