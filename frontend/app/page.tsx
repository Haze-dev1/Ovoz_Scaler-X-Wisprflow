"use client";

import { useEffect, useState } from "react";

type Patient = { name: string; age: number; location: string };
type Capabilities = { live: { available: boolean; reason: string } };
type Status =
  | { kind: "checking" | "unavailable" }
  | { kind: "ready"; patient: Patient; capabilities: Capabilities };

async function read<T>(route: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${route}`, { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Demo service unavailable");
  return response.json();
}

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

  return (
    <div className="shell">
      <header className="masthead">
        <span className="wordmark">Ovoz</span>
        <span className="mode">Demo mode</span>
      </header>
      <main>
        <section className="intro" aria-labelledby="intro-title">
          <h1 id="intro-title">Hindi voice check-ins</h1>
          <p>Ovoz records what older adults share by phone and helps family, ASHA workers, and doctors know when to follow up. It does not diagnose or change prescriptions.</p>
          <p className="demo-note">This demo uses fictional data. It does not place calls or send messages.</p>
        </section>
        <section className="readout" aria-labelledby="status-title">
          <h2 id="status-title">Demo status</h2>
          <div role="status" aria-atomic="true">
            <dl>
              <div>
                <dt>Local service</dt>
                <dd className={status.kind}>{readiness}</dd>
              </div>
              <div>
                <dt>Live integrations</dt>
                <dd>{status.kind === "ready" ? status.capabilities.live.reason : "Not checked"}</dd>
              </div>
              <div>
                <dt>Synthetic patient</dt>
                <dd>{status.kind === "ready" ? <>{status.patient.name}, {status.patient.age}<small>{status.patient.location}</small></> : "Not loaded"}</dd>
              </div>
            </dl>
            {status.kind === "unavailable" && <p className="recovery">Start the backend and try again.</p>}
          </div>
          <button
            type="button"
            aria-disabled={status.kind === "checking"}
            onClick={() => {
              if (status.kind === "checking") return;
              setStatus({ kind: "checking" });
              setAttempt(attempt + 1);
            }}
          >
            {status.kind === "unavailable" ? "Retry connection" : "Check again"}
          </button>
        </section>
      </main>
    </div>
  );
}
