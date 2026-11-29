"""Signed media and shared dialogue/routing checks. All speech observations are invented."""

import base64
import hmac
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

import dialogue
import live_boundary as live
import main
import records
from live_boundary_http import CALL, CONFIG, FIXTURE_KEY, OP_HEADERS, PUBLIC, callback
from live_media import CODEC, MEDIA, MediaSession

ACCOUNT = 'fixture-account'
STREAM = '00000000-0000-4000-8000-000000000010'
NOW = datetime(2026, 11, 28, 3, 30, tzinfo=timezone.utc)


class OfflineMediaTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / 'voice.sqlite3'
        self.enterContext(patch.object(main, 'DATABASE_PATH', self.path))
        self.enterContext(patch.dict(os.environ, CONFIG | {'OVOZ_DEMO_WORKER': '0'}, clear=True))
        records.initialize(self.path)
        with records.connection(self.path, write=True) as db:
            db.execute("""INSERT INTO demo_patients (id,name,age,location,timezone,synthetic)
                       VALUES ('tester','Fictional tester',30,'Fixture','Asia/Kolkata',0)""")
            db.execute("INSERT INTO recipients SELECT 'tester', role, name FROM recipients WHERE patient_id='kamla-devi'")
            db.execute("INSERT INTO prescriptions VALUES ('fixture-dose','tester','Fixture medicine','peeli goli')")
            db.execute("INSERT INTO dose_times VALUES ('fixture-dose','00:00','before breakfast')")
        self.client = self.enterContext(TestClient(main.app))
        result = self.client.post('/api/live/attempts/tester', headers=OP_HEADERS)
        self.assertEqual(result.status_code, 201)
        self.attempt = result.json()['attempt_id']
        self.path_callback = live.CALLBACK + self.attempt
        self.settings = main.app.state.live_settings
        self.start = dict(callId=CALL, streamId=STREAM, accountId=ACCOUNT, tracks=['inbound'], mediaFormat=CODEC)

    def answered(self):
        live.claim_dispatch(self.path, self.settings, self.attempt)
        self.assertEqual(callback(self.client, self.path_callback, 'StartApp', 'answered').status_code, 200)

    async def open(self, *, nonce='media-nonce', signature=None, **changes):
        uri = PUBLIC.replace('https://', 'wss://') + MEDIA + self.attempt
        if signature is None:
            signature = base64.b64encode(hmac.digest(FIXTURE_KEY.encode(), f'{uri}.{nonce}'.encode(), 'sha256')).decode()
        return await MediaSession.open(self.path, self.settings, attempt_id=self.attempt, nonce=nonce,
                                       signature=signature, account_id=ACCOUNT, start=json.dumps({
                                           'event': 'start', 'sequenceNumber': 1, 'start': self.start | changes,
                                       }))

    def turn(self, session, previous, kind, **fields):
        self.index = getattr(self, 'index', 0) + 1
        turn = dialogue.Turn(attempt_id=self.attempt, key=f'fixture-{self.index}',
                             after_turn_id=previous.turn_id if previous else None,
                             observation={'kind': kind, **fields})
        result = session.turn(turn, NOW)
        self.assertEqual(session.turn(turn, NOW), result)
        return result

    def detail(self, session):
        with records.connection(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM due_jobs').fetchone()[0], 0)
            return records.read_check_in(db, session.check_in_id, mode='live')

    async def test_authentication_binding_audio_and_no_public_ingress(self):
        self.assertEqual(self.client.get(MEDIA + self.attempt).status_code, 404)
        with self.assertRaises(HTTPException) as error:
            await self.open()
        self.assertEqual(error.exception.status_code, 409)
        self.answered()
        for kwargs, status in (({'signature': 'invalid'}, 401), ({'callId': STREAM}, 409),
                               ({'accountId': 'wrong'}, 400), ({'mediaFormat': {'sampleRate': 16000}}, 400)):
            with self.assertRaises(HTTPException) as error:
                await self.open(**kwargs)
            self.assertEqual(error.exception.status_code, status)
        session = await self.open()
        for nonce in ('media-nonce', 'new-nonce'):
            with self.assertRaises(HTTPException) as error:
                await self.open(nonce=nonce)
            self.assertEqual(error.exception.status_code, 409)
        payload = base64.b64encode(b'\xff' * 160).decode()
        frame = dict(event='media', streamId=STREAM, sequenceNumber=2, media=dict(track='inbound', payload=payload))
        invalid = frame | {'media': {'track': 'inbound', 'payload': 'not base64'}}
        with self.assertRaises(HTTPException):
            await session.receive_audio(json.dumps(invalid))
        audio = await session.receive_audio(json.dumps(frame))
        self.assertEqual(audio.audio, bytes(320))
        self.assertEqual(json.loads(await session.playback(audio.audio))['media']['payload'], payload)
        self.assertEqual(json.loads(await session.interrupt()), {'event': 'clearAudio', 'streamId': STREAM})
        with self.assertRaises(HTTPException):
            await session.receive_audio(json.dumps(frame))

    async def test_early_red_suppressed_then_post_consent_red_and_disconnect(self):
        self.answered()
        session = await self.open()
        result = self.turn(session, None, 'start')
        result = self.turn(session, result, 'red_symptom', symptom='chest_pain')
        self.assertEqual(result.step, 'identity')
        result = self.turn(session, result, 'yes')
        result = self.turn(session, result, 'red_symptom', symptom='chest_pain')
        self.assertEqual(result.step, 'consent')
        result = self.turn(session, result, 'yes')
        self.assertFalse(any(event.payload.type == 'symptom' for event in self.detail(session).events))
        self.assertIsNone(self.detail(session).severity)
        result = self.turn(session, result, 'yes')  # due dose
        result = self.turn(session, result, 'yes')  # glucose measured
        result = self.turn(session, result, 'glucose', value=120)
        result = self.turn(session, result, 'glucose', value=210)
        before = self.detail(session)
        self.assertEqual(before.readings[0].state, 'candidate')
        self.assertEqual(before.readings[0].candidate.value, 210)
        self.assertIsNone(before.outcome)
        result = self.turn(session, result, 'red_symptom', symptom='chest_pain')
        self.assertEqual(result.step, 'red')
        current = self.detail(session)
        self.assertEqual((current.severity, current.outcome), ('red', None))
        self.assertEqual([(a.mode, a.status) for a in current.actions], [('live', 'created')])
        self.assertEqual(callback(self.client, self.path_callback, 'Hangup', 'after-red').status_code, 200)
        self.assertIsNone(self.detail(session).outcome)
        self.turn(session, result, 'disconnect')
        current = self.detail(session)
        self.assertEqual((current.lifecycle, current.outcome, current.severity), ('partial', 'disconnected', 'red'))
        self.assertEqual(current.readings[0].state, 'candidate')
        self.assertEqual(self.client.get('/api/incidents').json(), [])
        public_path = '/api/check-ins/' + session.check_in_id
        self.assertEqual(self.client.get(public_path).status_code, 404)
        public_event = {'source': 'script', 'source_event_id': 'fixture', 'speaker': 'patient',
                        'occurred_at': NOW.isoformat(), 'payload': {'type': 'utterance', 'text': 'fixture'}}
        self.assertEqual(self.client.post(public_path + '/events', json=public_event).status_code, 404)

    async def test_seven_step_fixture_only_explicitly_confirmed_revision(self):
        self.answered()
        session = await self.open()
        result = None
        for kind, fields in [('start', {}), ('yes', {}), ('yes', {}), ('no', {}),
                             ('missed_reason', {'reason': 'ran_out'}), ('yes', {}),
                             ('glucose', {'value': 120}), ('glucose', {'value': 210}),
                             ('yes', {}), ('no', {}), *[('no', {})] * 4, ('mood', {'report': 'ठीक था'})]:
            result = self.turn(session, result, kind, **fields)
        current = self.detail(session)
        self.assertEqual((result.step, current.outcome, current.severity), ('closed', 'completed', 'warning'))
        glucose = next(reading for reading in current.readings if reading.kind == 'glucose')
        self.assertEqual((glucose.state, glucose.candidate.value), ('confirmed', 210))
        self.assertEqual(current.doses[0].response.reason, 'ran_out')
        self.assertEqual({(a.recipient_role, a.status) for a in current.actions}, {('asha', 'created'), ('family', 'created')})
