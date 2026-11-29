"""Offline Eigi fixtures. No provider or actual recipient is contacted."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import eigi_provider as eigi
import main
import records
from fastapi.testclient import TestClient

AGENT = "a" * 24
CONFIG = {
    "OVOZ_EIGI_ENABLED": "1",
    "EIGI_API_KEY": "fixture-key",
    "EIGI_AGENT_ID": AGENT,
    "OVOZ_OPERATOR_TOKEN": "operator-" + "x" * 32,
    "OVOZ_EIGI_TOOL_TOKEN": "tool-" + "y" * 32,
    "OVOZ_LIVE_ALLOWLIST": "tester=+12025550101",
    "OVOZ_PUBLIC_BASE_URL": "https://voice.example",
    "OVOZ_EIGI_TOOL_READY": "1",
    "OVOZ_DEMO_WORKER": "0",
}
OP = {"Authorization": "Bearer " + CONFIG["OVOZ_OPERATOR_TOKEN"]}
TOOL = {"Authorization": "Bearer " + CONFIG["OVOZ_EIGI_TOOL_TOKEN"]}


class EigiTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "test.db"
        self.addCleanup(patch.stopall)
        patch.object(main, "DATABASE_PATH", self.path).start()
        patch.dict(os.environ, CONFIG, clear=True).start()
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.client.post(
            "/api/live/eigi/roleplay/tester", headers=OP
        ).raise_for_status()
        r = self.client.post(
            "/api/live/eigi/attempts/tester", headers=OP | {"Idempotency-Key": "one"}
        )
        r.raise_for_status()
        self.attempt = r.json()["attempt_id"]
        self.route = "/api/live/eigi/attempts/" + self.attempt
        self.ingress = TestClient(eigi.ingress)
        self.ingress.app.state.eigi_db = self.path
        self.latest = None
        self.serial = 0

    def dispatch(self):
        with patch.object(
            eigi, "api", return_value={"successful_calls": 1}
        ) as provider:
            self.client.post(self.route + "/dispatch", headers=OP).raise_for_status()
            return provider.call_args.args[2]

    def turn(self, kind, **values):
        self.serial += 1
        r = self.ingress.post(
            "/api/providers/eigi/observe",
            headers=TOOL,
            json={
                "attempt_id": self.attempt,
                "session_token": eigi.session_token(eigi.settings(), self.attempt),
                "key": "reply-" + str(self.serial),
                "after_turn_id": self.latest,
                "observation": {"kind": kind, **values},
            },
        )
        r.raise_for_status()
        self.latest = r.json()["turn_id"]
        return r.json()

    def test_lost_response_never_redials_after_restart(self):
        def lost(*args):
            with records.connection(self.path) as db:
                self.assertEqual(
                    db.execute("SELECT phase FROM eigi_calls").fetchone()[0],
                    "reconciling",
                )
            raise eigi.HTTPException(502, "fixture timeout")

        with patch.object(eigi, "api", side_effect=lost) as provider:
            self.assertEqual(
                self.client.post(self.route + "/dispatch", headers=OP).status_code, 502
            )
            self.assertEqual(
                self.client.post(self.route + "/dispatch", headers=OP).status_code, 409
            )
            self.assertEqual(provider.call_count, 1)
        with TestClient(main.app) as restarted:
            self.assertEqual(
                restarted.post(self.route + "/dispatch", headers=OP).status_code, 409
            )
        r = self.client.post(
            "/api/live/eigi/attempts/tester", headers=OP | {"Idempotency-Key": "one"}
        )
        self.assertEqual(r.json(), {"attempt_id": self.attempt, "state": "reconciling"})
        self.assertEqual(
            self.client.post(
                "/api/live/eigi/attempts/tester",
                headers=OP | {"Idempotency-Key": "two"},
            ).status_code,
            409,
        )

    def test_auth_isolation_and_setup_gates(self):
        self.assertEqual(self.client.post(self.route + "/dispatch").status_code, 401)
        with (
            patch.dict(os.environ, {"OVOZ_EIGI_TOOL_READY": "0"}),
            patch.object(eigi, "api") as provider,
        ):
            self.assertEqual(
                self.client.post(self.route + "/dispatch", headers=OP).status_code, 503
            )
            provider.assert_not_called()
        self.dispatch()
        self.assertEqual(self.ingress.get("/api/check-ins").status_code, 404)
        self.assertEqual(self.ingress.get("/openapi.json").status_code, 404)
        self.assertEqual(self.client.get("/api/check-ins?mode=live").json(), [])
        self.assertEqual(self.client.get("/api/patients/tester").status_code, 404)
        body = {
            "attempt_id": self.attempt,
            "session_token": "a" * 64,
            "key": "start",
            "observation": {"kind": "start"},
        }
        self.assertEqual(
            self.ingress.post(
                "/api/providers/eigi/observe", headers=TOOL, json=body
            ).status_code,
            401,
        )
        self.assertEqual(
            self.ingress.post(
                "/api/providers/eigi/observe", headers=OP, json=body
            ).status_code,
            401,
        )

    def test_correction_red_interrupt_and_provider_disconnect(self):
        payload = self.dispatch()
        self.assertEqual(payload["retry"]["max_retries"], 0)
        self.assertTrue(payload["is_test_call"])
        self.assertEqual(self.turn("start")["step"], "identity")
        self.assertEqual(self.turn("yes")["step"], "consent")
        step = self.turn("yes")["step"]
        while step == "dose":
            step = self.turn("yes")["step"]
        self.turn("yes")
        self.turn("glucose", value=120)
        self.turn("glucose", value=210)
        detail = self.client.get(self.route, headers=OP).json()
        self.assertEqual(detail["readings"][0]["state"], "candidate")
        self.turn("yes")
        self.assertEqual(self.turn("red_symptom", symptom="chest_pain")["step"], "red")
        detail = self.client.get(self.route, headers=OP).json()
        self.assertEqual(detail["severity"], "red")
        self.assertEqual(detail["readings"][0]["candidate"]["value"], 210)
        self.assertEqual(detail["readings"][0]["state"], "confirmed")
        self.assertEqual(
            len({a["incident_id"] for a in detail["actions"] if a["incident_id"]}), 1
        )
        call = {
            "conversation_id": "fixture-call",
            "agent_id": AGENT,
            "conversation_type": "TELEPHONY",
            "calling_type": "OUTBOUND",
            "metadata": {"ovoz_attempt_id": self.attempt},
            "conversation_status": "DISCONNECTED",
        }
        with patch.object(eigi, "api", return_value=call):
            for _ in range(2):
                self.client.post(
                    self.route + "/reconcile",
                    headers=OP,
                    json={"conversation_id": "fixture-call"},
                ).raise_for_status()
        detail = self.client.get(self.route, headers=OP).json()
        self.assertEqual(detail["outcome"], "disconnected")
        self.assertEqual(detail["severity"], "red")
        self.assertTrue(all(a["status"] == "created" for a in detail["actions"]))
        self.assertEqual(
            self.client.get("/api/check-ins/" + detail["id"]).status_code, 404
        )

    def test_wrong_conversation_cannot_release_call(self):
        self.dispatch()
        with patch.object(
            eigi, "api", return_value={"conversation_id": "other", "agent_id": AGENT}
        ):
            self.assertEqual(
                self.client.post(
                    self.route + "/reconcile",
                    headers=OP,
                    json={"conversation_id": "other"},
                ).status_code,
                409,
            )
        self.assertEqual(
            self.client.post(self.route + "/dispatch", headers=OP).status_code, 409
        )

    def test_mcp_discovery_and_idempotent_tool_call(self):
        self.dispatch()

        def rpc(method, params):
            r = self.ingress.post(
                "/api/providers/eigi/mcp",
                headers=TOOL,
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            )
            r.raise_for_status()
            return r.json()

        self.assertEqual(
            rpc("initialize", {"protocolVersion": "2025-03-26"})["result"][
                "serverInfo"
            ]["name"],
            "ovoz",
        )
        self.assertEqual(
            rpc("tools/list", {})["result"]["tools"][0]["name"], "ovoz_observe"
        )
        arguments = {
            "attempt_id": self.attempt,
            "session_token": eigi.session_token(eigi.settings(), self.attempt),
            "key": "start",
            "observation": {"kind": "start"},
        }
        self.assertEqual(
            rpc("tools/call", {"name": "ovoz_observe", "arguments": arguments}),
            rpc("tools/call", {"name": "ovoz_observe", "arguments": arguments}),
        )
        self.assertTrue(
            rpc("tools/call", {"name": "ovoz_observe", "arguments": {}})["result"][
                "isError"
            ]
        )

    def test_live_acknowledgement_is_private_and_durable(self):
        self.dispatch()
        self.turn("start")
        self.turn("yes")
        self.turn("yes")
        self.turn("red_symptom", symptom="chest_pain")
        incident = self.client.get("/api/live/eigi/follow-up", headers=OP).json()[
            "incidents"
        ][0]["id"]
        self.assertEqual(self.client.get("/api/incidents").json(), [])
        route = "/api/live/eigi/incidents/" + incident
        self.assertEqual(
            self.client.post(route + "/resolve", headers=OP).status_code, 409
        )
        ack = self.client.post(route + "/acknowledge", headers=OP)
        ack.raise_for_status()
        self.assertEqual(
            ack.json()["acknowledgement"]["actor"], "authorized-test-operator"
        )
        self.client.post(route + "/resolve", headers=OP).raise_for_status()
        with TestClient(main.app) as restarted:
            self.assertIsNotNone(
                restarted.get("/api/live/eigi/follow-up", headers=OP).json()[
                    "incidents"
                ][0]["resolution"]
            )
        self.assertEqual(
            self.client.post("/api/incidents/" + incident + "/acknowledge").status_code,
            404,
        )

    def test_hangup_without_dialogue_is_not_checkin_completion(self):
        self.dispatch()
        call = {
            "conversation_id": "fixture-call",
            "agent_id": AGENT,
            "conversation_type": "TELEPHONY",
            "calling_type": "OUTBOUND",
            "metadata": {"ovoz_attempt_id": self.attempt},
            "conversation_status": "COMPLETED",
        }
        with patch.object(eigi, "api", return_value=call):
            self.client.post(
                self.route + "/reconcile",
                headers=OP,
                json={"conversation_id": "fixture-call"},
            ).raise_for_status()
        self.assertNotEqual(
            self.client.get(self.route, headers=OP).json()["outcome"], "completed"
        )

    def test_disabled_preserves_demo(self):
        with patch.dict(os.environ, {"OVOZ_EIGI_ENABLED": "0"}):
            self.assertEqual(self.client.get("/api/health").status_code, 200)
            self.assertEqual(
                self.client.get("/api/capabilities").json()["live"]["reason"],
                "key not set",
            )
            self.assertEqual(
                self.client.post(self.route + "/dispatch", headers=OP).status_code, 404
            )


if __name__ == "__main__":
    unittest.main()
