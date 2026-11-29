"""Opt-in Plivo control plane. No provider requests, media, or clinical events."""

import hashlib
import hmac
import os
import re
import sqlite3
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

import records

NUMBER = re.compile(r'\+?[1-9][0-9]{6,14}\Z')
KEY = re.compile(r'[A-Za-z0-9_.-]{1,128}\Z')
UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z')
ATTEMPT = re.compile(r'[0-9a-f]{32}\Z')
CALLBACK = '/api/providers/plivo/calls/'
PHASES = {'Ring': (1, 'ringing'), 'StartApp': (2, 'in-progress'), 'Hangup': (3, 'completed')}
STATES = {None: 'reserved', 0: 'reconciling', 1: 'ringing', 2: 'answered', 3: 'ended'}
router = APIRouter(include_in_schema=False)


@dataclass(repr=False)
class Settings:
    public_url: str
    operator_token: bytes
    plivo_token: str
    caller: str
    allowlist: dict[str, str]
    validate_signature: Callable[..., bool]

    def destination(self, patient_id):
        number = self.allowlist.get(patient_id)
        if number is None:
            raise HTTPException(403, 'Destination not authorized')
        return number

    def binding(self, destination):
        return hmac.digest(self.plivo_token.encode(), f'{self.caller}:{destination}'.encode(), 'sha256')


def load_settings():
    if os.getenv('OVOZ_LIVE_BOUNDARY_ENABLED') != '1':
        return None, 'key not set'
    config = [os.getenv('OVOZ_' + name, '') for name in
              ('PUBLIC_BASE_URL', 'OPERATOR_TOKEN', 'PLIVO_AUTH_TOKEN', 'PLIVO_CALLER', 'LIVE_ALLOWLIST')]
    if not all(value.strip() for value in config):
        return None, 'key not set'
    url, operator, token, caller, entries = config
    try:
        parsed = urlsplit(url)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment
                or parsed.username is not None or parsed.password is not None or parsed.port == 0
                or url != f'https://{parsed.netloc}' or not re.fullmatch(r'[A-Za-z0-9.-]+(?::[0-9]+)?', parsed.netloc)
                or not re.fullmatch(r'[A-Za-z0-9_\-]{32,256}', operator) or not NUMBER.fullmatch(caller)):
            raise ValueError
        allowlist = {}
        for entry in entries.split(','):
            patient, number = entry.split('=')
            if not KEY.fullmatch(patient) or patient in allowlist or not NUMBER.fullmatch(number):
                raise ValueError
            allowlist[patient] = number.lstrip('+')
    except ValueError:
        return None, 'invalid live configuration'
    try:
        from plivo.utils import validate_v3_signature
    except ImportError:
        return None, 'provider SDK not installed'
    return Settings(url, operator.encode(), token, caller.lstrip('+'), allowlist, validate_v3_signature), 'dispatch disabled'


def initialize(path: Path):
    with records.connection(path, write=True) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS plivo_intents (
            attempt_id TEXT PRIMARY KEY REFERENCES attempts(id),
            patient_id TEXT NOT NULL REFERENCES demo_patients(id),
            operator_key TEXT NOT NULL UNIQUE, destination_binding BLOB NOT NULL,
            phase INTEGER CHECK (phase BETWEEN 0 AND 3), request_uuid TEXT UNIQUE
        )''')
        db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS plivo_active_patient
            ON plivo_intents(patient_id) WHERE phase IS NULL OR phase < 3''')
        # ponytail: retain nonce digests in this bounded private test; define retention before sustained use.
        db.execute('''CREATE TABLE IF NOT EXISTS plivo_nonces (
            nonce TEXT PRIMARY KEY, delivery_hash BLOB NOT NULL
        )''')
        db.execute('''CREATE TABLE IF NOT EXISTS plivo_streams (
            attempt_id TEXT PRIMARY KEY REFERENCES plivo_intents(attempt_id), stream_id TEXT NOT NULL UNIQUE
        )''')


@asynccontextmanager
async def lifespan(app, path):
    app.state.live_settings, app.state.live_reason = load_settings()
    app.state.live_db = path
    if app.state.live_settings is not None:
        initialize(path)
    yield


def configured(request):
    settings = request.app.state.live_settings
    if settings is None:
        raise HTTPException(404, 'Live boundary unavailable')
    return settings


def one_header(request, name):
    values = request.headers.getlist(name)
    return values[0] if len(values) == 1 else ''


@router.post('/api/live/attempts/{patient_id}', status_code=201)
def reserve(request: Request, patient_id: str):
    settings = configured(request)
    supplied = one_header(request, 'authorization').encode('latin-1')
    if len(supplied) > 263 or not hmac.compare_digest(supplied, b'Bearer ' + settings.operator_token):
        raise HTTPException(401, 'Operator authentication required')
    key = one_header(request, 'idempotency-key')
    if not KEY.fullmatch(key) or not KEY.fullmatch(patient_id):
        raise HTTPException(400, 'Invalid reservation request')
    binding = settings.binding(settings.destination(patient_id))
    now = datetime.now(timezone.utc)
    with records.connection(request.app.state.live_db, write=True) as db:
        prior = db.execute('SELECT * FROM plivo_intents WHERE operator_key = ?', (key,)).fetchone()
        if prior is not None:
            if prior['patient_id'] != patient_id or not hmac.compare_digest(prior['destination_binding'], binding):
                raise HTTPException(409, 'Reservation conflicts with existing attempt')
            return {'attempt_id': prior['attempt_id'], 'state': STATES[prior['phase']]}
        if db.execute('''SELECT 1 FROM plivo_intents WHERE patient_id = ? AND (phase IS NULL OR phase < 3)''',
                      (patient_id,)).fetchone():
            raise HTTPException(409, 'Existing attempt requires reconciliation')
        created = records.create_manual_live_check_in(db, key, patient_id, now)
        db.execute('''INSERT INTO plivo_intents (attempt_id, patient_id, operator_key, destination_binding)
                      VALUES (?, ?, ?, ?)''', (created.initial_attempt_id, patient_id, key, binding))
        return {'attempt_id': created.initial_attempt_id, 'state': 'reserved'}


def claim_dispatch(path: Path, settings: Settings, attempt_id: str) -> None:
    """Commit before a future provider create. No retry after timeout or process failure."""
    with records.connection(path, write=True) as db:
        row = db.execute('''SELECT i.*, p.consent_state, p.synthetic FROM plivo_intents i
            JOIN demo_patients p ON p.id = i.patient_id WHERE i.attempt_id = ?''', (attempt_id,)).fetchone()
        if row is None or row['phase'] is not None:
            raise HTTPException(409, 'Attempt is not dispatchable')
        binding = settings.binding(settings.destination(row['patient_id']))
        if (row['synthetic'] or row['consent_state'] in ('refused', 'withdrawn')
                or not hmac.compare_digest(row['destination_binding'], binding)):
            raise HTTPException(403, 'Destination not authorized')
        db.execute('UPDATE plivo_intents SET phase = 0 WHERE attempt_id = ?', (attempt_id,))


async def callback_form(request):
    if (request.scope['query_string'] or one_header(request, 'content-type').partition(';')[0].lower()
            != 'application/x-www-form-urlencoded'):
        raise HTTPException(400, 'Invalid callback envelope')
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            raise HTTPException(413, 'Callback too large')
        body.extend(chunk)
    try:
        if re.search(rb'%(?![0-9a-fA-F]{2})', body):
            raise ValueError
        pairs = parse_qsl(body.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                          errors='strict', max_num_fields=32)
        form = dict(pairs)
        if not form or len(form) != len(pairs) or any(not KEY.fullmatch(key) for key in form):
            raise ValueError
        return form, hashlib.sha256(body).digest()
    except ValueError:
        raise HTTPException(400, 'Malformed callback form') from None


@router.post(CALLBACK + '{attempt_id}')
async def callback(request: Request, attempt_id: str):
    settings = configured(request)
    nonce = one_header(request, 'x-plivo-signature-v3-nonce')
    signature = one_header(request, 'x-plivo-signature-v3')
    if not KEY.fullmatch(nonce) or not signature or len(signature) > 1024 or not ATTEMPT.fullmatch(attempt_id):
        raise HTTPException(401, 'Callback authentication required')
    path = CALLBACK + attempt_id
    if request.scope.get('raw_path') != path.encode():
        raise HTTPException(400, 'Invalid callback path')
    form, body_hash = await callback_form(request)
    if not settings.validate_signature('POST', settings.public_url + path, nonce, settings.plivo_token, signature, form):
        raise HTTPException(401, 'Invalid callback signature')
    event = form.get('Event')
    call_id, request_id = (form.get(key, '') for key in ('CallUUID', 'RequestUUID'))
    if (event not in PHASES or not UUID.fullmatch(call_id) or not UUID.fullmatch(request_id)
            or form.get('Direction') != 'outbound' or form.get('CallStatus') != PHASES[event][1]):
        raise HTTPException(400, 'Malformed call status')
    await run_in_threadpool(apply_callback, request.app.state.live_db, settings, attempt_id, nonce,
                            hashlib.sha256(path.encode() + body_hash).digest(), form, PHASES[event][0])
    # The answer callback expects XML. Do not authorize a media stream in plan #13.
    return Response('<Response/>' if event == 'StartApp' else '',
                    media_type='text/xml' if event == 'StartApp' else None)


def apply_callback(path, settings, attempt_id, nonce, delivery_hash, form, phase):
    try:
        with records.connection(path, write=True) as db:
            update_call(db, settings, attempt_id, nonce, delivery_hash, form, phase)
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'Provider call binding conflicts') from None


def update_call(db, settings, attempt_id, nonce, delivery_hash, form, phase):
    row = db.execute('''SELECT i.*, a.provider_call_id FROM plivo_intents i
        JOIN attempts a ON a.id = i.attempt_id WHERE i.attempt_id = ?''', (attempt_id,)).fetchone()
    if row is None or row['phase'] is None:
        raise HTTPException(404, 'No dispatched attempt matches callback')
    destination = settings.destination(row['patient_id'])
    to, caller = form.get('To', ''), form.get('From', '')
    if (not NUMBER.fullmatch(to) or not NUMBER.fullmatch(caller)
            or not hmac.compare_digest(row['destination_binding'], settings.binding(destination))
            or to.lstrip('+') != destination or caller.lstrip('+') != settings.caller):
        raise HTTPException(403, 'Callback does not match authorized destination')
    # A valid HTTP retry should get 200, but cannot reapply state. Nonce reuse on another delivery fails.
    prior = db.execute('SELECT delivery_hash FROM plivo_nonces WHERE nonce = ?', (nonce,)).fetchone()
    if prior is not None:
        if not hmac.compare_digest(prior['delivery_hash'], delivery_hash):
            raise HTTPException(409, 'Callback nonce already used')
        return
    call_id, request_id = form['CallUUID'], form['RequestUUID']
    if row['provider_call_id'] not in (None, call_id) or row['request_uuid'] not in (None, request_id):
        raise HTTPException(409, 'Provider call binding conflicts')
    db.execute('INSERT INTO plivo_nonces VALUES (?, ?)', (nonce, delivery_hash))
    if phase > row['phase']:
        db.execute('UPDATE attempts SET provider_call_id = ? WHERE id = ?', (call_id, attempt_id))
        db.execute('UPDATE plivo_intents SET phase = ?, request_uuid = ? WHERE attempt_id = ?',
                   (phase, request_id, attempt_id))
