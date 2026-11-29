"""Outbox/transfer fixtures with no external calls or actual recipient details."""

import os
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import eigi_provider as eigi
import live_alerts
import records
import test_eigi as fixture


class LiveAlertsTest(unittest.TestCase):
    dispatch = fixture.EigiTest.dispatch
    turn = fixture.EigiTest.turn

    def setUp(self):
        fixture.EigiTest.setUp(self)
        self.now = datetime.now(UTC)
        self.dispatch()
        self.turn("start")
        self.turn("yes")
        self.turn("yes")
        self.turn("red_symptom", symptom="chest_pain")
        with records.connection(self.path) as db:
            self.action = db.execute(
                "SELECT * FROM recipient_actions WHERE purpose='doctor_handoff'"
            ).fetchone()
        self.config = eigi.settings()
        self.flags = {
            "OVOZ_LIVE_AUTOMATION_ENABLED": "1",
            "OVOZ_LIVE_AUTHORIZED_UNTIL": (self.now + timedelta(hours=1)).isoformat(),
            "EIGI_ALERT_AGENT_ID": fixture.AGENT,
            "OVOZ_EIGI_ALERT_TOOL_READY": "1",
            "OVOZ_ALERT_ALLOWLIST": "tester:doctor=+12025550102",
            "OVOZ_DOCTOR_NUMBER": "+12025550102",
        }

    def test_ambiguous_alert_response_is_claimed_once_and_never_implicitly_delivered(
        self,
    ):
        with (
            patch.dict(os.environ, self.flags),
            patch.object(
                eigi, "api", side_effect=eigi.HTTPException(502, "fixture timeout")
            ) as provider,
        ):
            with self.assertRaises(eigi.HTTPException):
                live_alerts.dispatch(
                    self.path, self.config, self.action["action_key"], self.now
                )
            self.assertFalse(
                live_alerts.dispatch(
                    self.path, self.config, self.action["action_key"], self.now
                )
            )
            self.assertEqual(provider.call_count, 1)
        with records.connection(self.path) as db:
            self.assertEqual(
                db.execute("SELECT status FROM recipient_actions").fetchone()[0],
                "attempted",
            )
            self.assertEqual(
                db.execute("SELECT count(*) FROM incident_events").fetchone()[0], 0
            )

    def test_explicit_doctor_receipt_and_acknowledgement_are_distinct(self):
        key = self.action["action_key"]
        token = live_alerts.token(self.config, key)
        with (
            patch.dict(os.environ, self.flags),
            patch.object(eigi, "api", return_value={"successful_calls": 1}),
        ):
            self.assertTrue(live_alerts.dispatch(self.path, self.config, key, self.now))
            with records.connection(self.path, write=True) as db:
                live_alerts.receipt(db, key, token, self.config, self.now)
                self.assertEqual(
                    db.execute("SELECT count(*) FROM incident_events").fetchone()[0], 0
                )
                live_alerts.receipt(
                    db, key, token, self.config, self.now, acknowledge=True
                )
                live_alerts.receipt(
                    db, key, token, self.config, self.now, acknowledge=True
                )
                self.assertEqual(
                    db.execute(
                        "SELECT count(*) FROM incident_events WHERE kind='acknowledged'"
                    ).fetchone()[0],
                    1,
                )
                self.assertEqual(
                    db.execute(
                        "SELECT count(*) FROM incident_events WHERE kind='resolved'"
                    ).fetchone()[0],
                    0,
                )

    def test_transfer_intent_never_claims_a_bridge_or_acknowledgement(self):
        with patch.dict(os.environ, self.flags | {"OVOZ_EIGI_TRANSFER_ENABLED": "1"}):
            with records.connection(self.path, write=True) as db:
                result = live_alerts.authorize_transfer(
                    db, self.attempt, self.config, self.now
                )
                self.assertTrue(result["allowed"])
                self.assertEqual(result["state"], "requested")
                self.assertEqual(
                    db.execute("SELECT count(*) FROM incident_events").fetchone()[0], 0
                )
            with patch.object(eigi, "api") as provider:
                self.assertFalse(
                    live_alerts.dispatch(
                        self.path, self.config, self.action["action_key"], self.now
                    )
                )
                provider.assert_not_called()

    def test_missing_authorization_or_closed_window_prevents_dispatch(self):
        with (
            patch.dict(
                os.environ,
                self.flags
                | {
                    "OVOZ_LIVE_AUTHORIZED_UNTIL": (
                        self.now - timedelta(seconds=1)
                    ).isoformat()
                },
            ),
            patch.object(eigi, "api") as provider,
        ):
            self.assertFalse(
                live_alerts.dispatch(
                    self.path, self.config, self.action["action_key"], self.now
                )
            )
            provider.assert_not_called()
        with (
            patch.dict(os.environ, self.flags | {"OVOZ_ALERT_ALLOWLIST": ""}),
            patch.object(eigi, "api") as provider,
        ):
            with self.assertRaises(eigi.HTTPException):
                live_alerts.dispatch(
                    self.path, self.config, self.action["action_key"], self.now
                )
            provider.assert_not_called()

    def test_operator_handoff_report_is_idempotent_and_distinct_from_ack(self):
        route = (
            "/api/live/eigi/incidents/" + self.action["incident_id"] + "/handoff-report"
        )
        headers = fixture.OP | {"Idempotency-Key": "reported-once"}
        body = {
            "outcome": "failed",
            "evidence": "Test participant reported that the transfer did not connect",
        }
        first = self.client.post(route, headers=headers, json=body)
        first.raise_for_status()
        again = self.client.post(route, headers=headers, json=body)
        self.assertEqual(first.json(), again.json())
        self.assertFalse(first.json()["acknowledged"])
        conflict = self.client.post(
            route, headers=headers, json=body | {"outcome": "connected"}
        )
        self.assertEqual(conflict.status_code, 409)

    def test_acknowledgement_cancels_future_live_deadline(self):
        import live_jobs

        with records.connection(self.path, write=True) as db:
            live_alerts.follow_up.acknowledge(
                db,
                self.action["incident_id"],
                self.now,
                mode="live",
                actor="fixture-doctor",
            )
        live_jobs.Worker(self.path, lambda: self.now + timedelta(hours=1)).tick()
        with records.connection(self.path) as db:
            self.assertEqual(
                db.execute(
                    "SELECT count(*) FROM recipient_actions WHERE purpose='ack_timeout'"
                ).fetchone()[0],
                0,
            )
