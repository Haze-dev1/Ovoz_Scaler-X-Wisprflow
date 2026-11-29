"""Offline Plivo media adapter. No ASGI route or network client is registered here."""

import base64
import binascii
import hashlib
import hmac
import json
from datetime import datetime
from functools import partial

from fastapi import HTTPException

import dialogue
import follow_up
import live_boundary as plivo
import records

MEDIA = '/api/providers/plivo/media/'
CODEC = {'encoding': 'audio/x-mulaw', 'sampleRate': 8000}


def parse_frame(raw):
    if not isinstance(raw, str) or len(raw) > 8192:
        raise HTTPException(400, 'Invalid media frame')
    try:
        frame = json.loads(raw)
    except (ValueError, RecursionError):
        raise HTTPException(400, 'Invalid media frame') from None
    if not isinstance(frame, dict):
        raise HTTPException(400, 'Invalid media frame')
    return frame


class MediaSession:
    """One authenticated stream bound to one shared attempt. Observations come from selected speech turns."""

    @classmethod
    async def open(cls, db_path, settings, *, attempt_id, nonce, signature, account_id, start):
        if (settings is None or not plivo.ATTEMPT.fullmatch(attempt_id) or not plivo.KEY.fullmatch(nonce)
                or not signature or len(signature) > 1024):
            raise HTTPException(401, 'Media authentication required')
        path = MEDIA + attempt_id
        uri = 'wss://' + settings.public_url.removeprefix('https://') + path
        if not settings.validate_signature('GET', uri, nonce, settings.plivo_token, signature):
            raise HTTPException(401, 'Invalid media signature')
        frame = parse_frame(start)
        data = frame.get('start')
        if (frame.get('event') != 'start' or type(frame.get('sequenceNumber')) is not int
                or frame['sequenceNumber'] != 1 or not isinstance(data, dict)
                or not isinstance(data.get('streamId'), str) or not plivo.UUID.fullmatch(data['streamId'])
                or data.get('accountId') != account_id
                or not plivo.KEY.fullmatch(account_id) or data.get('tracks') != ['inbound']
                or data.get('mediaFormat') != CODEC):
            raise HTTPException(400, 'Invalid media start')
        from pipecat.frames.frames import StartFrame
        from pipecat.serializers.plivo import PlivoFrameSerializer

        stream_id = data['streamId']
        serializer = PlivoFrameSerializer(stream_id, params=PlivoFrameSerializer.InputParams(auto_hang_up=False))
        await serializer.setup(StartFrame(audio_in_sample_rate=8000, audio_out_sample_rate=8000))
        with records.connection(db_path, write=True) as db:
            row = db.execute('''SELECT i.*, a.check_in_id, a.provider_call_id, p.consent_state
                FROM plivo_intents i JOIN attempts a ON a.id = i.attempt_id
                JOIN demo_patients p ON p.id = i.patient_id WHERE i.attempt_id = ?''', (attempt_id,)).fetchone()
            if (row is None or row['phase'] != 2 or row['provider_call_id'] != data.get('callId')
                    or row['consent_state'] in ('refused', 'withdrawn')):
                raise HTTPException(409, 'No authorized answered attempt')
            binding = settings.binding(settings.destination(row['patient_id']))
            if not hmac.compare_digest(row['destination_binding'], binding):
                raise HTTPException(403, 'Destination authorization changed')
            if db.execute('SELECT 1 FROM plivo_nonces WHERE nonce = ?', (nonce,)).fetchone() or not db.execute(
                'INSERT INTO plivo_streams VALUES (?, ?) ON CONFLICT DO NOTHING', (attempt_id, stream_id)
            ).rowcount:
                raise HTTPException(409, 'Media stream already used')
            db.execute('INSERT INTO plivo_nonces VALUES (?, ?)', (nonce, hashlib.sha256(path.encode()).digest()))
        return cls(db_path, attempt_id, row['check_in_id'], stream_id, serializer)

    def __init__(self, path, attempt_id, check_in_id, stream_id, serializer):
        self.path, self.attempt_id, self.check_in_id = path, attempt_id, check_in_id
        self.stream_id, self.serializer, self.sequence = stream_id, serializer, 1

    async def receive_audio(self, raw):
        frame = parse_frame(raw)
        sequence, media = frame.get('sequenceNumber'), frame.get('media')
        if (frame.get('event') != 'media' or frame.get('streamId') != self.stream_id
                or type(sequence) is not int or sequence <= self.sequence
                or not isinstance(media, dict) or media.get('track') != 'inbound'):
            raise HTTPException(400, 'Invalid media envelope')
        payload = media.get('payload')
        try:
            valid_audio = isinstance(payload, str) and 0 < len(base64.b64decode(payload, validate=True)) <= 1600
        except (ValueError, binascii.Error):
            valid_audio = False
        if not valid_audio:
            raise HTTPException(400, 'Invalid media payload')
        self.sequence = sequence
        return await self.serializer.deserialize(raw)

    async def interrupt(self):
        from pipecat.frames.frames import InterruptionFrame

        return await self.serializer.serialize(InterruptionFrame())

    async def playback(self, pcm):
        from pipecat.frames.frames import OutputAudioRawFrame

        return await self.serializer.serialize(OutputAudioRawFrame(audio=pcm, sample_rate=8000, num_channels=1))

    def turn(self, turn: dialogue.Turn, now: datetime):
        """Application-owned turn seam, not a wire message or a model-callable tool."""
        if turn.attempt_id != self.attempt_id:
            raise HTTPException(403, 'Turn belongs to another attempt')
        with records.connection(self.path, write=True) as db:
            phase = db.execute('SELECT phase FROM plivo_intents WHERE attempt_id = ?', (self.attempt_id,)).fetchone()
            if phase is None or not (phase['phase'] == 2 or
                                     (phase['phase'] == 3 and turn.observation.kind == 'disconnect')):
                raise HTTPException(409, 'Media attempt is not active')
            hook = partial(follow_up.route_events, mode='live', accelerated=False)
            return dialogue.handle_turn(db, self.check_in_id, turn, now, mode='live', on_events=hook)
