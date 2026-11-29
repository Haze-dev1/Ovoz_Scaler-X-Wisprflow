"""Run with the optional Plivo SDK + httpx, on an isolated network."""

import base64
import hmac
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from fastapi import HTTPException
from fastapi.testclient import TestClient

import live_boundary as live
import main
import records

PUBLIC = 'https://voice.example:8443'
FIXTURE_KEY = 'public-fixture-key-not-a-provider-credential'
OPERATOR = 'public-fixture-operator-not-a-real-token'
# NANP fictional-use ranges only. These fixtures never contact a provider.
CALLER = '+12025550100'
DESTINATION = '+12025550101'
CONFIG = dict(OVOZ_LIVE_BOUNDARY_ENABLED='1', OVOZ_PUBLIC_BASE_URL=PUBLIC,
              OVOZ_OPERATOR_TOKEN=OPERATOR, OVOZ_PLIVO_AUTH_TOKEN=FIXTURE_KEY, OVOZ_PLIVO_CALLER=CALLER,
              OVOZ_LIVE_ALLOWLIST=f'tester={DESTINATION},second=+12025550102,kamla-devi=+12025550103')
OP_HEADERS = {'Authorization': 'Bearer ' + OPERATOR, 'Idempotency-Key': 'first-reservation'}
CALL = '00000000-0000-4000-8000-000000000001'
PROVIDER_REQUEST = '00000000-0000-4000-8000-000000000002'


def form(event, **overrides):
    return dict(Event=event, CallStatus=live.PHASES[event][1], Direction='outbound',
                CallUUID=CALL, RequestUUID=PROVIDER_REQUEST, From=CALLER, To=DESTINATION) | overrides


def callback(client, path, event, nonce, *, tamper=False, **overrides):
    fields = form(event, **overrides)
    signed = PUBLIC + path + '?' + ''.join(key + fields[key] for key in sorted(fields)) + '.' + nonce
    signature = base64.b64encode(hmac.digest(FIXTURE_KEY.encode(), signed.encode(), 'sha256')).decode()
    if tamper:
        fields['Direction'] = 'inbound'
    return client.post(path, content=urlencode(fields), headers={
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-Plivo-Signature-V3': signature,
        'X-Plivo-Signature-V3-Nonce': nonce,
    })


class LiveBoundaryHTTPTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / 'fixture.sqlite3'
        db_patch = patch.object(main, 'DATABASE_PATH', self.path)
        db_patch.start()
        self.addCleanup(db_patch.stop)
        records.initialize(self.path)
        with records.connection(self.path, write=True) as db:
            db.executemany('''INSERT INTO demo_patients (id, name, age, location, timezone, synthetic)
                          VALUES (?, 'Fictional tester', 30, 'Fixture', 'Asia/Kolkata', 0)''',
                           [('tester',), ('second',)])

    def test_disabled_and_incomplete_config_preserve_demo(self):
        for config in ({}, {'OVOZ_LIVE_BOUNDARY_ENABLED': '1'}, CONFIG | {'OVOZ_PUBLIC_BASE_URL': 'http://bad.example'}):
            with patch.dict(os.environ, config, clear=True), TestClient(main.app) as client:
                self.assertEqual(client.get('/api/health').status_code, 200)
                self.assertFalse(client.get('/api/capabilities').json()['live']['available'])
                self.assertEqual(client.post('/api/live/attempts/tester', headers=OP_HEADERS).status_code, 404)
                self.assertEqual(client.post(live.CALLBACK + 'a' * 32).status_code, 404)
                self.assertEqual(client.get('/api/patients/tester').status_code, 404)
        with records.connection(self.path) as db:
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name = 'plivo_intents'").fetchone())

    def test_crash_held_without_provider_ids_survives_process_restart(self):
        with patch.dict(os.environ, CONFIG | {'OVOZ_DEMO_WORKER': '0'}, clear=True), TestClient(main.app) as client:
            reserved = client.post('/api/live/attempts/tester', headers=OP_HEADERS)
            self.assertEqual(reserved.status_code, 201)
            attempt = reserved.json()['attempt_id']
        # Separate process exits abruptly after the committed claim (before any provider response).
        child = subprocess.run([sys.executable, '-c', '''
import os, sys
from pathlib import Path
import live_boundary
settings, _ = live_boundary.load_settings()
live_boundary.claim_dispatch(Path(sys.argv[1]), settings, sys.argv[2])
os._exit(73)
''', str(self.path), attempt], env=CONFIG, timeout=10, capture_output=True)
        self.assertEqual(child.returncode, 73, child.stderr.decode(errors='replace'))
        with patch.dict(os.environ, CONFIG | {'OVOZ_DEMO_WORKER': '0'}, clear=True), TestClient(main.app) as client:
            reserved = client.post('/api/live/attempts/tester', headers=OP_HEADERS)
            self.assertEqual(reserved.json(), {'attempt_id': attempt, 'state': 'reconciling'})
            self.assertEqual(client.post('/api/live/attempts/tester', headers=OP_HEADERS | {
                'Idempotency-Key': 'another-key',
            }).status_code, 409)
            with records.connection(self.path) as db:
                row = db.execute('''SELECT phase, request_uuid, provider_call_id, outcome
                    FROM plivo_intents JOIN attempts ON attempts.id = plivo_intents.attempt_id''').fetchone()
                self.assertEqual(tuple(row), (0, None, None, None))
                self.assertEqual(db.execute('SELECT count(*) FROM due_jobs').fetchone()[0], 0)
            path = live.CALLBACK + attempt
            self.assertEqual(callback(client, path, 'Ring', 'late-child-ring').status_code, 200)
            self.assertEqual(client.post('/api/live/attempts/tester', headers=OP_HEADERS).json()['state'], 'ringing')
            self.assertEqual(callback(client, path, 'Hangup', 'late-child-hangup').status_code, 200)
            self.assertEqual(client.post('/api/live/attempts/tester', headers=OP_HEADERS).json()['state'], 'ended')
            with records.connection(self.path) as db:
                self.assertEqual(db.execute('SELECT outcome FROM attempts').fetchone()[0], None)
                self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 0)

    def test_authorized_reservation_and_reconciliation_survive_restart(self):
        with patch.dict(os.environ, CONFIG, clear=True), TestClient(main.app) as client:
            route = '/api/live/attempts/tester'
            self.assertEqual(client.post(route).status_code, 401)
            self.assertEqual(client.post(route, headers=OP_HEADERS | {'Authorization': 'Bearer wrong'}).status_code, 401)
            self.assertEqual(client.post('/api/live/attempts/unlisted', headers=OP_HEADERS).status_code, 403)
            self.assertEqual(client.post('/api/live/attempts/kamla-devi', headers=OP_HEADERS).status_code, 404)
            reserved = client.post(route, headers=OP_HEADERS)
            self.assertEqual(reserved.status_code, 201)
            attempt = reserved.json()['attempt_id']
            path = live.CALLBACK + attempt
            self.assertEqual(client.post(route, headers=OP_HEADERS).json(), reserved.json())
            self.assertEqual(client.post('/api/live/attempts/second', headers=OP_HEADERS).status_code, 409)
            self.assertEqual(callback(client, path, 'Ring', 'before-dispatch').status_code, 404)
            live.claim_dispatch(self.path, main.app.state.live_settings, attempt)

        with patch.dict(os.environ, CONFIG, clear=True), TestClient(main.app) as client:
            self.assertEqual(client.post(route, headers=OP_HEADERS).json()['state'], 'reconciling')
            self.assertEqual(client.post(route, headers=OP_HEADERS | {'Idempotency-Key': 'new-key'}).status_code, 409)
            with self.assertRaises(HTTPException) as denied:
                live.claim_dispatch(self.path, main.app.state.live_settings, attempt)
            self.assertEqual(denied.exception.status_code, 409)
            self.assertEqual(callback(client, path, 'Ring', 'bad-signature', tamper=True).status_code, 401)
            self.assertEqual(callback(client, path, 'Ring', 'bad-destination', To='+12025550199').status_code, 403)
            self.assertEqual(callback(client, path, 'Ring', 'bad-id', CallUUID='broken').status_code, 400)
            headers = {'Content-Type': 'application/x-www-form-urlencoded', 'X-Plivo-Signature-V3': 'fixture',
                       'X-Plivo-Signature-V3-Nonce': 'fixture'}
            self.assertEqual(client.post(path + '?extra=1', content='Event=Ring', headers=headers).status_code, 400)
            self.assertEqual(client.post(path, content='Event=Ring&Event=Hangup', headers=headers).status_code, 400)
            self.assertEqual(client.post(path, content='a' * 4097, headers=headers).status_code, 413)
            self.assertEqual(callback(client, path, 'Hangup', 'hangup').status_code, 200)

        with patch.dict(os.environ, CONFIG, clear=True), TestClient(main.app) as client:
            self.assertEqual(callback(client, path, 'Hangup', 'hangup').status_code, 200)
            self.assertEqual(callback(client, path, 'Hangup', 'fresh-nonce').status_code, 200)
            self.assertEqual(callback(client, path, 'Ring', 'hangup').status_code, 409)
            self.assertEqual(callback(client, path, 'Ring', 'late-ring').status_code, 200)
            answer = callback(client, path, 'StartApp', 'late-answer')
            self.assertEqual((answer.status_code, answer.text), (200, '<Response/>'))
            self.assertEqual(callback(client, path, 'Ring', 'id-conflict', CallUUID=PROVIDER_REQUEST).status_code, 409)
            self.assertEqual(client.post(route, headers=OP_HEADERS).json()['state'], 'ended')
            self.assertEqual(client.get('/api/check-ins').json(), [])
            with records.connection(self.path) as db:
                row = db.execute('SELECT check_in_id, provider_call_id, outcome FROM attempts').fetchone()
                self.assertEqual((row['provider_call_id'], row['outcome']), (CALL, None))
                self.assertEqual(client.get('/api/check-ins/' + row['check_in_id']).status_code, 404)
                self.assertEqual(db.execute('SELECT request_uuid FROM plivo_intents').fetchone()[0], PROVIDER_REQUEST)
                self.assertEqual(db.execute('SELECT count(*) FROM plivo_nonces').fetchone()[0], 4)
                self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
