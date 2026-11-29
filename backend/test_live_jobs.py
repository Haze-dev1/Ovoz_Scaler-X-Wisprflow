"""Fictional live schedule and incident fixtures; never contacts a provider."""

import os
import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import live_jobs
import records
import test_eigi as fixture


class LiveJobsTest(unittest.TestCase):
    dispatch = fixture.EigiTest.dispatch
    turn = fixture.EigiTest.turn

    def setUp(self):
        fixture.EigiTest.setUp(self)
        self.clock = datetime(2026, 11, 29, 4, tzinfo=UTC)

    def grant(self):
        with records.connection(self.path, write=True) as db:
            db.execute(
                "UPDATE demo_patients SET consent_state='granted' WHERE id='tester'"
            )

    def end_call(self, outcome="disconnected"):
        with records.connection(self.path, write=True) as db:
            db.execute(
                "UPDATE eigi_calls SET phase='ended' WHERE attempt_id=?",
                (self.attempt,),
            )
            db.execute(
                "UPDATE attempts SET outcome=?,ended_at=? WHERE id=?",
                (outcome, records.utc_text(self.clock), self.attempt),
            )
            live_jobs.after_terminal(db, self.attempt, self.clock)

    def test_retries_keep_one_budget_and_original_due_time_after_restart(self):
        self.grant()
        self.end_call()
        with records.connection(self.path) as db:
            next_attempt = db.execute(
                "SELECT * FROM attempts WHERE number=2"
            ).fetchone()
            self.assertEqual(
                next_attempt["due_at"],
                records.utc_text(self.clock + timedelta(minutes=30)),
            )
            self.assertEqual(
                db.execute(
                    "SELECT count(*) FROM due_jobs WHERE kind='live-call'"
                ).fetchone()[0],
                1,
            )
        # Reapplying terminal evidence does not create another successor or reset its due time.
        self.end_call()
        with records.connection(self.path) as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM attempts").fetchone()[0], 2
            )
        for number in (2, 3):
            with records.connection(self.path, write=True) as db:
                attempt = db.execute(
                    "SELECT id FROM attempts WHERE number=?", (number,)
                ).fetchone()[0]
                db.execute(
                    "UPDATE attempts SET outcome='no_answer',ended_at=? WHERE id=?",
                    (records.utc_text(self.clock), attempt),
                )
                live_jobs.after_terminal(db, attempt, self.clock)
        with records.connection(self.path) as db:
            self.assertEqual(
                db.execute("SELECT max(number) FROM attempts").fetchone()[0], 3
            )
            self.assertEqual(
                db.execute(
                    "SELECT count(*) FROM recipient_actions WHERE purpose='contact_unsuccessful'"
                ).fetchone()[0],
                2,
            )

    def test_live_deadline_is_durable_and_creates_ordered_fallback(self):
        self.dispatch()
        self.turn("start")
        self.turn("yes")
        self.turn("yes")
        self.turn("red_symptom", symptom="chest_pain")
        with records.connection(self.path) as db:
            incident = db.execute("SELECT * FROM incidents").fetchone()
            deadline = datetime.fromisoformat(incident["acknowledgement_due_at"])
        live_jobs.Worker(self.path, lambda: deadline + timedelta(seconds=1)).tick()
        live_jobs.Worker(self.path, lambda: deadline + timedelta(seconds=2)).tick()
        with records.connection(self.path) as db:
            rows = db.execute(
                "SELECT recipient_role,status FROM recipient_actions WHERE purpose='ack_timeout' ORDER BY sequence"
            ).fetchall()
            self.assertEqual(
                [tuple(row) for row in rows],
                [("asha", "created"), ("family", "created")],
            )
            self.assertEqual(
                db.execute("SELECT count(*) FROM incidents").fetchone()[0], 1
            )

    def test_opt_out_and_disabled_automation_never_call_provider(self):
        self.grant()
        self.end_call()
        with patch("eigi_provider.api") as provider:
            live_jobs.Worker(self.path, lambda: self.clock + timedelta(hours=1)).tick()
            provider.assert_not_called()
        with records.connection(self.path, write=True) as db:
            db.execute(
                "UPDATE demo_patients SET consent_state='withdrawn' WHERE id='tester'"
            )
            live_jobs.cancel_patient(db, "tester", records.utc_text(self.clock))
        with records.connection(self.path) as db:
            self.assertEqual(
                db.execute(
                    "SELECT count(*) FROM due_jobs WHERE state='pending'"
                ).fetchone()[0],
                0,
            )

    def test_daily_and_dispatch_are_expiring_and_idempotent(self):
        self.grant()
        self.end_call("completed")
        config = {
            "OVOZ_LIVE_AUTOMATION_ENABLED": "1",
            "OVOZ_LIVE_AUTHORIZED_UNTIL": (self.clock + timedelta(hours=2)).isoformat(),
            "OVOZ_LIVE_SCHEDULE_PATIENTS": "tester",
        }
        with (
            patch.dict(os.environ, config),
            patch(
                "eigi_provider.api", return_value={"successful_calls": 1}
            ) as provider,
        ):
            worker = live_jobs.Worker(self.path, lambda: self.clock)
            worker.tick()
            worker.tick()
            self.assertEqual(provider.call_count, 1)
        with records.connection(self.path) as db:
            self.assertEqual(
                db.execute(
                    "SELECT count(*) FROM check_ins WHERE mode='live' AND origin='scheduled'"
                ).fetchone()[0],
                1,
            )
        with patch.dict(os.environ, config), patch("eigi_provider.api") as provider:
            live_jobs.Worker(
                self.path, lambda: self.clock + timedelta(hours=3)
            ).schedule_daily()
            provider.assert_not_called()
