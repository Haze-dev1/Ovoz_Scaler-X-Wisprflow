import os
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", ".data/ovoz.sqlite3"))
DEMO_PATIENT = ("kamla-devi", "Kamla Devi", 67, "Sitapur, Uttar Pradesh", "Asia/Kolkata")


class DemoPatient(BaseModel):
    id: str
    name: str
    age: int
    location: str
    timezone: str


def seed_database() -> None:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATABASE_PATH)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS demo_patients (
                id TEXT PRIMARY KEY NOT NULL,
                name TEXT NOT NULL,
                age INTEGER NOT NULL,
                location TEXT NOT NULL,
                timezone TEXT NOT NULL
            )
            """)
        db.execute(
            "INSERT INTO demo_patients VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
            DEMO_PATIENT,
        )


def read_patient(patient_id: str) -> DemoPatient | None:
    try:
        with closing(sqlite3.connect(f"{DATABASE_PATH.resolve().as_uri()}?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute("SELECT * FROM demo_patients WHERE id = ?", (patient_id,)).fetchone()
    except sqlite3.Error as exc:
        raise HTTPException(503, "Demo storage unavailable") from exc
    return DemoPatient(**dict(row)) if row is not None else None


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_database()
    yield


app = FastAPI(title="Ovoz", lifespan=lifespan)


@app.get("/api/health")
def health():
    if read_patient(DEMO_PATIENT[0]) is None:
        raise HTTPException(503, "Demo seed unavailable")
    return {"status": "ready", "mode": "demo", "storage": "sqlite"}


@app.get("/api/capabilities")
def capabilities():
    return {"mode": "demo", "live": {"available": False, "reason": "key not set"}}


@app.get("/api/patients/{patient_id}")
def patient(patient_id: str) -> DemoPatient:
    result = read_patient(patient_id)
    if result is None:
        raise HTTPException(404, "Demo patient not found")
    return result
