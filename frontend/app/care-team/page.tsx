"use client";

import { useEffect, useState } from "react";
import { ArrowRight, ClipboardCheck, Phone } from "lucide-react";
import { SiteHeader, SiteFooter } from "../site-header";
import { CheckInRecord, checkInId, historyLimit, read, useRecordRead, type Detail, type Summary } from "../check-in-record";
import { FollowUp } from "../follow-up";
import { ScenarioControls } from "../scenarios";
import { TelegramDemo, type TelegramCapability } from "../telegram-demo";

type Patient = { id: string; name: string; age: number; location: string; timezone: string };
type Capabilities = { mode: "demo"; live: { available: boolean; reason: string }; telegram_demo: TelegramCapability };
type Status =
  | { kind: "checking" | "unavailable" }
  | { kind: "ready"; patient: Patient; capabilities: Capabilities };

function Workspace({ patient, telegram }: { patient: Patient; telegram: TelegramCapability }) {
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
    {saved && <section className={`outcome-strip ${saved.severity ?? ""}`} aria-labelledby="saved-outcome-title">
      <ClipboardCheck aria-hidden="true" /><div><h2 id="saved-outcome-title">{saved.severity === "red" ? "Urgent incident recorded" : saved.severity === "warning" ? "A follow-up is needed" : saved.severity === "normal" ? "Check-in complete" : "Check-in in progress"}</h2><p>{saved.severity === "red" ? "Review the doctor incident below. Acknowledgement and resolution are separate actions." : saved.severity === "warning" ? "Review the ASHA visit task and the family summary below." : saved.severity === "normal" ? "Review the confirmed answers and saved family summary below." : "Answers appear as the scenario is saved."}</p></div><a href="#record">View record <ArrowRight aria-hidden="true" /></a>
    </section>}
    <div className="workspace-heading"><h2>Saved result and follow-up</h2><p className="meta">Saved records and simulated care-team actions</p></div>
    <div className="work-areas" id="follow-up">
      <FollowUp patient={patient} detail={saved} {...{ revision, refresh, select }} />
      <div className="record-column"><CheckInRecord patientId={patient.id} timezone={patient.timezone} {...{ list, detail, id, select }} source={selection?.source} /><TelegramDemo detail={saved} capability={telegram} refresh={refresh} /></div>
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
      <SiteHeader active="demo" />
      <main id="main" className="shell workspace" tabIndex={-1}>
        <div className="page-intro"><div><h1>Demo workspace</h1><p>Choose a scenario. Inspect the saved answers and next step.</p></div><div className="workspace-utilities"><a href="#sample-telegram">Telegram summary</a><a className="button accent" href="/instructions#live-roleplay"><Phone aria-hidden="true" /> Role-play a real call <ArrowRight aria-hidden="true" /></a></div></div>
        <section className="surface patient-strip" aria-labelledby="patient-title">
          <div>
            <h2 id="patient-title">{patient ? patient.name : "Patient profile"}</h2>
            <p className="muted">{patient ? `${patient.age} years · ${patient.location}` : "Synthetic profile not loaded"}</p>
            <p className="meta">Fictional patient · Hindi</p>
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

        {patient ? <Workspace key={patient.id} patient={patient} telegram={status.kind === "ready" ? status.capabilities.telegram_demo : { available: false, reason: "Check the connection." }} /> : (
          <section id="record" tabIndex={-1} className="surface" aria-labelledby="record-title">
            <h2 id="record-title">Check-in record</h2>
            <p className="meta record-status">{status.kind === "checking" ? "Waiting for the patient profile…" : "Reconnect to load saved check-ins."}</p>
          </section>
        )}
      </main>
      <SiteFooter />
    </>
  );
}
