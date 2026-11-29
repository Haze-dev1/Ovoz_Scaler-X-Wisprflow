"""Post-call analysis replay: a prompt-only Eigi call becomes saved Ovoz facts. No provider is contacted."""

import os
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import eigi_provider as eigi
import records
from fastapi import HTTPException
from starlette.datastructures import Headers

AGENT = "a" * 24
CONFIG = {
    "OVOZ_EIGI_ENABLED": "1", "EIGI_API_KEY": "fixture-key", "EIGI_AGENT_ID": AGENT,
    "OVOZ_OPERATOR_TOKEN": "operator-" + "x" * 32, "OVOZ_EIGI_TOOL_TOKEN": "tool-" + "y" * 32,
    "OVOZ_LIVE_ALLOWLIST": "tester=+12025550101", "OVOZ_PUBLIC_BASE_URL": "https://voice.example",
    "OVOZ_EIGI_TOOL_READY": "1", "OVOZ_STORAGE": "sqlite",
}
EVENING = datetime(2026, 11, 29, 15, 0, tzinfo=UTC)  # 8:30 pm IST: all four doses (incl. after dinner) are due.
NORMAL = {
    "identity": "yes", "consent": "yes", "withdraw": False, "urgent_symptom": "none",
    "dose_before_breakfast": "yes", "dose_after_tea": "yes", "dose_after_breakfast": "yes", "dose_after_dinner": "yes",
    "glucose_measured": "yes", "glucose_value": "120", "glucose_confirmed": True,  # Eigi sends digit strings.
    "bp_measured": "yes", "bp_systolic": "130", "bp_diastolic": "80", "bp_confirmed": True,
    "dizziness": "no", "chest_pain": "no", "breathlessness": "no", "swelling": "no", "mood": "ठीक है",
}


class AnalysisReplayTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.addCleanup(patch.stopall)
        self.path = Path(scratch.name) / "test.db"
        patch.dict(os.environ, CONFIG, clear=True).start()
        patch.object(eigi, "now", return_value=EVENING).start()
        records.initialize(self.path)
        eigi.initialize(self.path)
        app = SimpleNamespace(state=SimpleNamespace(eigi_db=self.path))
        op = {"authorization": "Bearer " + CONFIG["OVOZ_OPERATOR_TOKEN"]}
        eigi.roleplay(SimpleNamespace(headers=Headers(op), app=app), "tester")
        reserve = SimpleNamespace(headers=Headers(op | {"idempotency-key": "one"}), app=app)
        self.attempt = eigi.reserve(reserve, "tester")["attempt_id"]
        with patch.object(eigi, "api", return_value={"successful_calls": 1}):
            eigi.dispatch_attempt(self.path, eigi.settings(), self.attempt)

    def reconcile(self, analysis, status="COMPLETED"):
        call = {"conversation_id": "conv-1", "agent_id": AGENT, "conversation_type": "TELEPHONY",
                "conversation_status": status, "conversation_transcript": [{"role": "user", "content": "हाँ"}],
                "conversation_analysis": [analysis] if analysis else analysis,  # Live shape: a one-item list.
                "conversation_metadata": {"calling_type": "OUTBOUND", "dynamic_variables": {"ovoz_attempt_id": self.attempt}}}
        with patch.object(eigi, "api", return_value=call):
            eigi.reconcile_attempt(self.path, eigi.settings(), self.attempt, "conv-1")
        with records.connection(self.path) as db:
            check_in = db.execute("SELECT check_in_id FROM attempts WHERE id = ?", (self.attempt,)).fetchone()[0]
            return records.read_check_in(db, check_in, mode="live")

    def test_normal_call_saves_confirmed_facts(self):
        detail = self.reconcile(NORMAL)
        self.assertEqual((detail.lifecycle, detail.outcome, detail.severity), ("completed", "completed", "normal"))
        self.assertEqual([d.response.status for d in detail.doses], ["taken"] * 4)
        self.assertEqual({r.kind: r.state for r in detail.readings}, {"glucose": "confirmed", "bp": "confirmed"})

    def test_missed_dose_and_unconfirmed_number_stay_honest(self):
        detail = self.reconcile(NORMAL | {"dose_before_breakfast": "no", "dose_before_breakfast_reason": "ran_out",
                                          "glucose_value": 210, "glucose_confirmed": False, "bp_measured": "no"})
        statuses = {d.description: (d.response.status, d.response.reason) for d in detail.doses}
        self.assertEqual(statuses["peeli goli"], ("missed", "ran_out"))
        self.assertNotIn("confirmed", {r.state for r in detail.readings if r.kind == "glucose"})
        self.assertEqual(detail.severity, "warning")

    def test_urgent_symptom_routes_red(self):
        detail = self.reconcile(NORMAL | {"urgent_symptom": "chest_pain", "bp_systolic": 190, "bp_diastolic": 110})
        self.assertEqual(detail.severity, "red")

    def test_missing_analysis_waits_instead_of_recording_empty_call(self):
        with self.assertRaises(HTTPException) as caught:
            self.reconcile(None)
        self.assertEqual(caught.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
