"""Opt-in contract checks; run with the candidate packages, without network access."""

import base64
import hmac
import json
import unittest

from pipecat.frames.frames import EndFrame, InterruptionFrame, OutputAudioRawFrame, StartFrame
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.sarvam.stt import SarvamSTTService
from pipecat.services.sarvam.tts import SarvamTTSService
from plivo.utils import validate_v3_signature

FIXTURE_KEY = "public-fixture-key-not-a-provider-credential"
NONCE = "fixture-nonce"
STREAM_ID = "00000000-0000-4000-8000-000000000001"


def fixture_signature(canonical):
    return base64.b64encode(hmac.digest(FIXTURE_KEY.encode(), canonical.encode(), "sha256")).decode()


class LiveProviderContractTest(unittest.IsolatedAsyncioTestCase):
    def test_plivo_v3_post_and_wss_upgrade(self):
        url = "https://ovoz.example:8443/voice/answer?test=fixture&attempt=demo"
        body = {"Event": "StartApp", "CallUUID": "synthetic-call"}
        signature = fixture_signature(
            "https://ovoz.example:8443/voice/answer?attempt=demo&test=fixture."
            "CallUUIDsynthetic-callEventStartApp.fixture-nonce"
        )
        self.assertTrue(validate_v3_signature("POST", url, NONCE, FIXTURE_KEY, signature, body))
        self.assertFalse(validate_v3_signature("POST", url, NONCE, FIXTURE_KEY, "", body))
        self.assertFalse(validate_v3_signature("POST", url, "other-nonce", FIXTURE_KEY, signature, body))
        self.assertFalse(validate_v3_signature(
            "POST", url, NONCE, FIXTURE_KEY, signature, {**body, "Event": "Hangup"}
        ))
        self.assertFalse(validate_v3_signature(
            "POST", url.replace("https://ovoz.example:8443", "http://backend:8000"),
            NONCE, FIXTURE_KEY, signature, body,
        ))

        wss = "wss://ovoz.example/voice/media?attempt=demo"
        upgrade_signature = fixture_signature(f"{wss}.{NONCE}")
        self.assertTrue(validate_v3_signature("GET", wss, NONCE, FIXTURE_KEY, upgrade_signature))
        self.assertFalse(validate_v3_signature(
            "GET", wss.replace("wss:", "https:"), NONCE, FIXTURE_KEY, upgrade_signature
        ))

    async def test_mulaw_playback_and_barge_in_frames(self):
        serializer = PlivoFrameSerializer(
            STREAM_ID, params=PlivoFrameSerializer.InputParams(auto_hang_up=False)
        )
        await serializer.setup(StartFrame(audio_in_sample_rate=8000, audio_out_sample_rate=8000))
        payload = base64.b64encode(b"\xff" * 160).decode()
        audio = await serializer.deserialize(json.dumps({
            "event": "media", "streamId": STREAM_ID, "media": {"payload": payload},
        }))
        self.assertEqual((audio.sample_rate, audio.num_channels, audio.audio), (8000, 1, bytes(320)))
        play = await serializer.serialize(OutputAudioRawFrame(audio=audio.audio, sample_rate=8000, num_channels=1))
        self.assertEqual(json.loads(play), {
            "event": "playAudio", "streamId": STREAM_ID,
            "media": {"contentType": "audio/x-mulaw", "sampleRate": 8000, "payload": payload},
        })
        clear = await serializer.serialize(InterruptionFrame())
        self.assertEqual(json.loads(clear), {"event": "clearAudio", "streamId": STREAM_ID})
        self.assertIsNone(await serializer.serialize(EndFrame()))

    def test_service_constructors_only(self):
        stt = SarvamSTTService(
            api_key=FIXTURE_KEY, sample_rate=8000, mode="codemix",
            settings=SarvamSTTService.Settings(model="saaras:v4", language="hi-IN"),
        )
        tts = SarvamTTSService(
            api_key=FIXTURE_KEY, sample_rate=8000,
            settings=SarvamTTSService.Settings(
                model="bulbul:v4-flash", voice="ritu_hi_conversation", language="hi-IN", pace=0.9,
            ),
        )
        llm = OpenAILLMService(
            api_key=FIXTURE_KEY, settings=OpenAILLMService.Settings(model="gpt-5.4-mini-2026-03-17"),
        )
        self.assertEqual(stt.settings.model, "saaras:v4")
        self.assertEqual(tts.settings.voice, "ritu_hi_conversation")
        self.assertEqual(llm.settings.model, "gpt-5.4-mini-2026-03-17")


if __name__ == "__main__":
    unittest.main()
