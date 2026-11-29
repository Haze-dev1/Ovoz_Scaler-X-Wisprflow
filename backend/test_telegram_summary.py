"""Telegram prototype checks use invented identities and mocked HTTP only."""

import json
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.error import HTTPError

import records
import telegram_summary as telegram
from fastapi import HTTPException
import test_eigi_analysis as fixture
from fastapi.testclient import TestClient
import main

NORMAL = fixture.NORMAL

TOKEN = '123456:' + 't' * 30
CONFIG = {'OVOZ_TELEGRAM_ENABLED': '1', 'TG_BOT_TOKEN': TOKEN, 'OVOZ_TELEGRAM_CHAT_ID': '1234567'}


class TelegramTest(unittest.TestCase):
    reconcile = fixture.AnalysisReplayTest.reconcile

    def setUp(self):
        """Create a completed fictional live check-in without contacting any provider."""
        fixture.AnalysisReplayTest.setUp(self)
        patch.dict(os.environ, CONFIG).start()
        self.detail = self.reconcile(NORMAL | {'dose_before_breakfast': 'no',
                                             'dose_before_breakfast_reason': 'ran_out',
                                             'glucose_value': 999, 'glucose_confirmed': False})

    def test_saved_summary_and_concurrent_replay_survive_restart(self):
        """One HTTP send covers repeated and concurrent clicks and a fresh database connection."""
        with records.connection(self.path) as db:
            saved = json.loads(db.execute("SELECT payload FROM recipient_actions WHERE purpose='family_summary'").fetchone()[0])
        with patch.object(telegram, 'send_message', return_value=('attempted', 'telegram:1234567:42', None)) as send:
            with ThreadPoolExecutor(max_workers=6) as pool:
                results = list(pool.map(lambda _: telegram.dispatch(self.path, self.detail.id), range(6)))
            self.assertEqual(send.call_count, 1)
            self.assertIn('sent', {r['state'] for r in results})
            _, chat, text = send.call_args.args
            self.assertEqual(chat, CONFIG['OVOZ_TELEGRAM_CHAT_ID'])
            self.assertIn('ran_out', text)
            self.assertIn('Glucose: unclear', text)
            self.assertNotIn('999', text)
            final = telegram.dispatch(self.path, self.detail.id)
            self.assertEqual(final['state'], 'sent')
            self.assertFalse(final['receipt_verified'])
        with records.connection(self.path) as db:
            row = db.execute("SELECT * FROM recipient_actions WHERE purpose='telegram_summary'").fetchone()
            self.assertEqual(json.loads(row['payload']), saved)
            self.assertEqual(row['status'], 'attempted')  # API success is not delivered/read.
            self.assertEqual(row['provider_id'], 'telegram:1234567:42')

    def test_ambiguous_claim_and_explicit_failure_never_resend(self):
        """Timeouts, crashes after claim and explicit rejections remain durable and never redial."""
        with patch.object(telegram, 'send_message', side_effect=RuntimeError('process stopped after claim')) as send:
            with self.assertRaises(RuntimeError):
                telegram.dispatch(self.path, self.detail.id)
            self.assertEqual(telegram.dispatch(self.path, self.detail.id)['state'], 'ambiguous')
            self.assertEqual(send.call_count, 1)
        restarted = subprocess.run([sys.executable, '-c',
            "import sys, telegram_summary as t; t.send_message=lambda *a: (_ for _ in ()).throw(AssertionError('duplicate send')); print(t.dispatch(__import__('pathlib').Path(sys.argv[1]),sys.argv[2])['state'])",
            str(self.path), self.detail.id], cwd=__import__('pathlib').Path(__file__).parent,
            env=os.environ | {'PYTHONPATH': '.'}, capture_output=True, text=True, timeout=10)
        self.assertEqual((restarted.returncode, restarted.stdout.strip()), (0, 'ambiguous'))
        with records.connection(self.path, write=True) as db:
            db.execute("UPDATE recipient_actions SET status='failed',failure_reason='telegram_rate_limited' WHERE purpose='telegram_summary'")
        with patch.object(telegram, 'send_message') as send:
            self.assertEqual(telegram.dispatch(self.path, self.detail.id)['state'], 'failed')
            send.assert_not_called()

    def test_disabled_invalid_chat_and_opt_out_do_not_send(self):
        """Missing config, group destinations and withdrawn consent fail before network I/O."""
        for values, status in [({'OVOZ_TELEGRAM_ENABLED': '0'}, 404),
                               ({'TG_BOT_TOKEN': ''}, 503), ({'OVOZ_TELEGRAM_CHAT_ID': '-123'}, 503)]:
            with self.subTest(values=values), patch.dict(os.environ, values), patch.object(telegram, 'send_message') as send:
                with self.assertRaises(HTTPException) as error:
                    telegram.dispatch(self.path, self.detail.id)
                self.assertEqual(error.exception.status_code, status)
                send.assert_not_called()
        with records.connection(self.path, write=True) as db:
            db.execute("UPDATE demo_patients SET consent_state='withdrawn' WHERE id='tester'")
        with patch.object(telegram, 'send_message') as send:
            with self.assertRaises(HTTPException) as error:
                telegram.dispatch(self.path, self.detail.id)
            self.assertEqual(error.exception.status_code, 403)
            send.assert_not_called()

    def test_private_http_route_rejects_destination_override_and_keeps_voice_poll_isolated(self):
        """Only an authenticated, owned attempt can send; Eigi never polls Telegram actions."""
        import live_alerts
        import eigi_provider as eigi
        with patch.object(main, 'DATABASE_PATH', self.path), patch.dict(os.environ, {'OVOZ_DEMO_WORKER': '0'}):
            with TestClient(main.app) as client:
                route = f'/api/live/eigi/attempts/{self.attempt}/telegram'
                headers = {'Authorization': 'Bearer ' + fixture.CONFIG['OVOZ_OPERATOR_TOKEN']}
                self.assertEqual(client.post(route, json={}).status_code, 401)
                self.assertEqual(client.post(route, headers=headers, json={'chat_id': '999'}).status_code, 422)
                with patch.object(telegram, 'send_message', return_value=('attempted', 'telegram:1234567:7', None)) as send:
                    self.assertEqual(client.post(route, headers=headers, json={}).json()['state'], 'sent')
                    self.assertEqual(client.post(route, headers=headers, json={}).json()['state'], 'sent')
                    self.assertEqual(send.call_count, 1)
                with patch.object(eigi, 'api') as voice:
                    live_alerts.poll(self.path, eigi.settings(), fixture.EVENING)
                    voice.assert_not_called()

    def test_live_records_are_not_available_to_sample_sender(self):
        """Public sample sending cannot read or send a private live call."""
        with patch.dict(os.environ, {'OVOZ_TELEGRAM_DEMO_ENABLED': '1'}), patch.object(telegram, 'send_message') as send:
            with self.assertRaises(HTTPException) as error:
                telegram.dispatch_demo(self.path, self.detail.id)
            self.assertEqual(error.exception.status_code, 404)
            send.assert_not_called()

    def test_transport_success_rejection_timeout_and_wrong_chat(self):
        """HTTP responses are bounded and sanitized; wrong-chat/timeout outcomes are ambiguous."""
        values = [({'ok': True, 'result': {'message_id': 7, 'chat': {'id': 1234567, 'type': 'private'}}}, None),
                  ({'ok': True, 'result': {'message_id': 7, 'chat': {'id': 999, 'type': 'private'}}}, 'telegram_ambiguous'),
                  ({'ok': False, 'description': TOKEN}, 'telegram_rejected')]
        for response, reason in values:
            with self.subTest(reason=reason), patch.object(telegram, 'build_opener') as opener:
                opener.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
                result = telegram.send_message(TOKEN, '1234567', 'fictional')
                self.assertEqual(result[2], reason)
                request = opener.return_value.open.call_args.args[0]
                self.assertNotIn('parse_mode', json.loads(request.data))
                self.assertNotIn(TOKEN, repr(result))
        for error, reason in [(TimeoutError(TOKEN), 'telegram_ambiguous'),
                              (HTTPError('https://secret/' + TOKEN, 429, TOKEN, {}, None), 'telegram_rate_limited'),
                              (HTTPError('https://secret/' + TOKEN, 500, TOKEN, {}, None), 'telegram_ambiguous')]:
            with patch.object(telegram, 'build_opener') as opener:
                opener.return_value.open.side_effect = error
                result = telegram.send_message(TOKEN, '1234567', 'fictional')
                self.assertEqual(result[2], reason)
                self.assertNotIn(TOKEN, repr(result))


if __name__ == '__main__':
    unittest.main()
