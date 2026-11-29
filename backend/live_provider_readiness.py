"""Read-only Plivo preflight for a private operator process."""

import base64
import http.client
import json
import os
import re
from contextlib import closing

import live_boundary

PLIVO_HOST = 'api.plivo.com'
RESPONSE_LIMIT = 16_384


def read_plivo(path: str, authorization: str) -> tuple[str, dict[str, object]]:
    try:
        # A fixed HTTPS connection does not follow redirects or forward credentials to another host.
        with closing(http.client.HTTPSConnection(PLIVO_HOST, timeout=5)) as connection:
            connection.request('GET', path, headers={'Authorization': authorization, 'Accept': 'application/json'})
            with connection.getresponse() as response:
                if response.status in (401, 403):
                    return 'denied', {}
                if response.status == 404:
                    return 'not found', {}
                if response.status != 200:
                    return 'unavailable', {}
                body = response.read(RESPONSE_LIMIT + 1)
    except (OSError, http.client.HTTPException):
        return 'unavailable', {}
    if len(body) > RESPONSE_LIMIT:
        return 'invalid response', {}
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        return 'invalid response', {}
    return ('ok', data) if isinstance(data, dict) else ('invalid response', {})


def readiness() -> dict[str, str]:
    settings, reason = live_boundary.load_settings()
    result = {'configuration': 'valid' if settings else reason, 'account_access': 'not checked',
              'caller_number': 'not checked', 'dispatch': 'disabled'}
    if settings is None:
        return result

    auth_id = os.getenv('OVOZ_PLIVO_AUTH_ID', '')
    if not auth_id:
        result['account_access'] = 'auth ID not set'
        return result
    if not re.fullmatch(r'[A-Za-z0-9]{1,128}', auth_id):
        result['account_access'] = 'invalid auth ID'
        return result

    credentials = base64.b64encode(f'{auth_id}:{settings.plivo_token}'.encode('utf-8')).decode('ascii')
    authorization = f'Basic {credentials}'
    base = f'/v1/Account/{auth_id}/'
    status, account = read_plivo(base, authorization)
    if status == 'ok':
        status = 'verified' if account.get('auth_id') == auth_id else 'invalid response'
    result['account_access'] = status
    if status != 'verified':
        return result

    status, caller = read_plivo(f'{base}Number/{settings.caller}/', authorization)
    if status == 'ok':
        number = caller.get('number')
        voice = caller.get('voice_enabled')
        if not isinstance(number, str) or number.removeprefix('+') != settings.caller or not isinstance(voice, bool):
            status = 'invalid response'
        else:
            status = 'listed with voice' if voice else 'listed without voice'
    result['caller_number'] = status
    return result


if __name__ == '__main__':
    report = readiness()
    print(json.dumps(report))
    raise SystemExit(0 if report['caller_number'] == 'listed with voice' else 1)
