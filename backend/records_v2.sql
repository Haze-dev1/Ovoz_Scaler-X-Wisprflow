ALTER TABLE recipient_actions ADD COLUMN payload TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(payload));
CREATE UNIQUE INDEX asha_task_check_in ON asha_tasks(check_in_id);
CREATE INDEX check_in_patient_date ON check_ins(patient_id, local_date);
CREATE TABLE incident_evidence (
    check_in_id TEXT NOT NULL, incident_id TEXT NOT NULL, event_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (incident_id, event_id, reason),
    FOREIGN KEY (check_in_id, incident_id) REFERENCES incidents(check_in_id, id),
    FOREIGN KEY (check_in_id, event_id) REFERENCES events(check_in_id, id)
);
