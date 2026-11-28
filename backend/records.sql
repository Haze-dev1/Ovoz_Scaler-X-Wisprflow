CREATE TABLE IF NOT EXISTS demo_patients (
    id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, age INTEGER NOT NULL,
    location TEXT NOT NULL, timezone TEXT NOT NULL
);
ALTER TABLE demo_patients ADD COLUMN synthetic INTEGER NOT NULL DEFAULT 1 CHECK (synthetic IN (0, 1));
ALTER TABLE demo_patients ADD COLUMN routine_time TEXT NOT NULL DEFAULT '09:00';
ALTER TABLE demo_patients ADD COLUMN consent_state TEXT NOT NULL DEFAULT 'unknown'
    CHECK (consent_state IN ('unknown', 'granted', 'refused', 'withdrawn'));
ALTER TABLE demo_patients ADD COLUMN consent_script_version TEXT;
ALTER TABLE demo_patients ADD COLUMN consent_at TEXT;
ALTER TABLE demo_patients ADD COLUMN consent_event_id TEXT REFERENCES events(id);

CREATE TABLE recipients (
    patient_id TEXT NOT NULL REFERENCES demo_patients(id),
    role TEXT NOT NULL CHECK (role IN ('family', 'asha', 'doctor')),
    name TEXT NOT NULL,
    PRIMARY KEY (patient_id, role)
);
CREATE TABLE prescriptions (
    id TEXT PRIMARY KEY NOT NULL,
    patient_id TEXT NOT NULL REFERENCES demo_patients(id),
    medicine TEXT NOT NULL, description TEXT NOT NULL,
    UNIQUE (patient_id, id)
);
CREATE TABLE dose_times (
    prescription_id TEXT NOT NULL REFERENCES prescriptions(id),
    local_time TEXT NOT NULL, routine TEXT NOT NULL,
    PRIMARY KEY (prescription_id, local_time)
);

CREATE TABLE check_ins (
    id TEXT PRIMARY KEY NOT NULL,
    patient_id TEXT NOT NULL REFERENCES demo_patients(id),
    local_date TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('manual', 'scheduled', 'scenario')),
    scenario_run_id TEXT,
    mode TEXT NOT NULL CHECK (mode IN ('demo', 'live')),
    idempotency_key TEXT NOT NULL, request_json TEXT NOT NULL,
    lifecycle TEXT NOT NULL DEFAULT 'pending' CHECK (lifecycle IN ('pending', 'in_progress', 'partial', 'completed')),
    outcome TEXT CHECK (outcome IN ('completed', 'busy', 'no_answer', 'wrong_person', 'refused', 'disconnected', 'failed')),
    severity TEXT CHECK (severity IN ('normal', 'warning', 'red')),
    rule_reasons TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(rule_reasons)),
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, started_at TEXT, ended_at TEXT,
    CHECK ((origin = 'scenario') = (scenario_run_id IS NOT NULL)),
    UNIQUE (patient_id, idempotency_key), UNIQUE (id, patient_id)
);
CREATE UNIQUE INDEX scheduled_day ON check_ins(patient_id, local_date) WHERE origin = 'scheduled';
CREATE UNIQUE INDEX scenario_run ON check_ins(patient_id, scenario_run_id) WHERE origin = 'scenario';
CREATE INDEX recent_check_ins ON check_ins(created_at DESC, id DESC);

CREATE TABLE attempts (
    id TEXT PRIMARY KEY NOT NULL,
    check_in_id TEXT NOT NULL, patient_id TEXT NOT NULL,
    number INTEGER NOT NULL CHECK (number BETWEEN 1 AND 3),
    due_at TEXT NOT NULL, started_at TEXT, ended_at TEXT, provider_call_id TEXT UNIQUE,
    outcome TEXT CHECK (outcome IN ('completed', 'busy', 'no_answer', 'wrong_person', 'refused', 'disconnected', 'failed')),
    FOREIGN KEY (check_in_id, patient_id) REFERENCES check_ins(id, patient_id),
    UNIQUE (check_in_id, number), UNIQUE (check_in_id, id)
);
CREATE UNIQUE INDEX active_attempt ON attempts(patient_id) WHERE started_at IS NOT NULL AND ended_at IS NULL;

CREATE TABLE dose_opportunities (
    id TEXT PRIMARY KEY NOT NULL,
    check_in_id TEXT NOT NULL, patient_id TEXT NOT NULL, prescription_id TEXT NOT NULL,
    medicine TEXT NOT NULL, description TEXT NOT NULL, routine TEXT NOT NULL, due_at TEXT NOT NULL,
    FOREIGN KEY (check_in_id, patient_id) REFERENCES check_ins(id, patient_id),
    FOREIGN KEY (patient_id, prescription_id) REFERENCES prescriptions(patient_id, id),
    UNIQUE (check_in_id, prescription_id, due_at), UNIQUE (check_in_id, id)
);

CREATE TABLE events (
    id TEXT PRIMARY KEY NOT NULL,
    check_in_id TEXT NOT NULL REFERENCES check_ins(id), attempt_id TEXT,
    source TEXT NOT NULL, source_event_id TEXT NOT NULL,
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    speaker TEXT NOT NULL CHECK (speaker IN ('patient', 'assistant', 'operator', 'system')),
    payload TEXT NOT NULL CHECK (json_valid(payload)),
    occurred_at TEXT NOT NULL, recorded_at TEXT NOT NULL,
    corrects_event_id TEXT, confirms_event_id TEXT, request_json TEXT NOT NULL,
    FOREIGN KEY (check_in_id, attempt_id) REFERENCES attempts(check_in_id, id),
    FOREIGN KEY (check_in_id, corrects_event_id) REFERENCES events(check_in_id, id),
    FOREIGN KEY (check_in_id, confirms_event_id) REFERENCES events(check_in_id, id),
    UNIQUE (check_in_id, id), UNIQUE (check_in_id, sequence),
    UNIQUE (check_in_id, source, source_event_id)
);
-- Current pointers; event rows retain the full history and the original values.
CREATE TABLE dose_responses (
    check_in_id TEXT NOT NULL, opportunity_id TEXT NOT NULL, event_id TEXT NOT NULL,
    PRIMARY KEY (check_in_id, opportunity_id),
    FOREIGN KEY (check_in_id, opportunity_id) REFERENCES dose_opportunities(check_in_id, id),
    FOREIGN KEY (check_in_id, event_id) REFERENCES events(check_in_id, id)
);
CREATE TABLE readings (
    check_in_id TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('glucose', 'bp')),
    event_id TEXT NOT NULL, confirmation_event_id TEXT,
    PRIMARY KEY (check_in_id, kind),
    FOREIGN KEY (check_in_id, event_id) REFERENCES events(check_in_id, id),
    FOREIGN KEY (check_in_id, confirmation_event_id) REFERENCES events(check_in_id, id)
);

CREATE TABLE asha_tasks (
    id TEXT PRIMARY KEY NOT NULL,
    check_in_id TEXT NOT NULL, patient_id TEXT NOT NULL,
    reason TEXT NOT NULL, priority TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('open', 'completed')),
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    completed_at TEXT, completed_by TEXT, completion_note TEXT,
    FOREIGN KEY (check_in_id, patient_id) REFERENCES check_ins(id, patient_id)
);
CREATE TABLE incidents (
    id TEXT PRIMARY KEY NOT NULL,
    check_in_id TEXT NOT NULL UNIQUE REFERENCES check_ins(id), source_event_id TEXT NOT NULL,
    rule_reasons TEXT NOT NULL CHECK (json_valid(rule_reasons)),
    created_at TEXT NOT NULL, handoff_state TEXT NOT NULL, acknowledgement_due_at TEXT NOT NULL,
    FOREIGN KEY (check_in_id, source_event_id) REFERENCES events(check_in_id, id),
    UNIQUE (check_in_id, id)
);
CREATE TABLE incident_events (
    id TEXT PRIMARY KEY NOT NULL, incident_id TEXT NOT NULL REFERENCES incidents(id),
    kind TEXT NOT NULL CHECK (kind IN ('acknowledged', 'resolved')),
    actor TEXT NOT NULL, method TEXT NOT NULL, occurred_at TEXT NOT NULL, note TEXT,
    UNIQUE (incident_id, kind)
);
CREATE TABLE recipient_actions (
    sequence INTEGER PRIMARY KEY, action_key TEXT NOT NULL UNIQUE,
    check_in_id TEXT NOT NULL, patient_id TEXT NOT NULL, incident_id TEXT,
    recipient_role TEXT NOT NULL, purpose TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('demo', 'live')),
    status TEXT NOT NULL CHECK (status IN ('created', 'simulated', 'attempted', 'delivered', 'failed', 'cancelled')),
    provider_id TEXT, failure_reason TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    FOREIGN KEY (check_in_id, patient_id) REFERENCES check_ins(id, patient_id),
    FOREIGN KEY (patient_id, recipient_role) REFERENCES recipients(patient_id, role),
    FOREIGN KEY (check_in_id, incident_id) REFERENCES incidents(check_in_id, id),
    UNIQUE (check_in_id, action_key)
);
-- SQLite NULLs do not compare equal in unique indexes.
CREATE UNIQUE INDEX check_in_action ON recipient_actions(check_in_id, recipient_role, purpose) WHERE incident_id IS NULL;
CREATE UNIQUE INDEX incident_action ON recipient_actions(incident_id, recipient_role, purpose) WHERE incident_id IS NOT NULL;
CREATE TABLE due_jobs (
    job_key TEXT PRIMARY KEY NOT NULL,
    kind TEXT NOT NULL, check_in_id TEXT NOT NULL REFERENCES check_ins(id),
    attempt_id TEXT, incident_id TEXT, action_key TEXT,
    due_at TEXT NOT NULL, state TEXT NOT NULL CHECK (state IN ('pending', 'claimed', 'completed', 'failed', 'cancelled')),
    claimed_at TEXT, lease_until TEXT, attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0), outcome TEXT,
    FOREIGN KEY (check_in_id, attempt_id) REFERENCES attempts(check_in_id, id),
    FOREIGN KEY (check_in_id, incident_id) REFERENCES incidents(check_in_id, id),
    FOREIGN KEY (check_in_id, action_key) REFERENCES recipient_actions(check_in_id, action_key)
);
CREATE INDEX pending_jobs ON due_jobs(state, due_at);
