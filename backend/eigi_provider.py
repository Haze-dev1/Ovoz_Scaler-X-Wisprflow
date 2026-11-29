"""Eigi voice boundary. Shared dialogue owns records; external delivery stays explicit."""

import hashlib
import hmac
import json
import os
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from functools import partial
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

router = APIRouter(prefix="/api/live/eigi")
public_router = APIRouter(prefix="/api/providers/eigi")
ID = re.compile(r"[a-f0-9]{24}\Z")
NUMBER = re.compile(r"\+[1-9][0-9]{6,14}\Z")
HOOK = partial(follow_up.route_events, mode="live", accelerated=False)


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
    config = authenticate(request)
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
    with records.connection(db_path(request), write=True) as db:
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
    config = authenticate(request)
    result = api(config, "conversations/" + body.conversation_id)
    call = result.get("data", result)
    with records.connection(db_path(request), write=True) as db:
        row = owned(db, attempt_id, config)
        metadata = call.get("metadata", call.get("conversation_metadata", {}))
        if (
            call.get("conversation_id") != body.conversation_id
            or call.get("agent_id") != row["agent_id"]
            or call.get("conversation_type") != "TELEPHONY"
            or call.get("calling_type") != "OUTBOUND"
            or metadata.get("ovoz_attempt_id") != attempt_id
            or row["phase"] == "reserved"
            or row["conversation_id"] not in (None, body.conversation_id)
        ):
            raise HTTPException(409, "Conversation does not match this attempt")
        status = call.get("conversation_status")
        if status not in ("COMPLETED", "DISCONNECTED", "FAILED", "IN_PROGRESS"):
            raise HTTPException(502, "Unrecognized Eigi conversation status")
        if row["phase"] == "ended":
            if row["terminal_status"] != status:
                raise HTTPException(409, "Conflicting terminal provider evidence")
            return {"state": "ended", "conversation_id": body.conversation_id}
        db.execute(
            "UPDATE eigi_calls SET conversation_id = ? WHERE attempt_id = ?",
            (body.conversation_id, attempt_id),
        )
        db.execute(
            "UPDATE attempts SET provider_call_id = ? WHERE id = ?",
            (body.conversation_id, attempt_id),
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
                else:
                    records.append_event(
                        db,
                        attempt["check_in_id"],
                        records.AppendEvent(
                            source="eigi",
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
        return {
            "state": "ended" if status != "IN_PROGRESS" else row["phase"],
            "conversation_id": body.conversation_id,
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
                }
            ]
        }
    elif method == "tools/call":
        params = message.get("params", {})
        if params.get("name") != "ovoz_observe":
            response["error"] = {"code": -32602, "message": "Unknown tool"}
        else:
            from pydantic import ValidationError

            try:
                result = observe(
                    request, ToolTurn.model_validate(params.get("arguments", {}))
                )
                response["result"] = {
                    "content": [{"type": "text", "text": result.model_dump_json()}]
                }
            except (HTTPException, ValidationError):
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
