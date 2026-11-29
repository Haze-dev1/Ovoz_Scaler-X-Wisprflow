"""Explicit sample notification checks; every provider call is mocked."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
import dialogue
import jobs
import main
import records
import telegram_summary as telegram
from record_models import CreateCheckIn

CONFIG = {'OVOZ_STORAGE': 'sqlite', 'OVOZ_DEMO_WORKER': '0', 'OVOZ_TELEGRAM_ENABLED': '1',
          'OVOZ_TELEGRAM_DEMO_ENABLED': '1', 'TG_BOT_TOKEN': '123456:' + 't' * 30,
          'OVOZ_TELEGRAM_CHAT_ID': '1234567'}


class DemoTelegramTest(unittest.TestCase):
    def setUp(self):
        """Seed a real synthetic record store with invented Telegram configuration."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'demo.sqlite3'
        self.env = patch.dict(os.environ, CONFIG, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        records.initialize(self.path)
        self.serial = 0

    def sample(self, *, origin='scenario', finished=True):
        """Drive consent and an interrupted red fixture through the shared dialogue."""
        self.serial += 1
        clock = datetime.now(UTC)
        with records.connection(self.path, write=True) as db:
            key = f'fixture-{self.serial}'
            call = records.create_check_in(db, key, CreateCheckIn(patient_id='kamla-devi',
                local_date=clock.date(), origin=origin, scenario_run_id=key if origin == 'scenario' else None), clock)
            turn = None
            sequence = 0
            def reply(kind, **values):
                nonlocal turn, sequence
                sequence += 1
                turn = dialogue.handle_turn(db, call.id, dialogue.Turn(attempt_id=call.initial_attempt_id,
                    key=f'{key}-{sequence}', after_turn_id=turn.turn_id if turn else None,
                    observation={'kind': kind, **values}), clock, on_events=partial(jobs.on_events, accelerated=False))
                return turn.step
            reply('start')
            if reply('yes') == 'consent':
                reply('yes')
            reply('red_symptom', symptom='chest_pain')
            if finished:
                reply('disconnect')
        return call.id

    def test_concurrent_send_is_durable_and_public_record_hides_chat(self):
        """Atomic claims send once; reload/restart and simulated workers cannot resend."""
        sample = self.sample()
        with patch.object(telegram, 'send_message', return_value=('attempted', 'telegram:1234567:42', None)) as send:
            with ThreadPoolExecutor(max_workers=5) as pool:
                results = list(pool.map(lambda _: telegram.dispatch_demo(self.path, sample), range(5)))
            self.assertEqual(send.call_count, 1)
            self.assertIn('sent', {r['state'] for r in results})
            self.assertIn('fictional sample scenario (not a phone call)', send.call_args.args[2])
            self.assertEqual(telegram.dispatch_demo(self.path, sample)['state'], 'sent')
        jobs.Worker(self.path, lambda: datetime.now(UTC)).tick()
        with records.connection(self.path) as db:
            detail = records.read_check_in(db, sample)
            self.assertNotIn(CONFIG['OVOZ_TELEGRAM_CHAT_ID'], detail.model_dump_json())
            self.assertEqual(db.execute('SELECT COUNT(*) FROM due_jobs WHERE action_key=?',
                                       (f'{sample}:family:{telegram.DEMO_PURPOSE}',)).fetchone()[0], 0)
        code = "import sys,telegram_summary as t;from pathlib import Path;t.send_message=lambda *a:(_ for _ in()).throw(AssertionError('duplicate'));print(t.dispatch_demo(Path(sys.argv[1]),sys.argv[2])['state'])"
        restarted = subprocess.run([sys.executable, '-c', code, str(self.path), sample],
                                   cwd=Path(__file__).parent, env=os.environ | {'PYTHONPATH': '.'},
                                   capture_output=True, text=True, timeout=10)
        self.assertEqual((restarted.returncode, restarted.stdout.strip()), (0, 'sent'))

    def test_ambiguous_claim_never_retries(self):
        """An interrupted process remains held across subsequent requests."""
        sample = self.sample()
        with patch.object(telegram, 'send_message', side_effect=RuntimeError('process stopped')) as send:
            with self.assertRaises(RuntimeError):
                telegram.dispatch_demo(self.path, sample)
            self.assertEqual(telegram.dispatch_demo(self.path, sample)['state'], 'ambiguous')
            self.assertEqual(send.call_count, 1)

    def test_origin_completion_and_opt_in_are_required(self):
        """Manual/in-progress records and disabled or missing settings never contact Telegram."""
        manual, unfinished = self.sample(origin='manual'), self.sample(finished=False)
        with patch.object(telegram, 'send_message') as send:
            for sample in (manual, unfinished):
                with self.assertRaises(HTTPException) as error:
                    telegram.dispatch_demo(self.path, sample)
                self.assertEqual(error.exception.status_code, 409)
            for env, status in [({'OVOZ_TELEGRAM_DEMO_ENABLED': '0'}, 404), ({'TG_BOT_TOKEN': ''}, 503)]:
                with patch.dict(os.environ, env):
                    self.assertFalse(telegram.demo_readiness()['available'])
                    with self.assertRaises(HTTPException) as error:
                        telegram.dispatch_demo(self.path, manual)
                    self.assertEqual(error.exception.status_code, status)
            send.assert_not_called()

    def test_budget_and_cooldown_apply_before_new_claim(self):
        """New runs cannot bypass the shared send budget; existing outcomes still replay."""
        first, second = self.sample(), self.sample()
        with patch.object(telegram, 'send_message', return_value=('attempted', 'telegram:1234567:42', None)) as send:
            telegram.dispatch_demo(self.path, first)
            with self.assertRaises(HTTPException) as error:
                telegram.dispatch_demo(self.path, second)
            self.assertEqual(error.exception.status_code, 429)
            extras = [self.sample() for _ in range(9)]
            with records.connection(self.path, write=True) as db:
                row = db.execute('SELECT * FROM recipient_actions WHERE purpose=?', (telegram.DEMO_PURPOSE,)).fetchone()
                for i, sample in enumerate(extras):
                    db.execute('''INSERT INTO recipient_actions
                        (action_key,check_in_id,patient_id,recipient_role,purpose,mode,status,created_at,updated_at,payload)
                        VALUES (?,?,?,?,?,'demo','attempted',?,?,?)''',
                        (f'budget-{i}', sample, row['patient_id'], 'family', telegram.DEMO_PURPOSE,
                         row['created_at'], row['updated_at'], '{}'))
            with self.assertRaises(HTTPException) as error:
                telegram.dispatch_demo(self.path, second)
            self.assertIn('daily limit', error.exception.detail)
            self.assertEqual(telegram.dispatch_demo(self.path, first)['state'], 'sent')
            self.assertEqual(send.call_count, 1)

    def test_http_rejects_client_destinations_and_has_no_operator_requirement(self):
        """Only an empty send intent is accepted; target/message stay on the server."""
        sample = self.sample()
        with patch.object(main, 'DATABASE_PATH', self.path), TestClient(main.app) as client:
            route = f'/api/demo/telegram/{sample}'
            self.assertTrue(client.get('/api/capabilities').json()['telegram_demo']['available'])
            self.assertEqual(client.post(route, json={'chat_id': '999', 'text': 'override'}).status_code, 422)
            with patch.object(telegram, 'send_message', return_value=('failed', None, 'telegram_rejected')) as send:
                self.assertEqual(client.post(route, json={}).json()['state'], 'failed')
                self.assertEqual(client.post(route, json={}).json()['state'], 'failed')
                self.assertEqual(send.call_count, 1)


if __name__ == '__main__':
    unittest.main()
