"""Readiness fixtures use fictional credentials and an in-process HTTPS transport."""

import base64
import json
import os
import unittest
from unittest.mock import MagicMock, patch

import live_boundary
import live_provider_readiness as preflight

AUTH_ID = 'MAFixtureOnly'
AUTH_TOKEN = 'fixture-token-not-a-provider-secret'
CALLER = '12025550100'
BASE = f'/v1/Account/{AUTH_ID}/'


def response(status, payload):
    result = MagicMock()
    result.status = status
    result.read.return_value = json.dumps(payload).encode()
    result.__enter__.return_value = result
    return result


class ProviderReadinessTest(unittest.TestCase):
    def setUp(self):
        settings = live_boundary.Settings(public_url='https://voice.example', operator_token=b'fixture-operator',
                                          plivo_token=AUTH_TOKEN, caller=CALLER, allowlist={},
                                          validate_signature=MagicMock())
        self.settings = self.enterContext(
            patch.object(live_boundary, 'load_settings', return_value=(settings, 'dispatch disabled')))
        self.connect = self.enterContext(patch.object(preflight.http.client, 'HTTPSConnection'))
        self.connection = self.connect.return_value

    def test_missing_or_invalid_configuration_stops_before_network(self):
        for auth_id, expected in (('', 'auth ID not set'), ('invalid/identifier', 'invalid auth ID')):
            with self.subTest(auth_id=auth_id), patch.dict(os.environ, OVOZ_PLIVO_AUTH_ID=auth_id, clear=True):
                self.assertEqual(preflight.readiness()['account_access'], expected)
        self.settings.return_value = (None, 'key not set')
        with patch.dict(os.environ, OVOZ_PLIVO_AUTH_ID=AUTH_ID, clear=True):
            self.assertEqual(preflight.readiness(), {'configuration': 'key not set', 'account_access': 'not checked',
                                                     'caller_number': 'not checked', 'dispatch': 'disabled'})
        self.connect.assert_not_called()

    def test_verified_preflight_reports_only_statuses_after_two_read_requests(self):
        account = response(200, {'auth_id': AUTH_ID, 'name': 'Fictional owner'})
        caller = response(200, {'number': f'+{CALLER}', 'voice_enabled': True})
        self.connection.getresponse.side_effect = [account, caller]
        with patch.dict(os.environ, OVOZ_PLIVO_AUTH_ID=AUTH_ID, clear=True):
            self.assertEqual(preflight.readiness(), {'configuration': 'valid', 'account_access': 'verified',
                                                     'caller_number': 'listed with voice', 'dispatch': 'disabled'})
        expected = 'Basic ' + base64.b64encode(f'{AUTH_ID}:{AUTH_TOKEN}'.encode()).decode('ascii')
        requests = self.connection.request.call_args_list
        self.assertEqual([call.args for call in requests], [('GET', BASE), ('GET', f'{BASE}Number/{CALLER}/')])
        self.assertTrue(all(call.kwargs['headers']['Authorization'] == expected for call in requests))
        self.connect.assert_called_with('api.plivo.com', timeout=5)
        self.assertEqual(self.connection.close.call_count, 2)

    def test_account_failures_do_not_attempt_number_lookup(self):
        oversized = response(200, {})
        oversized.read.return_value = b'x' * (preflight.RESPONSE_LIMIT + 1)
        invalid_json = response(200, {})
        invalid_json.read.return_value = b'not JSON'
        for reply, expected in ((response(401, {}), 'denied'), (response(301, {}), 'unavailable'),
                                (response(200, {'auth_id': 'other'}), 'invalid response'),
                                (oversized, 'invalid response'), (invalid_json, 'invalid response'),
                                (TimeoutError(), 'unavailable')):
            with self.subTest(status=expected), patch.dict(os.environ, OVOZ_PLIVO_AUTH_ID=AUTH_ID, clear=True):
                self.connection.request.reset_mock()
                self.connection.getresponse.side_effect = [reply]
                report = preflight.readiness()
                self.assertEqual((report['account_access'], report['caller_number']), (expected, 'not checked'))
                self.connection.request.assert_called_once()

    def test_caller_checks_preserve_verified_account_status(self):
        for status, payload, expected in (
            (404, {}, 'not found'),
            (200, {'number': CALLER, 'voice_enabled': False}, 'listed without voice'),
            (200, {'number': '12025550101', 'voice_enabled': True}, 'invalid response'),
        ):
            with self.subTest(status=expected), patch.dict(os.environ, OVOZ_PLIVO_AUTH_ID=AUTH_ID, clear=True):
                self.connection.getresponse.side_effect = [response(200, {'auth_id': AUTH_ID}), response(status, payload)]
                report = preflight.readiness()
                self.assertEqual((report['account_access'], report['caller_number']), ('verified', expected))
