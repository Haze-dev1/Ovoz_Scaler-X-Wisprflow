"use client";

import { Phone, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { CheckInRecord, read } from "./check-in-record";

type Patient = { id: string; name: string; age: number; location: string; timezone: string };
type Capabilities = { mode: "demo"; live: { available: boolean; reason: string } };
type Status =
  | { kind: "checking" | "unavailable" }
  | { kind: "ready"; patient: Patient; capabilities: Capabilities };

export default function Home() {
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
          <div className="identity"><strong className="wordmark">Ovoz</strong><span>Care team</span></div>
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

        <section className="surface scenarios" aria-labelledby="scenario-title">
          <div className="section-heading">
            <h2 id="scenario-title">Scenario replay</h2>
            <button type="button" className="button secondary" disabled aria-describedby="scenario-note">
              <Phone aria-hidden="true" /> Call now
            </button>
          </div>
          <div className="scenario-buttons" aria-describedby="scenario-note" role="group" aria-label="Synthetic scenarios">
            <button className="button" type="button" disabled>Normal</button>
            <button className="button" type="button" disabled>Ran out</button>
            <button className="button" type="button" disabled>Chest pain + BP 190/110</button>
          </div>
          <p id="scenario-note" className="meta">Replay is not connected yet. This demo does not place calls or send messages.</p>
        </section>

        <div className="work-areas">
          <section className="surface" aria-labelledby="follow-up-title">
            <div className="section-heading">
              <h2 id="follow-up-title">Follow-up</h2>
              <a className="jump-link" href="#record">Jump to record</a>
            </div>
            <ul className="rows">
              <li>
                <h3><TriangleAlert aria-hidden="true" /> Doctor <span>· Dr. Sharma</span></h3>
                <p>Incidents, acknowledgement and resolution are not connected yet.</p>
              </li>
              <li>
                <h3>ASHA <span>· Sunita</span></h3>
                <p>Visit tasks and completion are not connected yet.</p>
              </li>
              <li>
                <h3>Family <span>· Rakesh</span></h3>
                <p>Check-in previews and delivery status are not connected yet.</p>
              </li>
            </ul>
          </section>

          {patient ? <CheckInRecord patientId={patient.id} timezone={patient.timezone} /> : (
            <section id="record" tabIndex={-1} className="surface" aria-labelledby="record-title">
              <h2 id="record-title">Check-in record</h2>
              <p className="meta record-status">{status.kind === "checking" ? "Waiting for the patient profile…" : "Reconnect to load saved check-ins."}</p>
            </section>
          )}
        </div>
      </main>
    </>
  );
}
