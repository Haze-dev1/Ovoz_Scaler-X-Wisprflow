"""Durable live schedules, bounded retries and acknowledgement deadlines.

Jobs persist even with dispatch disabled. Calls require a separately enabled,
expiring automation window and the same per-recipient authorization as manual calls.
"""

import os
from datetime import datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import follow_up
import records
from fastapi import HTTPException
from record_models import CreateCheckIn


def automation_allowed(now):
    if os.getenv("OVOZ_LIVE_AUTOMATION_ENABLED") != "1":
        return False
    try:
        until = datetime.fromisoformat(os.environ["OVOZ_LIVE_AUTHORIZED_UNTIL"])
        return until.utcoffset() is not None and now < until <= now + timedelta(days=7)
    except (ValueError, KeyError):
        return False


def bind_attempt(db, config, attempt_id, patient_id, now):
    import eigi_provider as eigi

    number = eigi.destination(patient_id)
    db.execute(
        """INSERT INTO eigi_calls (attempt_id,patient_id,reservation_key,destination_hash,agent_id,created_at)
        VALUES (?,?,?,?,?,?) ON CONFLICT(attempt_id) DO NOTHING""",
        (
            attempt_id,
            patient_id,
            "live-job:" + attempt_id,
            eigi.binding(config, number),
            config["EIGI_AGENT_ID"],
            records.utc_text(now),
        ),
    )


def queue_call(db, check_in_id, attempt_id, due_at):
    follow_up.enqueue(
        db,
        "live-call",
        "live-call:" + attempt_id,
        check_in_id,
        due_at,
        attempt_id=attempt_id,
    )


def cancel_patient(db, patient_id, at):
    db.execute(
        """UPDATE due_jobs SET state='cancelled',lease_until=NULL,outcome='opted_out'
        WHERE state IN ('pending','claimed') AND check_in_id IN
        (SELECT id FROM check_ins WHERE patient_id=? AND mode='live')""",
        (patient_id,),
    )
    db.execute(
        """UPDATE recipient_actions SET status='cancelled',updated_at=?
        WHERE patient_id=? AND mode='live' AND status='created' """,
        (at, patient_id),
    )


def on_events(db, check_in_id, events):
    red = follow_up.route_events(
        db, check_in_id, events, accelerated=False, mode="live"
    )
    check_in = records.check_in_row(db, check_in_id, mode="live")
    patient = records.patient_row(db, check_in["patient_id"], mode="live")
    if patient["consent_state"] in follow_up.OPTED_OUT:
        cancel_patient(
            db,
            patient["id"],
            records.utc_text(events[-1].recorded_at)
            if events
            else records.utc_text(datetime.now().astimezone()),
        )
        return red
    for incident in db.execute(
        "SELECT * FROM incidents WHERE check_in_id=?", (check_in_id,)
    ):
        follow_up.enqueue(
            db,
            "live-deadline",
            "live-deadline:" + incident["id"],
            check_in_id,
            incident["acknowledgement_due_at"],
            incident_id=incident["id"],
        )
    if red or check_in["outcome"] == "completed":
        db.execute(
            """UPDATE due_jobs SET state='cancelled',outcome='superseded',lease_until=NULL
            WHERE check_in_id=? AND kind='live-call' AND state IN ('pending','claimed')""",
            (check_in_id,),
        )
    return red


def after_terminal(db, attempt_id, now):
    attempt = db.execute("SELECT * FROM attempts WHERE id=?", (attempt_id,)).fetchone()
    check_in = records.check_in_row(db, attempt["check_in_id"], mode="live")
    patient = records.patient_row(db, check_in["patient_id"], mode="live")
    if (
        patient["consent_state"] != "granted"
        or check_in["severity"] == "red"
        or attempt["outcome"]
        not in ("busy", "no_answer", "wrong_person", "disconnected", "failed")
    ):
        return
    if attempt["number"] >= 3:
        for role in ("family", "asha"):
            follow_up.enqueue_action(
                db,
                check_in,
                role,
                "contact_unsuccessful",
                records.utc_text(now),
                payload={"attempts": 3, "outcome": attempt["outcome"]},
            )
        return
    next_id = uuid4().hex
    due_at = records.utc_text(now + timedelta(minutes=30))
    db.execute(
        """INSERT INTO attempts (id,check_in_id,patient_id,number,due_at)
        VALUES (?,?,?,?,?) ON CONFLICT(check_in_id,number) DO NOTHING""",
        (next_id, check_in["id"], patient["id"], attempt["number"] + 1, due_at),
    )
    successor = db.execute(
        "SELECT id,due_at FROM attempts WHERE check_in_id=? AND number=?",
        (check_in["id"], attempt["number"] + 1),
    ).fetchone()
    queue_call(db, check_in["id"], successor["id"], successor["due_at"])


class Worker:
    def __init__(self, path, clock):
        self.path, self.clock = path, clock
        self.last_poll = None

    def schedule_daily(self):
        import eigi_provider as eigi

        now = self.clock()
        if not automation_allowed(now):
            return
        config = eigi.settings()
        permitted = set(
            filter(None, os.getenv("OVOZ_LIVE_SCHEDULE_PATIENTS", "").split(","))
        )
        with records.connection(self.path, write=True) as db:
            for patient in db.execute(
                "SELECT * FROM demo_patients WHERE synthetic=0 AND consent_state='granted'"
            ).fetchall():
                if patient["id"] not in permitted:
                    continue
                local = now.astimezone(ZoneInfo(patient["timezone"]))
                if local.time() < time(9):
                    continue
                # Do not create another daily call while any prior provider attempt is unresolved.
                if db.execute(
                    "SELECT 1 FROM eigi_calls WHERE patient_id=? AND phase!='ended'",
                    (patient["id"],),
                ).fetchone():
                    continue
                existing = db.execute(
                    "SELECT id FROM check_ins WHERE patient_id=? AND local_date=? AND origin='scheduled' AND mode='live'",
                    (patient["id"], local.date().isoformat()),
                ).fetchone()
                if existing:
                    continue
                scheduled = datetime.combine(
                    local.date(), time(9), tzinfo=ZoneInfo(patient["timezone"])
                )
                created = records._create_check_in(
                    db,
                    "live-daily:" + local.date().isoformat(),
                    CreateCheckIn(
                        patient_id=patient["id"],
                        local_date=local.date(),
                        origin="scheduled",
                        mode="live",
                    ),
                    now,
                    patient,
                    mode="live",
                    scheduled_for=scheduled,
                )
                bind_attempt(db, config, created.initial_attempt_id, patient["id"], now)
                queue_call(
                    db,
                    created.id,
                    created.initial_attempt_id,
                    records.utc_text(scheduled),
                )

    def tick(self):
        import eigi_provider as eigi

        now = self.clock()
        at = records.utc_text(now)
        # Deadline evaluation is local and durable, and does not depend on provider access.
        with records.connection(self.path, write=True) as db:
            deadlines = db.execute(
                """SELECT j.* FROM due_jobs j JOIN check_ins c ON c.id=j.check_in_id
                WHERE c.mode='live' AND j.kind='live-deadline' AND j.state='pending' AND j.due_at<=?
                ORDER BY j.due_at,j.job_key LIMIT 32""",
                (at,),
            ).fetchall()
            for job in deadlines:
                check_in = records.check_in_row(db, job["check_in_id"], mode="live")
                patient = records.patient_row(db, check_in["patient_id"], mode="live")
                if patient["consent_state"] in follow_up.OPTED_OUT:
                    cancel_patient(db, patient["id"], at)
                    continue
                outcome = follow_up.expire_incident(
                    db, job["incident_id"], check_in, at
                )
                db.execute(
                    "UPDATE due_jobs SET state='completed',outcome=? WHERE job_key=?",
                    (outcome, job["job_key"]),
                )
        self.poll_calls()
        if not automation_allowed(now):
            return
        self.schedule_daily()
        config = eigi.settings()
        with records.connection(self.path) as db:
            calls = db.execute(
                """SELECT j.* FROM due_jobs j JOIN check_ins c ON c.id=j.check_in_id
                WHERE c.mode='live' AND j.kind='live-call' AND j.state='pending' AND j.due_at<=?
                ORDER BY j.due_at,j.job_key LIMIT 8""",
                (at,),
            ).fetchall()
        for job in calls:
            with records.connection(self.path, write=True) as db:
                attempt = db.execute(
                    "SELECT * FROM attempts WHERE id=?", (job["attempt_id"],)
                ).fetchone()
                patient = records.patient_row(db, attempt["patient_id"], mode="live")
                check_in = records.check_in_row(db, job["check_in_id"], mode="live")
                if (
                    patient["consent_state"] != "granted"
                    or check_in["severity"] == "red"
                    or attempt["ended_at"]
                ):
                    db.execute(
                        "UPDATE due_jobs SET state='cancelled',outcome='superseded' WHERE job_key=?",
                        (job["job_key"],),
                    )
                    continue
                active = db.execute(
                    "SELECT 1 FROM eigi_calls WHERE patient_id=? AND phase!='ended' AND attempt_id!=?",
                    (patient["id"], attempt["id"]),
                ).fetchone()
                if active:
                    continue
                bind_attempt(db, config, attempt["id"], patient["id"], now)
                state = db.execute(
                    "SELECT phase FROM eigi_calls WHERE attempt_id=?", (attempt["id"],)
                ).fetchone()[0]
                if state != "reserved":
                    db.execute(
                        "UPDATE due_jobs SET state='completed',outcome='reconciliation_required' WHERE job_key=?",
                        (job["job_key"],),
                    )
                    continue
            try:
                eigi.dispatch_attempt(self.path, config, attempt["id"])
            except HTTPException as error:
                if error.status_code in (404, 503):
                    continue
                # Dispatch commits its own durable claim. Never redial on a timeout or an uncertain response.
            with records.connection(self.path, write=True) as db:
                db.execute(
                    "UPDATE due_jobs SET state='completed',outcome='reconciliation_required' WHERE job_key=?",
                    (job["job_key"],),
                )

        import live_alerts

        with records.connection(self.path) as db:
            actions = db.execute(
                "SELECT action_key FROM recipient_actions WHERE mode='live' AND status='created' AND purpose!='telegram_summary' ORDER BY sequence LIMIT 16"
            ).fetchall()
        for action in actions:
            try:
                live_alerts.dispatch(self.path, config, action["action_key"], now)
            except HTTPException:
                continue

    def poll_calls(self):
        from urllib.parse import urlencode

        import eigi_provider as eigi

        now = self.clock()
        if self.last_poll and now - self.last_poll < timedelta(seconds=15):
            return
        self.last_poll = now
        try:
            config = eigi.settings()
        except HTTPException:
            return
        with records.connection(self.path) as db:
            calls = db.execute(
                "SELECT * FROM eigi_calls WHERE phase IN ('reconciling','active') ORDER BY created_at LIMIT 8"
            ).fetchall()
        import live_alerts

        live_alerts.poll(self.path, config, now)
        for row in calls:
            try:
                conversation_id = row["conversation_id"]
                if not conversation_id:
                    result = eigi.api(
                        config,
                        "conversations?"
                        + urlencode(
                            {
                                "agent_id": row["agent_id"],
                                "search": row["attempt_id"],
                                "conversation_type": "TELEPHONY",
                                "calling_type": "OUTBOUND",
                                "page_size": 10,
                            }
                        ),
                    )
                    matches = [
                        call
                        for call in result.get("data", [])
                        if isinstance(call, dict)
                        and (
                            call.get("metadata")
                            or call.get("conversation_metadata")
                            or {}
                        ).get("ovoz_attempt_id")
                        == row["attempt_id"]
                    ]
                    if len(matches) != 1:
                        continue  # An empty/ambiguous search never proves non-submission.
                    conversation_id = matches[0].get("conversation_id")
                if conversation_id:
                    eigi.reconcile_attempt(
                        self.path, config, row["attempt_id"], conversation_id
                    )
            except HTTPException:
                continue
