-- One authoritative hosted store. No table is placed in an exposed public schema.
CREATE SCHEMA IF NOT EXISTS ovoz;
REVOKE ALL ON SCHEMA ovoz FROM PUBLIC, anon;
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ovoz_backend') THEN
  CREATE ROLE ovoz_backend LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
 END IF;
END $$;
SET search_path TO ovoz, pg_catalog;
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
    rule_reasons TEXT NOT NULL DEFAULT '[]' CHECK ((rule_reasons::jsonb IS NOT NULL)),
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
    payload TEXT NOT NULL CHECK ((payload::jsonb IS NOT NULL)),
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
    rule_reasons TEXT NOT NULL CHECK ((rule_reasons::jsonb IS NOT NULL)),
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
    sequence BIGSERIAL PRIMARY KEY, action_key TEXT NOT NULL UNIQUE,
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

ALTER TABLE demo_patients ADD COLUMN consent_event_id TEXT REFERENCES events(id);
ALTER TABLE recipient_actions ADD COLUMN payload TEXT NOT NULL DEFAULT '{}' CHECK ((payload::jsonb IS NOT NULL));
CREATE UNIQUE INDEX asha_task_check_in ON asha_tasks(check_in_id);
CREATE INDEX check_in_patient_date ON check_ins(patient_id, local_date);
CREATE TABLE incident_evidence (
    check_in_id TEXT NOT NULL, incident_id TEXT NOT NULL, event_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (incident_id, event_id, reason),
    FOREIGN KEY (check_in_id, incident_id) REFERENCES incidents(check_in_id, id),
    FOREIGN KEY (check_in_id, event_id) REFERENCES events(check_in_id, id)
);

CREATE TABLE ovoz_schema (version INTEGER NOT NULL);
INSERT INTO ovoz_schema VALUES (2);
CREATE TABLE eigi_calls (
 attempt_id TEXT PRIMARY KEY REFERENCES attempts(id),patient_id TEXT NOT NULL,
 reservation_key TEXT NOT NULL UNIQUE,destination_hash TEXT NOT NULL,agent_id TEXT NOT NULL,
 phase TEXT NOT NULL DEFAULT 'reserved' CHECK(phase IN ('reserved','reconciling','active','ended')),
 conversation_id TEXT UNIQUE,created_at TEXT NOT NULL,terminal_status TEXT);
CREATE UNIQUE INDEX eigi_active_patient ON eigi_calls(patient_id) WHERE phase!='ended';
CREATE TABLE recipient_access (user_id UUID NOT NULL,patient_id TEXT NOT NULL REFERENCES demo_patients(id),PRIMARY KEY(user_id,patient_id));
GRANT USAGE, CREATE ON SCHEMA ovoz TO ovoz_backend;
GRANT ALL ON ALL TABLES IN SCHEMA ovoz TO ovoz_backend;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA ovoz TO ovoz_backend;
ALTER DEFAULT PRIVILEGES IN SCHEMA ovoz GRANT ALL ON TABLES TO ovoz_backend;
ALTER DEFAULT PRIVILEGES IN SCHEMA ovoz GRANT USAGE,SELECT ON SEQUENCES TO ovoz_backend;
GRANT USAGE ON SCHEMA ovoz TO authenticated;
ALTER TABLE demo_patients ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON demo_patients TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE recipients ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON recipients TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE prescriptions ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON prescriptions TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE dose_times ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON dose_times TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE check_ins ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON check_ins TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE attempts ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON attempts TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE dose_opportunities ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON dose_opportunities TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON events TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE dose_responses ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON dose_responses TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE readings ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON readings TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE asha_tasks ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON asha_tasks TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE incidents ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON incidents TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE incident_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON incident_events TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE recipient_actions ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON recipient_actions TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE due_jobs ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON due_jobs TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE incident_evidence ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON incident_evidence TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE ovoz_schema ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON ovoz_schema TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE eigi_calls ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON eigi_calls TO ovoz_backend USING(true) WITH CHECK(true);
ALTER TABLE recipient_access ENABLE ROW LEVEL SECURITY;
CREATE POLICY backend_access ON recipient_access TO ovoz_backend USING(true) WITH CHECK(true);
GRANT SELECT ON demo_patients TO authenticated;
CREATE POLICY recipient_read ON demo_patients FOR SELECT TO authenticated USING (synthetic=0 AND id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON recipients TO authenticated;
CREATE POLICY recipient_read ON recipients FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON prescriptions TO authenticated;
CREATE POLICY recipient_read ON prescriptions FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON dose_times TO authenticated;
CREATE POLICY recipient_read ON dose_times FOR SELECT TO authenticated USING (prescription_id IN (SELECT id FROM prescriptions));
GRANT SELECT ON check_ins TO authenticated;
CREATE POLICY recipient_read ON check_ins FOR SELECT TO authenticated USING (mode='live' AND patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON attempts TO authenticated;
CREATE POLICY recipient_read ON attempts FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON dose_opportunities TO authenticated;
CREATE POLICY recipient_read ON dose_opportunities FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON events TO authenticated;
CREATE POLICY recipient_read ON events FOR SELECT TO authenticated USING (check_in_id IN (SELECT id FROM check_ins));
GRANT SELECT ON dose_responses TO authenticated;
CREATE POLICY recipient_read ON dose_responses FOR SELECT TO authenticated USING (check_in_id IN (SELECT id FROM check_ins));
GRANT SELECT ON readings TO authenticated;
CREATE POLICY recipient_read ON readings FOR SELECT TO authenticated USING (check_in_id IN (SELECT id FROM check_ins));
GRANT SELECT ON asha_tasks TO authenticated;
CREATE POLICY recipient_read ON asha_tasks FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON incidents TO authenticated;
CREATE POLICY recipient_read ON incidents FOR SELECT TO authenticated USING (check_in_id IN (SELECT id FROM check_ins));
GRANT SELECT ON incident_events TO authenticated;
CREATE POLICY recipient_read ON incident_events FOR SELECT TO authenticated USING (incident_id IN (SELECT id FROM incidents));
GRANT SELECT ON recipient_actions TO authenticated;
CREATE POLICY recipient_read ON recipient_actions FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON due_jobs TO authenticated;
CREATE POLICY recipient_read ON due_jobs FOR SELECT TO authenticated USING (check_in_id IN (SELECT id FROM check_ins));
GRANT SELECT ON incident_evidence TO authenticated;
CREATE POLICY recipient_read ON incident_evidence FOR SELECT TO authenticated USING (check_in_id IN (SELECT id FROM check_ins));
GRANT SELECT ON eigi_calls TO authenticated;
CREATE POLICY recipient_read ON eigi_calls FOR SELECT TO authenticated USING (patient_id IN (SELECT patient_id FROM recipient_access WHERE user_id=(select auth.uid())));
GRANT SELECT ON recipient_access TO authenticated;
CREATE POLICY recipient_read ON recipient_access FOR SELECT TO authenticated USING (user_id=(select auth.uid()));

RESET search_path;
