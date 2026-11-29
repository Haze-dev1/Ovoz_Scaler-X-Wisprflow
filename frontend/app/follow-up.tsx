import { TriangleAlert } from "lucide-react";
import { useRef, useState } from "react";
import { label, ReadStatus, useRecordRead, type Action, type Detail } from "./check-in-record";
import { write } from "./scenarios";

type Receipt = { id: string; actor: string; method: string; occurred_at: string };
type Incident = {
  id: string; check_in_id: string; source_event_id: string; rule_reasons: string[]; created_at: string;
  handoff_state: string; acknowledgement_due_at: string; accelerated_demo: boolean;
  acknowledgement: Receipt | null; resolution: Receipt | null;
  evidence: { event_id: string; reason: string }[];
};
type Task = {
  id: string; check_in_id: string; patient_id: string; reason: string; priority: string; state: "open" | "completed";
  created_at: string; completed_at: string | null; completed_by: string | null; completion_note: string | null;
};
type Select = (id: string, source?: string) => void;
const reasons = (text: string) => text.split(", ").map(label).join(" · ");
const short = (id: string) => id.slice(0, 8);
const incidentRank = (incident: Incident) => incident.resolution ? 2 : incident.acknowledgement ? 1 : 0;

function useAction(refresh: () => void) {
  const lock = useRef(false);
  const feedback = useRef<HTMLParagraphElement>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function act(route: string, body: object) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setMessage("Saving…");
    try {
      await write(route, body);
      setMessage("Action saved.");
    } catch {
      setMessage("Couldn’t confirm the save. Check the current status or retry.");
    } finally {
      refresh();
      lock.current = false;
      setBusy(false);
      feedback.current?.focus();
    }
  }
  return { act, busy, feedback, message };
}

function IncidentRow({ incident, select, patient, clock, refresh }: {
  incident: Incident; select: Select; patient: string; clock: Intl.DateTimeFormat; refresh: () => void;
}) {
  const { act, busy, feedback, message } = useAction(refresh);
  const { acknowledgement, resolution } = incident;
  return <li className="follow-up-item" aria-label={`Incident ${short(incident.id)}`}>
    <strong>{patient} · Incident {short(incident.id)}</strong>
    <p className="meta">Demo · <Age at={incident.created_at} clock={clock} /></p>
    <p><span className={`status ${resolution ? "" : "red"}`}>{resolution ? "Resolved" : "Urgent · Unresolved"}</span></p>
    <p>Reason: {incident.rule_reasons.map(label).join(" · ") || "Not recorded"}</p>
    <p>Transfer: {label(incident.handoff_state)}</p>
    <p>Acknowledgement: {acknowledgement ? `Acknowledged by ${acknowledgement.actor} (${acknowledgement.method}), ${clock.format(new Date(acknowledgement.occurred_at))}` : "Not acknowledged"}</p>
    {!acknowledgement && <p>Deadline: {clock.format(new Date(incident.acknowledgement_due_at))}{incident.accelerated_demo && " · Accelerated demo: 60 seconds"}</p>}
    <p>Resolution: {resolution ? `Resolved by ${resolution.actor}, ${clock.format(new Date(resolution.occurred_at))}` : "Not resolved"}</p>
    <div className="follow-up-links">
      {incident.evidence.map(({ event_id, reason }) => <a key={event_id + reason} href="#record" onClick={() => select(incident.check_in_id, event_id)}>Evidence: {label(reason)}</a>)}
      {!incident.evidence.length && <a href="#record" onClick={() => select(incident.check_in_id, incident.source_event_id)}>Open source check-in</a>}
    </div>
    {!resolution && <button type="button" className="button secondary" aria-disabled={busy}
      onClick={() => void act(`incidents/${incident.id}/${acknowledgement ? "resolve" : "acknowledge"}`, {})}>
      {busy ? "Saving…" : acknowledgement ? "Resolve incident" : "Acknowledge incident"}</button>}
    <p ref={feedback} tabIndex={-1} role="status" className="meta action-feedback">{message}</p>
  </li>;
}

function TaskRow({ task, select, patient, clock, refresh }: {
  task: Task; select: Select; patient: string; clock: Intl.DateTimeFormat; refresh: () => void;
}) {
  const [note, setNote] = useState("");
  const { act, busy, feedback, message } = useAction(refresh);
  return <li className="follow-up-item" aria-label={`Visit task ${short(task.id)}`}>
    <strong>{patient} · {reasons(task.reason)}</strong>
    <p className="meta">Demo · <Age at={task.created_at} clock={clock} /></p>
    <p><span className={`status ${task.state === "open" ? "warning" : ""}`}>{label(task.priority)} · {label(task.state)}</span></p>
    <p><a href="#record" onClick={() => select(task.check_in_id)}>Open source check-in</a></p>
    {task.state === "open" ? <form className="completion" onSubmit={(event) => {
      event.preventDefault();
      if (note.trim()) void act(`tasks/${task.id}/complete`, { note: note.trim() });
    }}>
      <label>Visit note<textarea rows={2} maxLength={500} required value={note} readOnly={busy} onChange={(event) => setNote(event.target.value)} /></label>
      <button type="submit" className="button secondary" aria-disabled={busy || !note.trim()}>{busy ? "Saving…" : "Complete visit task"}</button>
    </form> : <>
      <p>Completed by {task.completed_by}{task.completed_at && ` · ${clock.format(new Date(task.completed_at))}`}</p>
      <p className="saved-note">{task.completion_note}</p>
    </>}
    <p ref={feedback} tabIndex={-1} role="status" className="meta action-feedback">{message}</p>
  </li>;
}

function Age({ at, clock }: { at: string; clock: Intl.DateTimeFormat }) {
  const minutes = Math.max(0, Math.floor((Date.now() - Date.parse(at)) / 60000));
  return <time dateTime={at}>{clock.format(new Date(at))} · {minutes < 1 ? "Just now" : minutes < 60 ? `${minutes} min ago` : `${Math.floor(minutes / 60)} h ago`}</time>;
}

function ActionRows({ actions }: { actions: Action[] }) {
  return <ul className="recipient-actions">
    {actions.map(({ action_key, purpose, status, mode, failure_reason }) => <li key={action_key}>{label(purpose)}: {label(status)} · {label(mode)}{failure_reason && ` · ${failure_reason}`}</li>)}
  </ul>;
}

function FamilyPreview({ actions }: { actions: Action[] }) {
  const preview = actions.find(({ payload }) => payload.doses && payload.due !== undefined)?.payload;
  return <>
    {preview?.doses && <div className="family-preview">
      <p><strong>Saved family preview</strong> · Outcome: {preview.outcome ? label(preview.outcome) : "Not recorded"}</p>
      <p>{preview.doses.taken} of {preview.due} due doses reported taken · {preview.doses.missed} missed · {preview.doses.unclear} unclear · {preview.doses.unanswered} unanswered</p>
      {preview.missed?.map(({ medicine, reason }, index) => <p key={index}>{medicine}: {label(reason)}</p>)}
      {preview.reasons && preview.reasons.length > 0 && <p>Follow-up reasons: {preview.reasons.map(label).join(" · ")}</p>}
      {Object.entries(preview.readings ?? {}).map(([kind, reading]) => <p key={kind}>{kind === "bp" ? "Blood pressure" : "Glucose"}: {reading.state === "confirmed" ? `${kind === "bp" ? `${reading.systolic}/${reading.diastolic}` : reading.value} ${reading.unit} — Confirmed` : label(reading.state)}</p>)}
      {preview.symptoms && <p>Symptoms: {Object.entries(preview.symptoms).filter(([, state]) => state === "reported" || state === "unclear").map(([name, state]) => `${label(name)} (${state})`).join(", ") || "No positive or unclear reports"}{Object.values(preview.symptoms).includes("not_asked") && " · Some symptoms were not asked"}</p>}
    </div>}
    <ActionRows actions={actions} />
  </>;
}

export function FollowUp({ patient, detail, revision, refresh, select }: {
  patient: { id: string; name: string; timezone: string }; detail: Detail | undefined;
  revision: number; refresh: () => void; select: Select;
}) {
  const [includeEarlier, setIncludeEarlier] = useState(false);
  const incidents = useRecordRead<Incident[]>("incidents", revision, true);
  const tasks = useRecordRead<Task[]>("tasks", revision, true);
  const clock = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: patient.timezone });
  const doctorRows = incidents.result.kind === "ready" ? incidents.result.data.filter((incident) => includeEarlier || incident.check_in_id === detail?.id).toSorted((a, b) => incidentRank(a) - incidentRank(b)) : [];
  const visits = tasks.result.kind === "ready" ? tasks.result.data.filter(({ patient_id, check_in_id }) => patient_id === patient.id && (includeEarlier || check_in_id === detail?.id)).toSorted((a, b) =>
    Number(a.state === "completed") - Number(b.state === "completed") || a.created_at.localeCompare(b.created_at)) : [];
  const doctorActions = detail?.actions.filter(({ recipient_role }) => recipient_role === "doctor") ?? [];
  const ashaActions = detail?.actions.filter(({ recipient_role }) => recipient_role === "asha") ?? [];
  const familyActions = detail?.actions.filter(({ recipient_role }) => recipient_role === "family") ?? [];
  return <section className="surface" aria-labelledby="follow-up-title">
    <div className="section-heading"><h2 id="follow-up-title">Follow-up</h2><a className="jump-link" href="#record">Jump to record</a></div>
    <p className="meta">Synthetic care team · Times in {patient.timezone}</p>
    <label className="queue-scope"><input type="checkbox" checked={includeEarlier} onChange={(event) => setIncludeEarlier(event.target.checked)} /> Include earlier check-ins</label>
    <p className="meta">{includeEarlier ? "Showing all saved follow-up tasks and incidents." : "Showing follow-up for the selected check-in."}</p>
    <ul className="rows">
      <li>
        <h3><TriangleAlert aria-hidden="true" /> Doctor <span>· Dr. Sharma</span></h3>
        {incidents.result.kind === "ready" ? <>
          {!doctorRows.some((incident) => !incident.resolution) && <p>No open incidents.</p>}
          <ul className="follow-up-list">{doctorRows.map((incident) => <IncidentRow key={incident.id} {...{ incident, select, clock, refresh }} patient={patient.name} />)}</ul>
        </> : <ReadStatus kind={incidents.result.kind} noun="incidents" retry={incidents.retry} />}
        {doctorActions.length > 0 && <><p className="meta">Selected check-in · doctor actions</p><ActionRows actions={doctorActions} /></>}
      </li>
      <li>
        <h3>ASHA <span>· Sunita</span></h3>
        {tasks.result.kind === "ready" ? <>
          {!visits.some(({ state }) => state === "open") && <p>No open visit tasks.</p>}
          <ul className="follow-up-list">{visits.map((task) => <TaskRow key={task.id} {...{ task, select, clock, refresh }} patient={patient.name} />)}</ul>
        </> : <ReadStatus kind={tasks.result.kind} noun="visit tasks" retry={tasks.retry} />}
        {ashaActions.length > 0 && <><p className="meta">Selected check-in · ASHA actions</p><ActionRows actions={ashaActions} /></>}
      </li>
      <li>
        <h3>Family <span>· Rakesh</span></h3>
        {!detail ? <p>Select a saved check-in to see its family update.</p> : familyActions.length ? <FamilyPreview actions={familyActions} /> : <p>No family update for this check-in.</p>}
      </li>
    </ul>
  </section>;
}
