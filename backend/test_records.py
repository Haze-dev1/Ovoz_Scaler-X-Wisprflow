import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Barrier
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from records import connection


@contextmanager
def server(path):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        host, port = listener.getsockname()
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'main:app', '--fd', str(listener.fileno()), '--log-level', 'warning'],
            cwd=Path(__file__).parent, env=os.environ | {'DATABASE_PATH': str(path), 'OVOZ_DEMO_WORKER': '0'},
            pass_fds=(listener.fileno(),), stderr=subprocess.PIPE, text=True,
        )
    try:
        def http(route, expected=200, *, body=None, key=None):
            headers = {'Content-Type': 'application/json'} if body is not None else {}
            if key is not None:
                headers['Idempotency-Key'] = key
            request = Request(f'http://{host}:{port}{route}', headers=headers,
                              data=json.dumps(body).encode() if body is not None else None)
            try:
                response = urlopen(request, timeout=1)
            except HTTPError as error:
                response = error
            with response:
                result = json.load(response)
                assert response.status == expected, (route, expected, response.status, result)
                return result

        for _ in range(60):
            if process.poll() is not None:
                raise AssertionError(process.stderr.read())
            try:
                http('/api/health')
                break
            except (URLError, TimeoutError):
                time.sleep(.02)
        else:
            raise AssertionError('Backend did not become ready')
        yield http
    finally:
        if process.poll() is None:
            process.terminate()
        _, stderr = process.communicate(timeout=5)
        if stderr:
            print(stderr, file=sys.stderr)


BASE = {'patient_id': 'kamla-devi', 'origin': 'scheduled', 'local_date': '2026-11-27'}
CREATE = '/api/check-ins'
PATIENT = '/api/patients/kamla-devi'


def observation(key, **payload):
    return {'source': 'script', 'source_event_id': key, 'speaker': 'patient',
            'occurred_at': '2026-11-27T09:01:00+05:30', 'payload': payload}


def race(function, count=6):
    barrier = Barrier(count)
    def worker(i):
        barrier.wait(timeout=5)
        return function(i)
    with ThreadPoolExecutor(max_workers=count) as pool:
        return list(pool.map(worker, range(count)))


class RecordsTest(unittest.TestCase):
    def test_fresh_replay_conflicts_and_order_survive_process_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'records.sqlite3'
            with server(path) as http:
                schema = http('/openapi.json')['paths']
                self.assertEqual(schema[CREATE]['post']['parameters'][0]['name'], 'idempotency-key')
                self.assertIn('409', schema[CREATE + '/{check_in_id}/events']['post']['responses'])
                self.assertEqual(http(PATIENT)['consent_state'], 'unknown')
                http(CREATE, 422, body=BASE)
                http(CREATE, 403, body=BASE | {'mode': 'live'}, key='live')
                creates = race(lambda i: http(CREATE, 201, body=BASE, key='daily'))
                created = creates[0]
                self.assertTrue(all(row == created for row in creates))
                http(CREATE, 409, body=BASE, key='second-daily-key')
                http(CREATE, 409, body=BASE | {'local_date': '2026-11-26'}, key='daily')
                http(CREATE, 409, body=BASE | {'mode': 'live'}, key='daily')
                scenario = BASE | {'origin': 'scenario', 'scenario_run_id': 'run-1'}
                other = http(CREATE, 201, body=scenario, key='run-1')
                http(CREATE, 409, body=scenario, key='other-key')
                third = http(CREATE, 201, body=scenario | {'scenario_run_id': 'run-2'}, key='run-2')
                self.assertEqual([row['id'] for row in http(CREATE + '?patient_id=kamla-devi&mode=demo&limit=2&offset=1')],
                                 [other['id'], created['id']])
                self.assertEqual(http(CREATE + '?mode=live'), [])
                http(CREATE + '?limit=101', 422)
                self.assertNotEqual(other['id'], third['id'])
                third_events = CREATE + '/' + third['id'] + '/events'
                accepted = race(lambda i: http(third_events, 201, body=observation(
                    f'utterance-{i}', type='utterance', text='Namaste')))
                self.assertEqual(sorted(row['sequence'] for row in accepted), list(range(1, 7)))

                detail = CREATE + '/' + created['id']
                events = detail + '/events'
                doses = http(detail)['doses']
                self.assertEqual([dose['routine'] for dose in doses], ['before breakfast', 'after tea', 'after breakfast'])
                self.assertTrue(all(dose['response'] is None for dose in doses))
                body = observation('reading', type='reading', kind='glucose', state='candidate', unit='mg/dL', value=120)
                # Equivalent timestamps and omitted/default fields must replay the same immutable result.
                replays = race(lambda i: http(events, 201, body=body if i % 2 else body | {
                    'occurred_at': '2026-11-27T03:31:00Z', 'corrects_event_id': None}))
                first = replays[0]
                self.assertTrue(all(row == first for row in replays))
                self.assertEqual(len(http(detail)['events']), 1)
                http(events, 409, body=body | {'speaker': 'assistant'})
                http(CREATE + '/' + other['id'] + '/events', 201, body=body)
                http(events, 422, body=observation('wrong-attempt', type='utterance', text='Namaste') |
                     {'attempt_id': other['initial_attempt_id']})
                http(events, 422, body=observation('wrong-dose', type='dose', status='taken',
                                                  opportunity_id=http(CREATE + '/' + other['id'])['doses'][0]['id']))
                http(events, 422, body=observation('string-number', type='reading', kind='glucose',
                                                  state='candidate', unit='mg/dL', value='210'))
                http(events, 422, body=observation('unmeasured-zero', type='reading', kind='bp',
                                                  state='unmeasured', unit='mmHg', systolic=0))
                confirming = lambda key, target: observation(key, type='reading_confirmation', candidate_event_id=target)
                original_confirmation = http(events, 201, body=confirming('original-confirmation', first['id']))
                correction = http(events, 201, body=observation('correction', type='reading', kind='glucose',
                                  state='candidate', unit='mg/dL', value=210) | {'corrects_event_id': first['id']})
                self.assertEqual(http(detail)['readings'][0]['state'], 'candidate')
                http(events, 422, body=confirming('stale', first['id']))
                confirm = http(events, 201, body=confirming('corrected-confirmation', correction['id']))
                bp = http(events, 201, body=observation('bp', type='reading', kind='bp',
                                                       state='candidate', unit='mmHg', systolic=14))
                http(events, 422, body=confirming('confirm-bp', bp['id']))
                unclear = http(events, 201, body=observation('unclear-bp', type='reading', kind='bp', state='unclear',
                               unit='mmHg') | {'corrects_event_id': bp['id']})
                http(events, 201, body=observation('unmeasured-bp', type='reading', kind='bp', state='unmeasured',
                     unit='mmHg') | {'corrects_event_id': unclear['id']})
                http(events, 201, body=observation('dose-1', type='dose', opportunity_id=doses[0]['id'],
                                                   status='missed', reason='ran_out'))
                http(events, 201, body=observation('dose-2', type='dose', opportunity_id=doses[1]['id'], status='unclear'))
                http(events, 201, body=observation('consent', type='consent', state='granted', script_version='hi:v1'))
                attempt_id = created['initial_attempt_id']
                http(events, 201, body=observation('started', type='attempt_started') | {'attempt_id': attempt_id})
                http(CREATE + '/' + other['id'] + '/events', 409, body=observation('started', type='attempt_started') |
                     {'attempt_id': other['initial_attempt_id']})
                http(events, 201, body=observation('symptom', type='symptom', symptom='chest pain', reported=True))
                http(events, 201, body=observation('mood', type='mood', report=None))
                http(events, 201, body=observation('ended', type='call_outcome', outcome='disconnected') |
                     {'attempt_id': attempt_id})
                snapshot = http(detail)
                self.assertEqual((snapshot['lifecycle'], snapshot['outcome'], snapshot['severity']), ('partial', 'disconnected', 'red'))
                self.assertEqual(snapshot['attempts'][0]['outcome'], 'disconnected')
                self.assertEqual([action['purpose'] for action in snapshot['actions']], ['asha_follow_up', 'doctor_handoff'])
                self.assertEqual(snapshot['doses'][0]['response']['reason'], 'ran_out')
                self.assertEqual(snapshot['doses'][1]['response']['status'], 'unclear')
                self.assertEqual(snapshot['doses'][2]['response'], None)
                self.assertEqual([r['state'] for r in snapshot['readings']], ['unmeasured', 'confirmed'])
                self.assertEqual(snapshot['readings'][1]['confirmation_event_id'], confirm['id'])
                self.assertEqual(snapshot['readings'][1]['candidate']['value'], 210)
                self.assertEqual(snapshot['events'][0], first)
                self.assertEqual(snapshot['events'][1], original_confirmation)
                self.assertEqual([e['sequence'] for e in snapshot['events']], list(range(1, 15)))
                self.assertEqual(http(PATIENT)['consent_script_version'], 'hi:v1')
                inode = path.stat().st_ino
            with server(path) as http:
                self.assertEqual(path.stat().st_ino, inode)
                self.assertEqual(http(CREATE, 201, body=BASE, key='daily'), created)
                self.assertEqual(http(events, 201, body=body), first)
                http(events, 409, body=body | {'speaker': 'assistant'})
                self.assertEqual(http(detail), snapshot)
                with connection(path) as db:
                    self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
                    self.assertEqual(db.execute('SELECT count(*) FROM check_ins').fetchone()[0], 3)

    def test_upgrade_foundation_preserves_seed_and_migration_is_repeatable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'foundation.sqlite3'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('''CREATE TABLE demo_patients (
                    id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, age INTEGER NOT NULL,
                    location TEXT NOT NULL, timezone TEXT NOT NULL)''')
                db.execute('INSERT INTO demo_patients VALUES (?, ?, ?, ?, ?)',
                           ('kamla-devi', 'Existing fixture', 68, 'Existing location', 'Asia/Kolkata'))
            inode = path.stat().st_ino
            for _ in range(2):
                with server(path) as http:
                    patient = http(PATIENT)
                    self.assertEqual((patient['id'], patient['name'], patient['age'], patient['location']),
                                     ('kamla-devi', 'Existing fixture', 68, 'Existing location'))
                    self.assertEqual(len(patient['recipients']), 3)
                    self.assertEqual(len(patient['dose_schedule']), 4)
                    http(CREATE, 201, body=BASE, key='daily')
                self.assertEqual(path.stat().st_ino, inode)
            with connection(path, write=True) as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 2)
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
                self.assertEqual(db.execute('SELECT count(*) FROM demo_patients').fetchone()[0], 1)
                self.assertEqual(db.execute('SELECT count(*) FROM check_ins').fetchone()[0], 1)
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute('INSERT INTO recipients VALUES (?, ?, ?)', ('missing', 'family', 'Orphan'))


if __name__ == '__main__':
    unittest.main()
