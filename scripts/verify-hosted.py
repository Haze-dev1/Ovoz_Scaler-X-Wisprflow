"""Run synthetic scenario/persistence checks against the configured Supabase store."""

import os
import sys
from datetime import UTC, datetime, time
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import dialogue
import follow_up
import jobs
import records
from record_models import CreateCheckIn


def main():
    for line in (ROOT / ".env").read_text().splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ[key] = value
    os.environ["OVOZ_STORAGE"] = "supabase"
    os.environ["OVOZ_DATABASE_CA"] = str(ROOT / ".data/certs/supabase-root.crt")
    path = Path("/tmp/unused-hosted-ovoz.sqlite3")
    records.initialize(path)
    now = datetime.now(UTC)
    day = now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    hook = lambda db, cid, events: jobs.on_events(db, cid, events, accelerated=False)
    with records.connection(path) as db:
        records.list_check_ins(db, "kamla-devi", "demo", 25, 0)
        records.list_check_ins(db, None, None, 25, 0)
        follow_up.visible_incidents(db)
        follow_up.tasks(db)
    print("Hosted dashboard history and follow-up reads: passed")
    for case in ("normal", "ran_out", "red"):
        run = "hosted-" + uuid4().hex
        request = CreateCheckIn(
            patient_id="kamla-devi",
            local_date=day,
            origin="scenario",
            scenario_run_id=run,
        )
        with records.connection(path, write=True) as db:
            call = records.create_check_in(
                db,
                run,
                request,
                now,
                scheduled_for=datetime.combine(
                    day, time(9), tzinfo=ZoneInfo("Asia/Kolkata")
                ),
            )
            assert records.create_check_in(db, run, request, now).id == call.id
        latest = None
        sequence = 0

        def turn(kind, call=call, run=run, **fields):
            nonlocal latest, sequence
            sequence += 1
            with records.connection(path, write=True) as db:
                result = dialogue.handle_turn(
                    db,
                    call.id,
                    dialogue.Turn(
                        attempt_id=call.initial_attempt_id,
                        key=f"{run}:{sequence}",
                        after_turn_id=latest,
                        observation={"kind": kind, **fields},
                    ),
                    now,
                    on_events=hook,
                )
            latest = result.turn_id
            return result.step

        turn("start")
        step = turn("yes")
        if step == "consent":
            turn("yes")
        if case == "red":
            turn("red_symptom", symptom="chest_pain")
            turn("bp", systolic=190, diastolic=110)
            turn("yes")
            turn("disconnect")
        else:
            if case == "ran_out":
                turn("no")
                turn("missed_reason", reason="ran_out")
            else:
                turn("yes")
            turn("yes")
            turn("yes")
            turn("yes")
            turn("glucose", value=210 if case == "ran_out" else 120)
            turn("yes")
            if case == "ran_out":
                turn("no")
            else:
                turn("yes")
                turn("bp", systolic=130, diastolic=80)
                turn("yes")
            for _ in range(4):
                turn("no")
            turn("mood", report="आज मन ठीक है।")
        with records.connection(path) as db:
            first = records.read_check_in(db, call.id).model_dump_json()
        with records.connection(path) as db:
            second = records.read_check_in(db, call.id)
            assert first == second.model_dump_json()
            assert (
                second.severity
                == {"normal": "normal", "ran_out": "warning", "red": "red"}[case]
            )
            assert second.outcome == ("disconnected" if case == "red" else "completed")
            print(case, "hosted scenario and reopen persistence: passed")


if __name__ == "__main__":
    main()
