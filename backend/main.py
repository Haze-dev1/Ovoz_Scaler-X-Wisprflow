import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

import dialogue
import records
from record_models import (
    AppendEvent, CheckInDetail, CheckInSummary, CreateCheckIn, CreatedCheckIn,
    DialogueCheckpoint, FollowUp, Key, Mode, Patient, RecordID, SavedEvent,
)

DATABASE_PATH = Path(os.environ.get('DATABASE_PATH', '.data/ovoz.sqlite3'))
NOT_FOUND = {404: {'description': 'Record not found'}}
CONFLICT = {409: {'description': 'Incompatible key reuse or conflicting record'}}


@asynccontextmanager
async def lifespan(_: FastAPI):
    records.initialize(DATABASE_PATH)
    yield


app = FastAPI(title='Ovoz', lifespan=lifespan)


@app.exception_handler(sqlite3.OperationalError)
async def storage_unavailable(_, __):
    return JSONResponse(status_code=503, content={'detail': 'Demo storage unavailable'})


@app.get('/api/health')
def health():
    with records.connection(DATABASE_PATH) as db:
        if not records.ready(db):
            raise HTTPException(503, 'Demo storage not ready')
    return {'status': 'ready', 'mode': 'demo', 'storage': 'sqlite'}


@app.get('/api/capabilities')
def capabilities():
    return {'mode': 'demo', 'live': {'available': False, 'reason': 'key not set'}}


@app.get('/api/patients/{patient_id}', responses=NOT_FOUND)
def patient(patient_id: Key) -> Patient:
    with records.connection(DATABASE_PATH) as db:
        return records.read_patient(db, patient_id)


@app.post('/api/check-ins', status_code=201,
          responses=NOT_FOUND | CONFLICT | {403: {'description': 'Live records are disabled'}})
def create_check_in(request: CreateCheckIn, idempotency_key: Annotated[Key, Header()]) -> CreatedCheckIn:
    with records.connection(DATABASE_PATH, write=True) as db:
        return records.create_check_in(db, idempotency_key, request, datetime.now(timezone.utc))


@app.get('/api/check-ins')
def list_check_ins(
    patient_id: Key | None = None, mode: Mode | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
) -> list[CheckInSummary]:
    with records.connection(DATABASE_PATH) as db:
        return records.list_check_ins(db, patient_id, mode, limit, offset)


@app.get('/api/check-ins/{check_in_id}', responses=NOT_FOUND)
def read_check_in(check_in_id: RecordID) -> CheckInDetail:
    with records.connection(DATABASE_PATH) as db:
        return records.read_check_in(db, check_in_id)


@app.post('/api/check-ins/{check_in_id}/events', status_code=201, responses=NOT_FOUND | CONFLICT)
def append_event(check_in_id: RecordID, request: AppendEvent) -> SavedEvent:
    with records.connection(DATABASE_PATH, write=True) as db:
        if request.source == dialogue.SOURCE or isinstance(request.payload, (DialogueCheckpoint, FollowUp)):
            raise HTTPException(422, 'Use the dialogue route for dialogue events')
        if dialogue.is_managed(db, check_in_id):
            raise HTTPException(409, 'Use the dialogue route for this check-in')
        return records.append_event(db, check_in_id, request, datetime.now(timezone.utc))


@app.post('/api/check-ins/{check_in_id}/dialogue', status_code=201, responses=NOT_FOUND | CONFLICT)
def dialogue_turn(check_in_id: RecordID, request: dialogue.Turn) -> dialogue.TurnResult:
    with records.connection(DATABASE_PATH, write=True) as db:
        return dialogue.handle_turn(db, check_in_id, request, datetime.now(timezone.utc))
