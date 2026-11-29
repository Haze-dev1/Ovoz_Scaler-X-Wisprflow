"use client";

import { useEffect, useState } from "react";
import { CheckInRecord, checkInId, historyLimit, read, useRecordRead, type Detail, type Summary } from "../check-in-record";
import { FollowUp } from "../follow-up";
import { ScenarioControls } from "../scenarios";

type Patient = { id: string; name: string; age: number; location: string; timezone: string };
type Capabilities = { mode: "demo"; live: { available: boolean; reason: string } };
type Status =
  | { kind: "checking" | "unavailable" }
  | { kind: "ready"; patient: Patient; capabilities: Capabilities };

function Workspace({ patient }: { patient: Patient }) {
  const [revision, setRevision] = useState(0);
  const [selection, setSelection] = useState<{ id: string; source?: string }>();
  const list = useRecordRead<Summary[]>(`check-ins?${new URLSearchParams({ patient_id: patient.id, mode: "demo", limit: String(historyLimit) })}`, revision);
  const id = selection?.id ?? (list.result.kind === "ready" ? list.result.data[0]?.id : undefined);
  const detail = useRecordRead<Detail>(id ? `check-ins/${id}` : null, revision, true);
  const saved = detail.result.kind === "ready" && detail.result.data.mode === "demo" && detail.result.data.patient_id === patient.id ? detail.result.data : undefined;

  useEffect(() => {
    const linked = new URLSearchParams(window.location.search).get("check-in");
    if (linked && checkInId.test(linked)) setSelection({ id: linked });
  }, []);

  function select(next: string, source?: string) {
    const url = new URL(window.location.href);
    url.searchParams.set("check-in", next);
    window.history.replaceState(window.history.state, "", url);
    setSelection({ id: next, source });
  }
  const refresh = () => setRevision((value) => value + 1);

  return <>
    <ScenarioControls patientId={patient.id} timezone={patient.timezone} refresh={refresh} onSaved={(next) => { select(next); refresh(); }} />
    <section className="surface" aria-labelledby="phone-checkin-title">
      <h2 id="phone-checkin-title">Phone check-in</h2>
      <p id="phone-checkin-note" className="muted">Live phone check-ins are not connected for this demo. Use the scenarios above to explore the full check-in and follow-up flow.</p>
      <button className="button secondary" type="button" disabled aria-describedby="phone-checkin-note">Start phone check-in · Not connected</button>
      <p className="meta">Regular calls and doctor transfers are off. <a href="/live">Review saved live tests</a> · Operator access required</p>
    </section>
    <div className="work-areas">
      <FollowUp patient={patient} detail={saved} {...{ revision, refresh, select }} />
      <CheckInRecord patientId={patient.id} timezone={patient.timezone} {...{ list, detail, id, select }} source={selection?.source} />
    </div>
  </>;
}

export default function CareTeam() {
  const [attempt, setAttempt] = useState(0);
  const [status, setStatus] = useState<Status>({ kind: "checking" });

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    Promise.all([
      read("health", signal),
      read<Capabilities>("capabilities", signal),
      read<Patient>("patients/kamla-devi", signal),
    ]).then(
      ([, capabilities, patient]) => {
        if (!signal.aborted) setStatus({ kind: "ready", patient, capabilities });
      },
      () => {
        if (!signal.aborted) setStatus({ kind: "unavailable" });
      },
    );
    return () => controller.abort();
  }, [attempt]);

  const readiness = {
    checking: "Checking connection…",
    ready: "Ready",
    unavailable: "Backend unavailable",
  }[status.kind];

  const patient = status.kind === "ready" ? status.patient : null;

  return (
    <>
      <header className="masthead">
        <div className="shell masthead-inner">
          <div className="identity"><a className="wordmark" href="/">Ovoz</a><span>Care team</span></div>
          <span className="mode">{status.kind === "ready" && status.capabilities.mode === "demo" ? "Demo mode" : "Demo workspace"}</span>
        </div>
      </header>
      <a className="skip-link" href="#main">Skip to main</a>
      <main id="main" className="shell workspace" tabIndex={-1}>
        <section className="surface patient-strip" aria-labelledby="patient-title">
          <div>
            <h1 id="patient-title">{patient ? patient.name : "Patient profile"}</h1>
            <p className="muted">{patient ? `${patient.age} years · ${patient.location}` : "Synthetic profile not loaded"}</p>
            <p className="meta">Hindi voice check-ins · Synthetic data only</p>
          </div>
          <div className="connection">
            <div role="status" aria-atomic="true">
              <div className="connection-state">
                <span className={`status ${status.kind}`}>{readiness}</span>
                <span className="meta">Live: {status.kind === "ready" ? status.capabilities.live.reason : "Not checked"}</span>
              </div>
              {status.kind === "unavailable" && <p className="recovery">Start the backend and try again.</p>}
            </div>
            <button
              type="button"
              className="button secondary"
              aria-disabled={status.kind === "checking"}
              onClick={() => {
                if (status.kind === "checking") return;
                setStatus({ kind: "checking" });
                setAttempt((value) => value + 1);
              }}
            >
              {status.kind === "unavailable" ? "Retry connection" : status.kind === "checking" ? "Checking…" : "Check again"}
            </button>
          </div>
        </section>

        {patient ? <Workspace key={patient.id} patient={patient} /> : (
          <section id="record" tabIndex={-1} className="surface" aria-labelledby="record-title">
            <h2 id="record-title">Check-in record</h2>
            <p className="meta record-status">{status.kind === "checking" ? "Waiting for the patient profile…" : "Reconnect to load saved check-ins."}</p>
          </section>
        )}
      </main>
    </>
  );
}
