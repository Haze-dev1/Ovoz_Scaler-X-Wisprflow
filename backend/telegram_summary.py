"""Explicit prototype summaries to one private Telegram chat; never auto-retry sends."""

import json
import os
import re
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError
from urllib.request import Request, build_opener

import follow_up
import records
from fastapi import HTTPException
from record_models import Symptom

PURPOSE = 'telegram_summary'
DEMO_PURPOSE = 'telegram_demo_summary'


def settings():
    """Require opt-in and one server-configured private chat, never a client destination."""
    if os.getenv('OVOZ_TELEGRAM_ENABLED') != '1':
        raise HTTPException(404, 'Telegram sending is off')
    token = os.getenv('TELEGRAM_BOT_TOKEN') or os.getenv('TG_BOT_TOKEN', '')
    chat = os.getenv('OVOZ_TELEGRAM_CHAT_ID', '')
    if not re.fullmatch(r'[0-9]{5,}:[A-Za-z0-9_-]{20,}', token) or not re.fullmatch(r'[1-9][0-9]{0,19}', chat):
        raise HTTPException(503, 'Configure the Telegram bot and authorized private chat')
    return token, chat


def summary(db, detail):
    """Reuse the saved family payload with the same uncertainty and due-dose counts."""
    source = db.execute("""SELECT payload FROM recipient_actions WHERE check_in_id=?
        AND recipient_role='family' AND purpose IN ('family_summary','partial_summary')
        ORDER BY sequence DESC LIMIT 1""", (detail.id,)).fetchone()
    if source:
        return json.loads(source['payload'])
    # Red interruptions may have no family action yet. Use the shared summary builder.
    symptoms = dict.fromkeys((*follow_up.RED_SYMPTOMS, 'dizziness', 'swelling'), 'not_asked')
    for event in detail.events:
        if isinstance(event.payload, Symptom) and event.speaker == 'patient':
            value = event.payload
            symptoms[value.symptom.strip().lower().replace(' ', '_')] = (
                'unclear' if value.reported is None else 'reported' if value.reported else 'denied')
    return follow_up.family_summary(detail, tuple(detail.rule_reasons), symptoms)


def message(payload, severity):
    """Render confirmed numbers and explicit missing data in the prototype notification."""
    counts = payload['doses']
    lines = ['Ovoz prototype — fictional Kamla role-play',
             f"Outcome: {payload.get('outcome') or 'incomplete'} · Urgency: {severity or 'not assessed'}",
             f"Doses: {counts['taken']} of {payload['due']} due doses reported taken; "
             f"{counts['missed']} missed, {counts['unclear']} unclear, {counts['unanswered']} unanswered."]
    for miss in payload.get('missed', []):
        lines.append(f"Missed: {miss['medicine']} ({miss['routine']}) — {miss['reason'] or 'unknown'}")
    for kind, reading in payload.get('readings', {}).items():
        name = 'Blood pressure' if kind == 'bp' else 'Glucose'
        if reading['state'] == 'confirmed':
            number = f"{reading['systolic']}/{reading['diastolic']}" if kind == 'bp' else str(reading['value'])
            lines.append(f"{name}: {number} {reading['unit']} — confirmed")
        else:
            lines.append(f"{name}: {reading['state'].replace('_', ' ')}")
    lines.extend(f"{name.replace('_', ' ')}: {state.replace('_', ' ')}"
                 for name, state in payload.get('symptoms', {}).items())
    if payload.get('reasons'):
        lines.append('Follow-up reasons: ' + ', '.join(payload['reasons']))
    lines.append('Self-reported test data. No diagnosis or medicine changes. This message does not acknowledge a doctor incident.')
    text = '\n'.join(lines)
    if len(text) > 4096:
        raise HTTPException(422, 'Saved summary is too long for Telegram')
    return text


def send_message(token, chat, text):
    """Sanitize provider outcomes; lost or invalid responses remain ambiguous, never delivered."""
    from eigi_provider import NoRedirect

    request = Request('https://api.telegram.org/bot' + token + '/sendMessage',
                      data=json.dumps({'chat_id': chat, 'text': text}).encode(),
                      headers={'Content-Type': 'application/json'})
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            data = json.loads(response.read(65537))
        if data.get('ok') is False:
            return 'failed', None, 'telegram_rejected'
        value = data.get('result', {})
        message_id = value.get('message_id')
        if (data.get('ok') is not True or value.get('chat', {}).get('type') != 'private'
                or str(value.get('chat', {}).get('id')) != chat
                or type(message_id) is not int or message_id <= 0):
            return 'attempted', None, 'telegram_ambiguous'
        return 'attempted', f'telegram:{chat}:{message_id}', None
    except HTTPError as error:
        # Telegram errors and request URLs can contain the token. Never expose their text.
        if 400 <= error.code < 500:
            return 'failed', None, 'telegram_rate_limited' if error.code == 429 else 'telegram_rejected'
        return 'attempted', None, 'telegram_ambiguous'
    except Exception:  # Provider errors must not leak token-bearing URLs or trigger a resend.
        return 'attempted', None, 'telegram_ambiguous'


def result(row):
    """Expose sent versus uncertain state without exposing private provider identifiers."""
    state = 'sent' if row['provider_id'] else 'failed' if row['status'] == 'failed' else 'ambiguous'
    return {'state': state, 'action_key': row['action_key'], 'receipt_verified': False,
            'reason': row['failure_reason']}


def demo_readiness():
    """Report bounded sample sending without exposing bot or recipient configuration."""
    if os.getenv('OVOZ_TELEGRAM_DEMO_ENABLED') != '1':
        return {'available': False, 'reason': 'Sample sending is off; the previous receipt is available in the guide.'}
    try:
        settings()
    except HTTPException:
        return {'available': False, 'reason': 'Telegram bot and authorized private chat are not configured.'}
    return {'available': True, 'reason': 'Send a finished sample to the configured private chat.'}


def dispatch(path, check_in_id):
    """Send a private live result after its caller has passed operator authorization."""
    return _dispatch(path, check_in_id, mode='live', purpose=PURPOSE)


def dispatch_demo(path, check_in_id):
    """Explicit opt-in sends only saved sample scenarios, with no live record access."""
    if os.getenv('OVOZ_TELEGRAM_DEMO_ENABLED') != '1':
        raise HTTPException(404, 'Sample Telegram sending is off')
    return _dispatch(path, check_in_id, mode='demo', purpose=DEMO_PURPOSE)


def _dispatch(path, check_in_id, *, mode, purpose):
    """Commit a durable claim and sample budget atomically before provider network I/O."""
    token, chat = settings()
    clock = datetime.now(UTC)
    at = records.utc_text(clock)
    with records.connection(path, write=True) as db:
        check_in = records.check_in_row(db, check_in_id, mode=mode)
        patient = records.patient_row(db, check_in['patient_id'], mode=mode)
        if patient['consent_state'] != 'granted':
            raise HTTPException(403, 'Consent does not permit this summary')
        detail = records.read_check_in(db, check_in_id, mode=mode)
        if detail.ended_at is None:
            raise HTTPException(409, 'Finish or reconcile the call before sending its summary')
        key = f'{check_in_id}:family:{purpose}'
        prior = db.execute('SELECT * FROM recipient_actions WHERE action_key=?', (key,)).fetchone()
        if prior:
            return result(prior)
        if mode == 'demo':
            if check_in['origin'] != 'scenario':
                raise HTTPException(409, 'Run a sample scenario before sending')
            day = records.utc_text(clock.replace(hour=0, minute=0, second=0, microsecond=0))
            budget = db.execute("SELECT COUNT(*), MAX(created_at) FROM recipient_actions WHERE purpose=? AND created_at>=?",
                                (DEMO_PURPOSE, day)).fetchone()
            if budget[0] >= 10:
                raise HTTPException(429, 'The daily limit of 10 sample Telegram sends has been reached')
            if budget[1] and budget[1] > records.utc_text(clock - timedelta(seconds=15)):
                raise HTTPException(429, 'Wait 15 seconds between new sample Telegram sends')
        payload = summary(db, detail)
        text = message(payload, detail.severity)
        if mode == 'demo':
            text = text.replace('fictional Kamla role-play', 'fictional sample scenario (not a phone call)', 1)
        follow_up.enqueue_action(db, check_in, 'family', purpose, at, payload=payload)
        if mode == 'demo':
            # Sample notifications are explicit sends, never simulated or dispatched by jobs.
            db.execute('DELETE FROM due_jobs WHERE action_key=?', (key,))
        db.execute("UPDATE recipient_actions SET status='attempted' WHERE action_key=?", (key,))
    status, provider_id, failure = send_message(token, chat, text)
    if mode == 'demo' and provider_id:
        # Public sample records must not expose the configured private chat ID.
        provider_id = 'telegram-demo:' + provider_id.rsplit(':', 1)[-1]
    with records.connection(path, write=True) as db:
        db.execute('''UPDATE recipient_actions SET status=?,provider_id=?,failure_reason=?,updated_at=?
            WHERE action_key=? AND status='attempted' AND provider_id IS NULL''',
            (status, provider_id, failure, records.utc_text(datetime.now(UTC)), key))
        return result(db.execute('SELECT * FROM recipient_actions WHERE action_key=?', (key,)).fetchone())
