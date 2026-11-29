import asyncio
import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, time, timezone
from functools import partial
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

import dialogue
import eigi_provider
import follow_up
import jobs
import live_boundary
import live_jobs
import records
import telegram_summary
from record_models import (
    AppendEvent, CheckInDetail, CheckInSummary, CreateCheckIn, CreatedCheckIn,
    CompleteTask, DialogueCheckpoint, FollowUp, FollowUpTask, Incident, Key, Mode, Patient, RecordID,
    ResolveIncident, SavedEvent, Model,
)

DATABASE_PATH = Path(os.environ.get('DATABASE_PATH', '.data/ovoz.sqlite3'))
NOT_FOUND = {404: {'description': 'Record not found'}}
CONFLICT = {409: {'description': 'Incompatible key reuse or conflicting record'}}
LOG = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def run_worker(worker: jobs.Worker, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(worker.tick)
        except Exception:  # noqa: BLE001 - an uncaught error would end the task silently and stop all follow-up
            LOG.exception('Background job tick failed')
        try:
            await asyncio.wait_for(stop.wait(), timeout=1)
        except TimeoutError:
            pass


def routing_hook() -> records.OnEvents:
    return partial(jobs.on_events, accelerated=os.environ.get('OVOZ_DEMO_ACK_ACCELERATED') == '1')


@asynccontextmanager
async def lifespan(app: FastAPI):
    records.initialize(DATABASE_PATH)
    eigi_provider.initialize(DATABASE_PATH)
    app.state.eigi_db = DATABASE_PATH
    async with live_boundary.lifespan(app, DATABASE_PATH):
        stop = asyncio.Event()
        task = None
        if os.environ.get('OVOZ_DEMO_WORKER', '1') == '1':
            task = asyncio.create_task(run_worker(jobs.Worker(DATABASE_PATH, utc_now), stop))
        live_task = asyncio.create_task(run_worker(live_jobs.Worker(DATABASE_PATH, utc_now), stop))
        try:
            yield
        finally:
            stop.set()
            if task is not None:
                await task
            await live_task


app = FastAPI(title='Ovoz', lifespan=lifespan)
app.include_router(live_boundary.router)
app.include_router(eigi_provider.router)


@app.exception_handler(sqlite3.OperationalError)
async def storage_unavailable(_, __):
    return JSONResponse(status_code=503, content={'detail': 'Demo storage unavailable'})


@app.get('/api/health')
def health():
    with records.connection(DATABASE_PATH) as db:
        if not records.ready(db):
            raise HTTPException(503, 'Demo storage not ready')
    return {'status': 'ready', 'mode': 'demo', 'storage': os.getenv('OVOZ_STORAGE', 'sqlite')}


@app.get('/api/capabilities')
def capabilities():
    return {'mode': 'demo', 'live': eigi_provider.readiness(), 'telegram_demo': telegram_summary.demo_readiness()}


@app.get('/api/patients/{patient_id}', responses=NOT_FOUND)
def patient(patient_id: Key) -> Patient:
    with records.connection(DATABASE_PATH) as db:
        return records.read_patient(db, patient_id)


@app.post('/api/check-ins', status_code=201,
          responses=NOT_FOUND | CONFLICT | {403: {'description': 'Live records are disabled'}})
def create_check_in(request: CreateCheckIn, idempotency_key: Annotated[Key, Header()]) -> CreatedCheckIn:
    if idempotency_key.startswith(jobs.SCHEDULE_PREFIX):
        raise HTTPException(422, 'Idempotency key is reserved for scheduled work')
    now = utc_now()
    with records.connection(DATABASE_PATH, write=True) as db:
        # Replays represent the morning routine even when launched before breakfast or after dinner.
        morning = (datetime.combine(request.local_date, time(9), tzinfo=ZoneInfo('Asia/Kolkata'))
                   if request.origin == 'scenario' else None)
        call = records.create_check_in(db, idempotency_key, request, now, scheduled_for=morning)
        if request.origin == 'scheduled':
            jobs.register_scheduled(db, call, now)
        return call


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
        if request.source in (dialogue.SOURCE, records.WORKER_SOURCE) or isinstance(request.payload, (DialogueCheckpoint, FollowUp)):
            raise HTTPException(422, 'Source or payload is reserved for internal events')
        if dialogue.is_managed(db, check_in_id):
            raise HTTPException(409, 'Use the dialogue route for this check-in')
        return records.append_event(db, check_in_id, request, utc_now(), on_events=routing_hook())


@app.post('/api/check-ins/{check_in_id}/dialogue', status_code=201, responses=NOT_FOUND | CONFLICT)
def dialogue_turn(check_in_id: RecordID, request: dialogue.Turn) -> dialogue.TurnResult:
    with records.connection(DATABASE_PATH, write=True) as db:
        return dialogue.handle_turn(db, check_in_id, request, utc_now(), on_events=routing_hook())


@app.get('/api/tasks')
def list_tasks() -> list[FollowUpTask]:
    with records.connection(DATABASE_PATH) as db:
        return follow_up.tasks(db)


@app.post('/api/tasks/{task_id}/complete', responses=NOT_FOUND | CONFLICT)
def complete_task(task_id: RecordID, request: CompleteTask) -> FollowUpTask:
    with records.connection(DATABASE_PATH, write=True) as db:
        return follow_up.complete_task(db, task_id, request.note, utc_now())


@app.get('/api/incidents')
def list_incidents() -> list[Incident]:
    with records.connection(DATABASE_PATH) as db:
        return follow_up.visible_incidents(db)


@app.post('/api/incidents/{incident_id}/acknowledge', responses=NOT_FOUND)
def acknowledge_incident(incident_id: RecordID) -> Incident:
    with records.connection(DATABASE_PATH, write=True) as db:
        return follow_up.acknowledge(db, incident_id, utc_now())


@app.post('/api/incidents/{incident_id}/resolve', responses=NOT_FOUND | CONFLICT)
def resolve_incident(incident_id: RecordID, _: ResolveIncident) -> Incident:
    with records.connection(DATABASE_PATH, write=True) as db:
        return follow_up.resolve(db, incident_id, utc_now())


class SampleTelegramSend(Model):
    """The browser may select a sample, never a recipient or message."""


@app.post('/api/demo/telegram/{check_in_id}')
def send_sample_telegram(check_in_id: RecordID, body: SampleTelegramSend):
    """Send one finished sample to the opted-in server-configured private chat."""
    return telegram_summary.dispatch_demo(DATABASE_PATH, check_in_id)
