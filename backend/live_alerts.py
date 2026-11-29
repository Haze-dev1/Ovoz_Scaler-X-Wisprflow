"""Durable Eigi care-team alert calls and application-authorized transfer intents."""

import hashlib
import hmac
import os
from urllib.parse import urlencode

import follow_up
import records
from fastapi import HTTPException


def destination(patient_id, role):
    from eigi_provider import NUMBER

    entries = {}
    try:
        for value in filter(None, os.getenv("OVOZ_ALERT_ALLOWLIST", "").split(",")):
            key, number = value.split("=")
            if not NUMBER.fullmatch(number) or key in entries:
                raise ValueError
            entries[key] = number
    except ValueError:
        raise HTTPException(503, "Invalid alert authorization configuration") from None
    number = entries.get(patient_id + ":" + role)
    if not number:
        raise HTTPException(403, "Alert recipient not authorized")
    return number


def token(config, action_key):
    return hmac.new(
        config["OVOZ_EIGI_TOOL_TOKEN"].encode(),
        ("alert:" + action_key).encode(),
        hashlib.sha256,
    ).hexdigest()


def message(action):
    # The prototype uses fictional names. Report only saved, confirmed facts.
    import json

    payload = json.loads(action["payload"])
    parts = ["यह ओवोज़ का काल्पनिक परीक्षण संदेश है। कमला जी का चेक-इन अपडेट है।"]
    if action["purpose"] == "ack_timeout":
        parts.append("डॉक्टर की पुष्टि तय समय तक दर्ज नहीं हुई है। कृपया क्लिनिक से संपर्क करें।")
    elif action["purpose"] == "contact_unsuccessful":
        parts.append("तीन कोशिशों में पूरा चेक-इन नहीं हो सका।")
    elif action["purpose"] == "doctor_handoff":
        parts.append("चेक-इन में एक गंभीर संकेत दर्ज हुआ है। कृपया डैशबोर्ड में घटना की समीक्षा करें।")
    if payload.get("due") is not None:
        parts.append(
            f"तय {payload['due']} खुराकों में से {payload.get('doses', {}).get('taken', 0)} ली हुई बताई गई हैं।"
        )
    for kind, reading in payload.get("readings", {}).items():
        if reading.get("state") != "confirmed":
            continue
        if kind == "bp":
            parts.append(
                f"पक्का किया गया बीपी {reading['systolic']} और {reading['diastolic']} है।"
            )
        elif kind == "glucose":
            parts.append(f"पक्की की गई शुगर {reading['value']} है।")
    parts.append("यह संदेश निदान या दवा बदलने की सलाह नहीं है।")
    return " ".join(parts)


def authorize_transfer(db, attempt_id, config, now):
    import eigi_provider as eigi

    row = eigi.owned(db, attempt_id, config)
    doctor = os.getenv("OVOZ_DOCTOR_NUMBER", "")
    if (
        os.getenv("OVOZ_EIGI_TRANSFER_ENABLED") != "1"
        or not eigi.NUMBER.fullmatch(doctor)
        or doctor != destination(row["patient_id"], "doctor")
    ):
        return {
            "allowed": False,
            "reason": "authorized doctor transfer is not configured",
        }
    call = db.execute(
        "SELECT check_in_id FROM attempts WHERE id=?", (attempt_id,)
    ).fetchone()
    patient = records.patient_row(db, row["patient_id"], mode="live")
    incident = db.execute(
        "SELECT * FROM incidents WHERE check_in_id=?", (call["check_in_id"],)
    ).fetchone()
    if (
        row["phase"] not in ("active", "reconciling")
        or patient["consent_state"] != "granted"
        or not incident
    ):
        raise HTTPException(409, "No active consenting red incident")
    db.execute(
        "UPDATE incidents SET handoff_state='requested' WHERE id=? AND handoff_state='created'",
        (incident["id"],),
    )
    # Request != bridge != doctor acknowledgement. A handset/provider result needs separate evidence.
    return {
        "allowed": True,
        "incident_id": incident["id"],
        "state": "requested",
        "instruction": "Call the configured Eigi transfer_call tool once now. Do not claim a bridge or acknowledgement.",
    }


def receipt(db, action_key, delivery_token, config, now, *, acknowledge=False):
    if not hmac.compare_digest(delivery_token, token(config, action_key)):
        raise HTTPException(401, "Invalid alert authorization")
    action = db.execute(
        "SELECT * FROM recipient_actions WHERE action_key=? AND mode='live'",
        (action_key,),
    ).fetchone()
    if action is None or action["status"] not in ("attempted", "delivered"):
        raise HTTPException(409, "No active alert delivery")
    destination(action["patient_id"], action["recipient_role"])
    if (
        records.patient_row(db, action["patient_id"], mode="live")["consent_state"]
        != "granted"
    ):
        raise HTTPException(403, "Consent no longer permits this action")
    if acknowledge and (
        action["recipient_role"] != "doctor" or not action["incident_id"]
    ):
        raise HTTPException(
            403, "Only the authorized doctor role can acknowledge this incident"
        )
    db.execute(
        "UPDATE recipient_actions SET status='delivered',updated_at=? WHERE action_key=? AND status='attempted'",
        (records.utc_text(now), action_key),
    )
    if acknowledge:
        follow_up.acknowledge(
            db,
            action["incident_id"],
            now,
            mode="live",
            actor="authorized-doctor-roleplay",
        )
        # Distinguish an in-call explicit response from a dashboard action.
        db.execute(
            "UPDATE incident_events SET method='eigi-roleplay-response' WHERE incident_id=? AND kind='acknowledged' AND actor='authorized-doctor-roleplay'",
            (action["incident_id"],),
        )
    return {"received": True, "acknowledged": acknowledge}


def dispatch(path, config, action_key, now):
    import eigi_provider as eigi
    import live_jobs

    if not live_jobs.automation_allowed(now):
        return False
    agent = os.getenv("EIGI_ALERT_AGENT_ID") or config["EIGI_AGENT_ID"]
    if not eigi.ID.fullmatch(agent) or os.getenv("OVOZ_EIGI_ALERT_TOOL_READY") != "1":
        return False
    with records.connection(path, write=True) as db:
        action = db.execute(
            "SELECT * FROM recipient_actions WHERE action_key=? AND mode='live'",
            (action_key,),
        ).fetchone()
        if not action or action["status"] != "created" or action["purpose"] == "telegram_summary":
            return False
        number = destination(action["patient_id"], action["recipient_role"])
        if (
            action["purpose"] == "doctor_handoff"
            and os.getenv("OVOZ_EIGI_TRANSFER_ENABLED") == "1"
        ):
            incident = db.execute(
                "SELECT handoff_state FROM incidents WHERE id=?",
                (action["incident_id"],),
            ).fetchone()
            if incident and incident["handoff_state"] not in (
                "failed",
                "unanswered",
                "operator_reported_failed",
                "operator_reported_unanswered",
            ):
                return False
        patient = records.patient_row(db, action["patient_id"], mode="live")
        if patient["consent_state"] != "granted":
            return False
        if (
            action["incident_id"]
            and action["purpose"] == "ack_timeout"
            and db.execute(
                "SELECT 1 FROM incident_events WHERE incident_id=? AND kind='acknowledged'",
                (action["incident_id"],),
            ).fetchone()
        ):
            db.execute(
                "UPDATE recipient_actions SET status='cancelled',updated_at=? WHERE action_key=?",
                (records.utc_text(now), action_key),
            )
            return False
        db.execute(
            "UPDATE recipient_actions SET status='attempted',updated_at=? WHERE action_key=?",
            (records.utc_text(now), action_key),
        )
    payload = {
        "agent_id": agent,
        "params": [
            {
                "mobile_number": number,
                "metadata": {
                    "ovoz_mode": "alert",
                    "ovoz_action_key": action_key,
                    "ovoz_delivery_token": token(config, action_key),
                    "alert_message": message(action),
                    "recipient_role": action["recipient_role"],
                },
            }
        ],
        "telephony_provider": os.getenv("EIGI_TELEPHONY_PROVIDER", "PLIVO"),
        "is_test_call": True,
        "retry": {"max_retries": 0, "interval_minutes": 30},
    }
    caller = os.getenv("EIGI_ALERT_FROM_NUMBER") or os.getenv("EIGI_FROM_NUMBER", "")
    if caller:
        payload["from_number"] = caller
    eigi.api(config, "calls/outbound", payload)
    return True


def poll(path, config, now):
    import eigi_provider as eigi

    agent = os.getenv("EIGI_ALERT_AGENT_ID") or config["EIGI_AGENT_ID"]
    if not eigi.ID.fullmatch(agent):
        return
    with records.connection(path) as db:
        actions = db.execute(
            "SELECT * FROM recipient_actions WHERE mode='live' AND status='attempted' AND purpose!='telegram_summary' AND failure_reason IS NULL ORDER BY sequence LIMIT 8"
        ).fetchall()
    for action in actions:
        try:
            call_id = action["provider_id"]
            if not call_id:
                listing = eigi.api(
                    config,
                    "conversations?"
                    + urlencode(
                        {
                            "agent_id": agent,
                            "search": action["action_key"],
                            "conversation_type": "TELEPHONY",
                            "calling_type": "OUTBOUND",
                            "page_size": 10,
                        }
                    ),
                )
                matches = [
                    c
                    for c in (listing.get("data") or [])
                    if isinstance(c, dict)
                    and (c.get("metadata") or c.get("conversation_metadata") or {}).get(
                        "ovoz_action_key"
                    )
                    == action["action_key"]
                ]
                if len(matches) != 1:
                    continue
                call_id = matches[0].get("conversation_id")
            if not call_id:
                continue
            result = eigi.api(config, "conversations/" + call_id)
            call = result.get("data", result)
            metadata = call.get("metadata") or call.get("conversation_metadata") or {}
            if (
                call.get("agent_id") != agent
                or call.get("conversation_type") != "TELEPHONY"
                or call.get("calling_type") != "OUTBOUND"
                or metadata.get("ovoz_action_key") != action["action_key"]
            ):
                continue
            status = call.get("conversation_status")
            with records.connection(path, write=True) as db:
                db.execute(
                    "UPDATE recipient_actions SET provider_id=? WHERE action_key=? AND status='attempted' AND provider_id IS NULL",
                    (call_id, action["action_key"]),
                )
                if status in ("FAILED", "DISCONNECTED", "COMPLETED"):
                    # Even a completed provider call is not proof that a human received the alert.
                    final = "failed" if status == "FAILED" else "attempted"
                    reason = (
                        "provider_failed"
                        if status == "FAILED"
                        else "provider_ended_without_explicit_receipt"
                    )
                    db.execute(
                        "UPDATE recipient_actions SET status=?,failure_reason=?,updated_at=? WHERE action_key=? AND status='attempted'",
                        (final, reason, records.utc_text(now), action["action_key"]),
                    )
        except HTTPException:
            continue
