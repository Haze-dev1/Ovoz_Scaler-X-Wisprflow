"""Eigi voice boundary. Shared dialogue owns records; external delivery stays explicit."""

import hashlib
import hmac
import json
import logging
import os
import re
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from urllib.request import Request as URLRequest

import dialogue
import follow_up
import records
from fastapi import APIRouter, FastAPI, HTTPException, Request
from pydantic import Field
from record_models import CompleteTask, Key, Model, RecordID

LOG = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/live/eigi")
public_router = APIRouter(prefix="/api/providers/eigi")
ID = re.compile(r"[a-f0-9]{24}\Z")
NUMBER = re.compile(r"\+[1-9][0-9]{6,14}\Z")


def HOOK(db, check_in_id, events):
    import live_jobs

    return live_jobs.on_events(db, check_in_id, events)


def now():
    return datetime.now(UTC)


def settings():
    if os.getenv("OVOZ_EIGI_ENABLED") != "1":
        raise HTTPException(404, "Eigi live mode is off")
    names = (
        "EIGI_API_KEY",
        "EIGI_AGENT_ID",
        "OVOZ_OPERATOR_TOKEN",
        "OVOZ_EIGI_TOOL_TOKEN",
    )
    config = {name: os.getenv(name, "") for name in names}
    if (
        not all(config.values())
        or not ID.fullmatch(config["EIGI_AGENT_ID"])
        or any(len(config[n]) < 32 for n in names[2:])
        or config[names[2]] == config[names[3]]
    ):
        raise HTTPException(503, "Eigi configuration is incomplete")
    base = os.getenv("EIGI_BASE_URL", "https://api.eigi.ai").rstrip("/")
    if base != "https://api.eigi.ai":
        raise HTTPException(503, "Eigi API origin must be https://api.eigi.ai")
    config["base"] = base
    return config


def authenticate(request, kind="operator"):
    config = settings()
    name = "OVOZ_OPERATOR_TOKEN" if kind == "operator" else "OVOZ_EIGI_TOOL_TOKEN"
    headers = request.headers.getlist("authorization")
    if len(headers) != 1 or not hmac.compare_digest(
        headers[0].encode(), ("Bearer " + config[name]).encode()
    ):
        raise HTTPException(401, "Authentication required")
    return config


def readiness():
    try:
        settings()
    except HTTPException as error:
        return {
            "provider": "eigi",
            "available": False,
            "reason": "key not set"
            if error.status_code in (404, 503)
            else "unavailable",
        }
    return {
        "provider": "eigi",
        "available": False,
        "reason": "operator setup required; live calls are private",
    }


def destination(patient):
    entries = {}
    try:
        for entry in os.getenv("OVOZ_LIVE_ALLOWLIST", "").split(","):
            if not entry:
                continue
            key, number = entry.split("=")
            if not NUMBER.fullmatch(number) or key in entries:
                raise ValueError
            entries[key] = number
    except ValueError:
        raise HTTPException(503, "Invalid authorized-recipient configuration") from None
    if patient not in entries:
        raise HTTPException(403, "Test recipient is not authorized")
    return entries[patient]


def initialize(path):
    if os.getenv("OVOZ_STORAGE", "sqlite") == "supabase":
        return  # Hosted DDL is applied explicitly through the versioned schema.
    with records.connection(path, write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS eigi_calls (
            attempt_id TEXT PRIMARY KEY REFERENCES attempts(id), patient_id TEXT NOT NULL,
            reservation_key TEXT NOT NULL UNIQUE, destination_hash TEXT NOT NULL,
            agent_id TEXT NOT NULL, phase TEXT NOT NULL DEFAULT 'reserved'
              CHECK (phase IN ('reserved','reconciling','active','ended')),
            conversation_id TEXT UNIQUE, created_at TEXT NOT NULL,
            terminal_status TEXT)""")
        db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS eigi_active_patient ON eigi_calls(patient_id) WHERE phase != 'ended'"
        )


def db_path(request):
    return request.app.state.eigi_db


def binding(config, number):
    return hmac.new(
        config["OVOZ_EIGI_TOOL_TOKEN"].encode(), number.encode(), hashlib.sha256
    ).hexdigest()


def session_token(config, attempt_id):
    return hmac.new(
        config["OVOZ_EIGI_TOOL_TOKEN"].encode(),
        ("session:" + attempt_id).encode(),
        hashlib.sha256,
    ).hexdigest()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api(config, path, payload=None):
    """Bounded requests; no automatic POST retries, redirects, or upstream error bodies."""
    request = URLRequest(
        config["base"] + "/v1/public/" + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={
            "X-API-Key": config["EIGI_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            raw = response.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise TypeError
        return result
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError, OSError):
        raise HTTPException(
            502, "Eigi request failed; reconcile before another call"
        ) from None


def owned(db, attempt_id, config):
    row = db.execute(
        "SELECT * FROM eigi_calls WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Eigi attempt not found")
    if row["agent_id"] != config["EIGI_AGENT_ID"]:
        raise HTTPException(409, "Attempt belongs to a different configured agent")
    return row


@router.get("/readiness")
def private_readiness(request: Request):
    config = authenticate(request)
    result = api(config, "agents/" + config["EIGI_AGENT_ID"])
    agent = result.get("data", result)
    if agent.get("id", agent.get("agent_id")) != config["EIGI_AGENT_ID"]:
        raise HTTPException(502, "Eigi returned a different agent")
    return {
        "provider": "eigi",
        "agent_access": True,
        "tool_ready": os.getenv("OVOZ_EIGI_TOOL_READY") == "1",
        "public_url_set": bool(os.getenv("OVOZ_PUBLIC_BASE_URL")),
        "automatic_scheduling": False,
        "external_follow_up": "not enabled",
    }


@router.post("/roleplay/{patient_id}", status_code=201)
def roleplay(request: Request, patient_id: Key):
    """Provision the scripted Kamla persona only, never a real patient chart."""
    authenticate(request)
    destination(patient_id)
    if patient_id == "kamla-devi":
        raise HTTPException(409, "Synthetic profile cannot be used for live calls")
    with records.connection(db_path(request), write=True) as db:
        prior = db.execute(
            "SELECT synthetic FROM demo_patients WHERE id = ?", (patient_id,)
        ).fetchone()
        if prior is not None:
            raise HTTPException(409, "Profile already exists")
        db.execute(
            """INSERT INTO demo_patients (id,name,age,location,timezone,synthetic)
            VALUES (?, 'Kamla (authorized role-play)',67,'Fictional test persona','Asia/Kolkata',0)""",
            (patient_id,),
        )
        db.execute(
            "INSERT INTO recipients SELECT ?, role, name FROM recipients WHERE patient_id = ?",
            (patient_id, "kamla-devi"),
        )
        for prescription in db.execute(
            "SELECT * FROM prescriptions WHERE patient_id = ?", ("kamla-devi",)
        ).fetchall():
            pid = patient_id + ":" + prescription["id"]
            db.execute(
                "INSERT INTO prescriptions VALUES (?,?,?,?)",
                (
                    pid,
                    patient_id,
                    prescription["medicine"],
                    prescription["description"],
                ),
            )
            db.execute(
                "INSERT INTO dose_times SELECT ?,local_time,routine FROM dose_times WHERE prescription_id = ?",
                (pid, prescription["id"]),
            )
    return {"patient_id": patient_id, "purpose": "fictional Kamla role-play only"}


@router.post("/attempts/{patient_id}", status_code=201)
def reserve(request: Request, patient_id: Key):
    config = authenticate(request)
    key = request.headers.get("idempotency-key", "")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,123}", key):
        raise HTTPException(400, "Idempotency-Key is required")
    number = destination(patient_id)
    with records.connection(db_path(request), write=True) as db:
        prior = db.execute(
            "SELECT * FROM eigi_calls WHERE reservation_key = ?", (key,)
        ).fetchone()
        if prior:
            if prior["patient_id"] != patient_id:
                raise HTTPException(409, "Reservation key already used")
            return {"attempt_id": prior["attempt_id"], "state": prior["phase"]}
        if db.execute(
            "SELECT 1 FROM eigi_calls WHERE patient_id = ? AND phase != 'ended'",
            (patient_id,),
        ).fetchone():
            raise HTTPException(409, "Existing call requires reconciliation")
        created = records.create_manual_live_check_in(
            db, "eigi:" + key, patient_id, now()
        )
        db.execute(
            """INSERT INTO eigi_calls
            (attempt_id,patient_id,reservation_key,destination_hash,agent_id,created_at) VALUES (?,?,?,?,?,?)""",
            (
                created.initial_attempt_id,
                patient_id,
                key,
                binding(config, number),
                config["EIGI_AGENT_ID"],
                records.utc_text(now()),
            ),
        )
    return {"attempt_id": created.initial_attempt_id, "state": "reserved"}


@router.post("/attempts/{attempt_id}/dispatch")
def dispatch(request: Request, attempt_id: RecordID):
    return dispatch_attempt(db_path(request), authenticate(request), attempt_id)


def dispatch_attempt(path, config, attempt_id):
    public = urlsplit(os.getenv("OVOZ_PUBLIC_BASE_URL", ""))
    if (
        os.getenv("OVOZ_EIGI_TOOL_READY") != "1"
        or public.scheme != "https"
        or not public.hostname
        or public.username
        or public.password
        or public.query
        or public.fragment
    ):
        raise HTTPException(503, "Configure the HTTPS in-call tool before dispatch")
    carrier = os.getenv("EIGI_TELEPHONY_PROVIDER", "PLIVO")
    if carrier not in ("PLIVO", "TWILIO"):
        raise HTTPException(503, "Invalid Eigi telephony provider")
    with records.connection(path, write=True) as db:
        row = owned(db, attempt_id, config)
        number = destination(row["patient_id"])
        patient = records.patient_row(db, row["patient_id"], mode="live")
        if patient["consent_state"] in (
            "withdrawn",
            "refused",
        ) or not hmac.compare_digest(row["destination_hash"], binding(config, number)):
            raise HTTPException(403, "Recipient authorization changed")
        if row["phase"] != "reserved":
            raise HTTPException(409, "Dispatch already claimed; reconcile this attempt")
        # Commit BEFORE network I/O. A lost response must never cause a second dial.
        db.execute(
            "UPDATE eigi_calls SET phase = 'reconciling' WHERE attempt_id = ?",
            (attempt_id,),
        )
    payload = {
        "agent_id": config["EIGI_AGENT_ID"],
        "params": [
            {
                "mobile_number": number,
                "metadata": {
                    "ovoz_mode": "checkin",
                    "ovoz_attempt_id": attempt_id,
                    "ovoz_session_token": session_token(config, attempt_id),
                },
            }
        ],
        "telephony_provider": carrier,
        "is_test_call": True,
        "retry": {"max_retries": 0, "interval_minutes": 30},
    }
    caller = os.getenv("EIGI_FROM_NUMBER", "")
    if caller:
        payload["from_number"] = caller
    api(config, "calls/outbound", payload)
    # The documented create response has counts, not a guaranteed conversation ID.
    return {
        "attempt_id": attempt_id,
        "state": "reconciling",
        "detail": "Request submitted; reconcile provider outcome",
    }


class ToolTurn(Model):
    attempt_id: RecordID
    session_token: str = Field(min_length=64, max_length=64)
    key: Key
    after_turn_id: RecordID | None = None
    observation: dialogue.Observation


def tool_schema():
    # Keep the model-facing schema small; the discriminated server model still
    # enforces the exact fields for each observation before any record changes.
    schema = ToolTurn.model_json_schema()
    schema.pop("$defs", None)
    schema["properties"]["observation"] = {
        "type": "object",
        "required": ["kind"],
        "additionalProperties": False,
        "properties": {
            "kind": {
                "type": "string",
                "enum": [
                    "start",
                    "yes",
                    "no",
                    "unclear",
                    "withdraw",
                    "disconnect",
                    "missed_reason",
                    "glucose",
                    "bp",
                    "red_symptom",
                    "mood",
                    "medical_question",
                ],
            },
            "reason": {
                "type": "string",
                "enum": [
                    "forgot",
                    "ran_out",
                    "side_effect",
                    "cost",
                    "felt_not_needed",
                    "unknown",
                ],
            },
            "value": {"type": "integer", "minimum": 1, "maximum": 999},
            "systolic": {"type": "integer", "minimum": 1, "maximum": 999},
            "diastolic": {"type": "integer", "minimum": 1, "maximum": 999},
            "symptom": {
                "type": "string",
                "enum": ["chest_pain", "breathlessness", "fainting", "stroke_signs"],
            },
            "report": {"type": "string", "maxLength": 500},
            "context": {"type": "string", "maxLength": 500},
        },
    }
    # Gemini drops calls that fill an anyOf/null field; omit it for start, the server still accepts null.
    schema["properties"]["after_turn_id"] = {
        "type": "string",
        "pattern": "^[0-9a-f]{32}$",
        "description": "turn_id from the previous ovoz_observe result; omit for start",
    }
    return schema


@public_router.post("/observe")
def observe(request: Request, turn: ToolTurn):
    config = authenticate(request, "tool")
    if not hmac.compare_digest(
        turn.session_token, session_token(config, turn.attempt_id)
    ):
        raise HTTPException(401, "Invalid call authorization")
    with records.connection(db_path(request), write=True) as db:
        row = owned(db, turn.attempt_id, config)
        if row["phase"] not in (
            "reconciling",
            "active",
        ) or now() - datetime.fromisoformat(row["created_at"]) > timedelta(hours=1):
            raise HTTPException(409, "Call tool authorization is not active")
        if not hmac.compare_digest(
            row["destination_hash"], binding(config, destination(row["patient_id"]))
        ):
            raise HTTPException(403, "Recipient authorization changed")
        check_in = db.execute(
            "SELECT check_in_id FROM attempts WHERE id = ?", (turn.attempt_id,)
        ).fetchone()[0]
        result = dialogue.handle_turn(
            db,
            check_in,
            dialogue.Turn(**turn.model_dump(exclude={"session_token"})),
            now(),
            mode="live",
            on_events=HOOK,
        )
        db.execute(
            "UPDATE eigi_calls SET phase = 'active' WHERE attempt_id = ?",
            (turn.attempt_id,),
        )
        return result


class Reconcile(Model):
    conversation_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")


@router.post("/attempts/{attempt_id}/reconcile")
def reconcile(request: Request, attempt_id: RecordID, body: Reconcile):
    return reconcile_attempt(
        db_path(request), authenticate(request), attempt_id, body.conversation_id
    )


# Dose prompts name the routine; the white pill is due twice, so answers are keyed by dose time.
DOSE_TIMES = {"नाश्ते से पहले": "dose_before_breakfast", "चाय के बाद": "dose_after_tea",
              "रात के खाने के बाद": "dose_after_dinner", "नाश्ते के बाद": "dose_after_breakfast"}
REASONS = {"forgot", "ran_out", "side_effect", "cost", "felt_not_needed", "unknown"}


def analysis_answer(step, prompts, answers, state):
    """Map Eigi's post-call analysis to the observation for the current Ovoz step; missing means unclear."""
    def said(value):
        return {"kind": value if value in ("yes", "no") else "unclear"}

    def number(value):
        # Eigi returns Optional[int] fields as digit strings, e.g. "120".
        value = int(value) if isinstance(value, str) and value.strip().isdigit() else value
        return value if isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 999 else None

    urgent = answers.get("urgent_symptom")
    if urgent in dialogue.RED_SYMPTOMS and step not in ("identity", "consent", "red", "red_bp_confirm") and not state.get("red"):
        state["red"] = True
        return {"kind": "red_symptom", "symptom": urgent}
    if answers.get("withdraw") is True and step not in ("identity", "red", "red_bp_confirm"):
        return {"kind": "withdraw"}
    if step in ("identity", "consent", "glucose_measured", "bp_measured", *dialogue.SYMPTOM_STEPS):
        return said(answers.get(step))
    if step == "dose":
        state["dose"] = next((key for text, key in DOSE_TIMES.items() if any(text in p for p in prompts)), None)
        return said(answers.get(state["dose"]))
    if step == "missed_reason":
        reason = answers.get(f"{state.get('dose')}_reason")
        return {"kind": "missed_reason", "reason": reason if reason in REASONS else "unknown"}
    if step == "glucose_value":
        value = number(answers.get("glucose_value"))
        return {"kind": "glucose", "value": value} if value else {"kind": "no"}
    systolic, diastolic = number(answers.get("bp_systolic")), number(answers.get("bp_diastolic"))
    if step == "bp_value":
        return {"kind": "bp", "systolic": systolic, "diastolic": diastolic} if systolic or diastolic else {"kind": "no"}
    if step in ("glucose_confirm", "bp_confirm", "red_bp_confirm"):
        # Without an explicit yes the number stays unconfirmed; "no" would re-ask the value in a loop.
        return {"kind": "yes" if answers.get(step.removeprefix("red_").replace("confirm", "confirmed")) is True else "unclear"}
    if step == "red" and systolic and diastolic and not state.get("red_bp"):
        state["red_bp"] = True
        return {"kind": "bp", "systolic": systolic, "diastolic": diastolic}
    if step == "mood" and isinstance(answers.get("mood"), str) and answers["mood"].strip():
        return {"kind": "mood", "report": answers["mood"].strip()[:500]}
    if step == "mood":
        return {"kind": "unclear"}
    return {"kind": "disconnect"}


def replay_analysis(db, check_in_id, attempt_id, answers):
    """Feed post-call answers through the shared dialogue, exactly as a live tool loop would have."""
    state, turn_id, step, prompts = {}, None, None, []
    for number in range(80):  # Bounded: each unclear answer is retried at most twice by the dialogue.
        observation = {"kind": "start"} if turn_id is None else analysis_answer(step, prompts, answers, state)
        result = dialogue.handle_turn(
            db, check_in_id,
            dialogue.Turn(attempt_id=attempt_id, key=f"analysis-{number}", after_turn_id=turn_id, observation=observation),
            now(), mode="live", on_events=HOOK,
        )
        turn_id, step, prompts = result.turn_id, result.step, result.prompts
        if step == "closed":
            return
    raise HTTPException(502, "Call analysis did not close the check-in")


def call_answers(call):
    analysis = call.get("conversation_analysis")  # Live Eigi: a list holding one dict of fields.
    nested = analysis.values() if isinstance(analysis, dict) else analysis if isinstance(analysis, list) else ()
    for candidate in (analysis, *nested):
        if isinstance(candidate, dict) and "identity" in candidate:
            return candidate
    return None


def reconcile_attempt(path, config, attempt_id, conversation_id):
    result = api(config, "conversations/" + conversation_id)
    call = result.get("data", result)
    with records.connection(path, write=True) as db:
        row = owned(db, attempt_id, config)
        metadata = call.get("metadata", call.get("conversation_metadata", {}))
        # Live Eigi nests these under conversation_metadata (calling_type) and its dynamic_variables (our metadata).
        variables = metadata.get("dynamic_variables", metadata)
        if (
            call.get("conversation_id") != conversation_id
            or call.get("agent_id") != row["agent_id"]
            or call.get("conversation_type") != "TELEPHONY"
            or call.get("calling_type", metadata.get("calling_type")) != "OUTBOUND"
            or variables.get("ovoz_attempt_id") != attempt_id
            or row["phase"] == "reserved"
            or row["conversation_id"] not in (None, conversation_id)
        ):
            raise HTTPException(409, "Conversation does not match this attempt")
        status = call.get("conversation_status")
        if status not in ("COMPLETED", "DISCONNECTED", "FAILED", "IN_PROGRESS"):
            raise HTTPException(502, "Unrecognized Eigi conversation status")
        if row["phase"] == "ended":
            if row["terminal_status"] != status:
                raise HTTPException(409, "Conflicting terminal provider evidence")
            return {"state": "ended", "conversation_id": conversation_id}
        db.execute(
            "UPDATE eigi_calls SET conversation_id = ? WHERE attempt_id = ?",
            (conversation_id, attempt_id),
        )
        db.execute(
            "UPDATE attempts SET provider_call_id = ? WHERE id = ?",
            (conversation_id, attempt_id),
        )
        if status != "IN_PROGRESS":
            attempt = db.execute(
                "SELECT * FROM attempts WHERE id = ?", (attempt_id,)
            ).fetchone()
            if attempt["ended_at"] is None:
                checkpoint = db.execute(
                    """SELECT id FROM events WHERE attempt_id = ?
                    AND json_extract(payload,'$.type') = 'dialogue_checkpoint' ORDER BY sequence DESC LIMIT 1""",
                    (attempt_id,),
                ).fetchone()
                if checkpoint:
                    dialogue.handle_turn(
                        db,
                        attempt["check_in_id"],
                        dialogue.Turn(
                            attempt_id=attempt_id,
                            key="provider-disconnect",
                            after_turn_id=checkpoint["id"],
                            observation={"kind": "disconnect"},
                        ),
                        now(),
                        mode="live",
                        on_events=HOOK,
                    )
                elif call_answers(call) is not None:
                    replay_analysis(db, attempt["check_in_id"], attempt_id, call_answers(call))
                elif status == "COMPLETED" and call.get("conversation_transcript"):
                    raise HTTPException(409, "Call analysis not ready; reconcile again in a minute")
                else:
                    records.append_event(
                        db,
                        attempt["check_in_id"],
                        records.AppendEvent(
                            source=records.WORKER_SOURCE,
                            source_event_id="terminal:" + attempt_id,
                            speaker="system",
                            occurred_at=now(),
                            attempt_id=attempt_id,
                            payload={
                                "type": "call_outcome",
                                "outcome": "failed"
                                if status == "FAILED"
                                else "disconnected",
                            },
                        ),
                        now(),
                        mode="live",
                    )
            db.execute(
                "UPDATE eigi_calls SET phase = 'ended', terminal_status = ? WHERE attempt_id = ?",
                (status, attempt_id),
            )
        if status != "IN_PROGRESS":
            import live_jobs

            live_jobs.after_terminal(db, attempt_id, now())
        return {
            "state": "ended" if status != "IN_PROGRESS" else row["phase"],
            "conversation_id": conversation_id,
        }


@router.get("/attempts/{attempt_id}")
def detail(request: Request, attempt_id: RecordID):
    config = authenticate(request)
    with records.connection(db_path(request)) as db:
        owned(db, attempt_id, config)
        check_in = db.execute(
            "SELECT check_in_id FROM attempts WHERE id = ?", (attempt_id,)
        ).fetchone()[0]
        return records.read_check_in(db, check_in, mode="live")


# Deliberately no unauthenticated lifecycle webhook. Operator reconciliation fetches
# exact provider evidence; unsigned webhook bodies cannot modify clinical records.
@asynccontextmanager
async def ingress_lifespan(app):
    path = Path(os.getenv("DATABASE_PATH", ".data/ovoz.sqlite3"))
    records.initialize(path)
    initialize(path)
    app.state.eigi_db = path
    yield


ingress = FastAPI(
    lifespan=ingress_lifespan, docs_url=None, redoc_url=None, openapi_url=None
)


@public_router.post("/mcp")
async def mcp(request: Request):
    """Stateless JSON Streamable HTTP subset for Eigi's remote MCP connector."""
    authenticate(request, "tool")
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 16384:
            raise HTTPException(413, "Tool request too large")
    try:
        message = json.loads(raw)
    except (ValueError, RecursionError):
        raise HTTPException(400, "Invalid JSON-RPC request") from None
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        raise HTTPException(400, "Invalid JSON-RPC envelope")
    if not isinstance(message.get("params", {}), dict):
        raise HTTPException(400, "Invalid JSON-RPC parameters")
    method, identifier = message.get("method"), message.get("id")
    started, failure = time.monotonic(), None
    if identifier is None:
        from fastapi.responses import Response

        return Response(status_code=202)
    response = {"jsonrpc": "2.0", "id": identifier}
    if method == "initialize":
        version = message.get("params", {}).get("protocolVersion", "2024-11-05")
        if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            version = "2024-11-05"
        response["result"] = {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "ovoz", "version": "1.0.0"},
        }
    elif method == "ping":
        response["result"] = {}
    elif method == "tools/list":
        response["result"] = {
            "tools": [
                {
                    "name": "ovoz_observe",
                    "description": "Submit one explicit patient answer to the authorized Ovoz call. Speak the returned prompts, retain turn_id and wait for the next answer. Never invent confirmation.",
                    "inputSchema": tool_schema(),
                },
                {
                    "name": "ovoz_authorize_transfer",
                    "description": "After an active red interruption, persist and authorize one doctor transfer intent. Call the configured native transfer_call only if allowed is true. This is not a confirmed bridge.",
                    "inputSchema": TransferRequest.model_json_schema(),
                },
                {
                    "name": "ovoz_alert_receipt",
                    "description": "For an authorized care-team alert call: record explicit human receipt. Set acknowledge true only for a verified doctor role explicitly acknowledging this incident; receipt alone does not resolve it.",
                    "inputSchema": AlertReceipt.model_json_schema(),
                },
            ]
        }
    elif method == "tools/call":
        params = message.get("params", {})
        if params.get("name") not in (
            "ovoz_observe",
            "ovoz_authorize_transfer",
            "ovoz_alert_receipt",
        ):
            response["error"] = {"code": -32602, "message": "Unknown tool"}
        else:
            from pydantic import ValidationError

            try:
                arguments = params.get("arguments", {})
                if params["name"] == "ovoz_observe":
                    result = observe(
                        request, ToolTurn.model_validate(arguments)
                    ).model_dump()
                elif params["name"] == "ovoz_authorize_transfer":
                    result = transfer_intent(
                        request, TransferRequest.model_validate(arguments)
                    )
                else:
                    result = alert_receipt(
                        request, AlertReceipt.model_validate(arguments)
                    )
                response["result"] = {
                    "content": [
                        {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
                    ]
                }
            except (HTTPException, ValidationError, sqlite3.Error) as error:
                failure = getattr(error, "detail", None) or type(error).__name__
                response["result"] = {
                    "isError": True,
                    "content": [
                        {
                            "type": "text",
                            "text": "Observation was not accepted. Stop collection; ask the operator to check call state.",
                        }
                    ],
                }
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    params = message.get("params", {})
    arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
    # Never log values: argument names and token length only, to see what Eigi substitutes.
    LOG.warning(
        "mcp method=%s tool=%s arg_keys=%s token_len=%s failure=%s ms=%d",
        method, params.get("name"), sorted(arguments), len(str(arguments.get("session_token", ""))),
        failure, (time.monotonic() - started) * 1000,
    )
    return response


# Register after defining the MCP route as FastAPI copies router routes on inclusion.
ingress.include_router(public_router)


@router.get("/follow-up")
def live_follow_up(request: Request):
    authenticate(request)
    with records.connection(db_path(request)) as db:
        return {
            "incidents": follow_up.visible_incidents(db, mode="live"),
            "tasks": follow_up.tasks(db, mode="live"),
        }


class HandoffReport(Model):
    outcome: str = Field(pattern=r"^(connected|failed|unanswered)$")
    evidence: str = Field(min_length=10, max_length=500)


@router.post("/incidents/{incident_id}/handoff-report")
def handoff_report(request: Request, incident_id: RecordID, body: HandoffReport):
    authenticate(request)
    key = request.headers.get("idempotency-key", "")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}", key):
        raise HTTPException(400, "Idempotency-Key is required")
    with records.connection(db_path(request), write=True) as db:
        visible = follow_up.visible_incidents(db, incident_id, mode="live")
        if not visible:
            raise HTTPException(404, "Incident not found")
        incident = visible[0]
        prior = db.execute(
            "SELECT occurred_at FROM events WHERE check_in_id=? AND source='operator-transfer' AND source_event_id=?",
            (incident.check_in_id, key),
        ).fetchone()
        occurred_at = datetime.fromisoformat(prior["occurred_at"]) if prior else now()
        event = records.append_event(
            db,
            incident.check_in_id,
            records.AppendEvent(
                source="operator-transfer",
                source_event_id=key,
                speaker="operator",
                occurred_at=occurred_at,
                payload={
                    "type": "utterance",
                    "text": json.dumps(
                        {
                            "outcome": body.outcome,
                            "evidence": body.evidence,
                            "actor": "authorized-test-operator",
                        },
                        ensure_ascii=False,
                    ),
                },
            ),
            now(),
            mode="live",
        )
        db.execute(
            "UPDATE incidents SET handoff_state=? WHERE id=?",
            ("operator_reported_" + body.outcome, incident_id),
        )
        return {
            "state": "operator_reported_" + body.outcome,
            "evidence_event_id": event.id,
            "acknowledged": incident.acknowledgement is not None,
        }


@router.post("/incidents/{incident_id}/{action}")
def live_incident(request: Request, incident_id: RecordID, action: str):
    authenticate(request)
    if action not in ("acknowledge", "resolve"):
        raise HTTPException(404, "Unknown incident action")
    with records.connection(db_path(request), write=True) as db:
        function = (
            follow_up.acknowledge if action == "acknowledge" else follow_up.resolve
        )
        return function(
            db, incident_id, now(), mode="live", actor="authorized-test-operator"
        )


@router.post("/tasks/{task_id}/complete")
def live_task(request: Request, task_id: RecordID, body: CompleteTask):
    authenticate(request)
    with records.connection(db_path(request), write=True) as db:
        return follow_up.complete_task(
            db, task_id, body.note, now(), mode="live", actor="authorized-test-operator"
        )


class TransferRequest(Model):
    attempt_id: RecordID
    session_token: str = Field(min_length=64, max_length=64)


class AlertReceipt(Model):
    action_key: Key
    delivery_token: str = Field(min_length=64, max_length=64)
    acknowledge: bool = False


def transfer_intent(request, body):
    import live_alerts

    config = authenticate(request, "tool")
    if not hmac.compare_digest(
        body.session_token, session_token(config, body.attempt_id)
    ):
        raise HTTPException(401, "Invalid call authorization")
    with records.connection(db_path(request), write=True) as db:
        return live_alerts.authorize_transfer(db, body.attempt_id, config, now())


def alert_receipt(request, body):
    import live_alerts

    config = authenticate(request, "tool")
    with records.connection(db_path(request), write=True) as db:
        return live_alerts.receipt(
            db,
            body.action_key,
            body.delivery_token,
            config,
            now(),
            acknowledge=body.acknowledge,
        )


class TelegramSend(Model):
    """Explicit send intent; recipients cannot be supplied by the client."""


@router.post("/attempts/{attempt_id}/telegram")
def telegram_send(request: Request, attempt_id: RecordID, body: TelegramSend):
    """Send one saved role-play summary to the server-configured Telegram recipient."""
    import telegram_summary

    config = authenticate(request)
    path = db_path(request)
    with records.connection(path) as db:
        row = owned(db, attempt_id, config)
        destination(row["patient_id"])
        call = db.execute("SELECT check_in_id FROM attempts WHERE id=?", (attempt_id,)).fetchone()
    return telegram_summary.dispatch(path, call["check_in_id"])
