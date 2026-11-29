import { ChevronDown } from "lucide-react";
import { useEffect, useState } from "react";

export type Summary = {
  id: string;
  origin: "manual" | "scheduled" | "scenario";
  created_at: string;
  lifecycle: "pending" | "in_progress" | "partial" | "completed";
  outcome: "completed" | "busy" | "no_answer" | "wrong_person" | "refused" | "disconnected" | "failed" | null;
  severity: "normal" | "warning" | "red" | null;
};

type Event = {
  id: string;
  sequence: number;
  occurred_at: string;
  speaker: "assistant" | "patient" | "operator" | "system";
  payload:
    | { type: "utterance"; text: string }
    | { type: "symptom"; symptom: string; reported: boolean | null }
    | { type: "mood"; report: string | null }
    | { type: "dose" | "reading" | "reading_confirmation" | "consent" | "attempt_started" | "call_outcome" | "follow_up" | "dialogue_checkpoint" };
};

type Reading = {
  kind: "glucose" | "bp";
  state: "confirmed" | "candidate" | "unmeasured" | "unclear";
  candidate: { value: number | null; systolic: number | null; diastolic: number | null; unit: "mg/dL" | "mmHg" };
};

export type Action = {
  action_key: string; incident_id: string | null; recipient_role: "family" | "asha" | "doctor";
  purpose: string; mode: "demo" | "live"; status: "created" | "simulated" | "attempted" | "delivered" | "failed" | "cancelled";
  failure_reason: string | null;
  provider_id: string | null;
  payload: {
    outcome?: string; due?: number;
    doses?: { taken: number; missed: number; unclear: number; unanswered: number };
    missed?: { medicine: string; reason: string }[];
    readings?: Record<string, { state: string; value?: number; systolic?: number; diastolic?: number; unit?: string }>;
    symptoms?: Record<string, string>; reasons?: string[];
  };
};

export type Detail = Summary & {
  ended_at: string | null;
  patient_id: string;
  mode: "demo" | "live";
  events: Event[];
  doses: { id: string; medicine: string; response: { status: "taken" | "missed" | "unclear"; reason: string | null } | null }[];
  readings: Reading[];
  actions: Action[];
};

type Load<T> = { kind: "loading" | "error" } | { kind: "ready"; data: T };
export const historyLimit = 25;
export const checkInId = /^[a-f0-9]{32}$/;
export const label = (value: string) => value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
const language = (text: string) => /\p{Script=Devanagari}/u.test(text) ? "hi" : undefined;

export async function read<T>(route: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${route}`, { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Demo service unavailable");
  return response.json();
}

export function useRecordRead<T>(route: string | null, revision = 0, poll = false) {
  const [attempt, setAttempt] = useState(0);
  const [saved, setSaved] = useState<{ route: string | null; result: Load<T> }>({ route, result: { kind: "loading" } });
  useEffect(() => {
    if (route === null) return;
    const path = route;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const data = await read<T>(path, controller.signal);
        if (!controller.signal.aborted) setSaved({ route: path, result: { kind: "ready", data } });
      } catch {
        if (!controller.signal.aborted) setSaved({ route: path, result: { kind: "error" } });
      }
      if (poll && !controller.signal.aborted) timer = setTimeout(refresh, 1500);
    }
    void refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [route, attempt, revision, poll]);
  const result: Load<T> = saved.route === route ? saved.result : { kind: "loading" };
  return { result, retry: () => { setSaved({ route, result: { kind: "loading" } }); setAttempt((value) => value + 1); } };
}

function readingText(reading: Reading | undefined) {
  if (!reading) return "Not collected";
  if (reading.state === "unmeasured") return "Not measured";
  if (reading.state === "unclear") return "Unclear";
  if (reading.state === "candidate") return "Awaiting confirmation";
  const { value, systolic, diastolic, unit } = reading.candidate;
  return `${reading.kind === "glucose" ? value : `${systolic}/${diastolic}`} ${unit} — Confirmed`;
}

function SavedRecord({ result, retry, patientId, source, clock }: {
  result: Load<Detail>; retry: () => void; patientId: string; source?: string; clock: Intl.DateTimeFormat;
}) {
  if (result.kind !== "ready") return <ReadStatus kind={result.kind} noun="check-in" retry={retry} />;

  const detail = result.data;
  if (detail.mode !== "demo" || detail.patient_id !== patientId) {
    return <p className="record-status muted" role="status">This check-in is not available for this synthetic patient.</p>;
  }
  const symptoms = new Map<string, boolean | null>();
  let mood: string | null | undefined;
  for (const { payload } of detail.events) {
    if (payload.type === "symptom") symptoms.set(payload.symptom, payload.reported);
    if (payload.type === "mood") mood = payload.report;
  }
  // The detail API returns acceptance order; only utterance events are transcript turns.
  const transcript = detail.events.filter(({ payload }) => payload.type === "utterance");
  const taken = detail.doses.filter(({ response }) => response?.status === "taken").length;
  const evidence = source ? detail.events.find(({ id }) => id === source) : undefined;
  return (
    <>
      {evidence && <p className="evidence-note"><strong>Saved evidence · {label(evidence.speaker)} · Event {evidence.sequence}</strong><br />
        {evidence.payload.type === "symptom" ? label(evidence.payload.symptom) : label(evidence.payload.type)} · <time dateTime={evidence.occurred_at}>{clock.format(new Date(evidence.occurred_at))}</time>
      </p>}
      <div className="record-status meta" aria-label="Saved call status">
        <span>Lifecycle: {label(detail.lifecycle)}</span>
        <span>Outcome: {detail.outcome ? label(detail.outcome) : "Not recorded"}</span>
        <span className={`status ${detail.severity ?? ""}`}>Urgency: {detail.severity ? label(detail.severity) : "Not assessed"}</span>
      </div>
      <ul className="rows">
        <li>
          <h3>Due doses</h3>
          {detail.doses.length ? <>
            <p>{taken} of {detail.doses.length} due doses reported taken</p>
            <ul className="record-values">
              {detail.doses.map(({ id, medicine, response }) => <li key={id}>
                <span>{medicine}</span><span>{response ? label(response.status) : "Not recorded"}{response?.reason && ` · ${label(response.reason)}`}</span>
              </li>)}
            </ul>
          </> : <p>No due doses for this check-in.</p>}
        </li>
        <li>
          <h3>Readings and symptoms</h3>
          <ul className="record-values">
            <li><span>Glucose</span><span>{readingText(detail.readings.find(({ kind }) => kind === "glucose"))}</span></li>
            <li><span>Blood pressure</span><span>{readingText(detail.readings.find(({ kind }) => kind === "bp"))}</span></li>
            {Array.from(symptoms, ([symptom, reported]) => <li key={symptom}><span lang={language(symptom)}>{label(symptom)}</span><span>{reported === null ? "Unclear" : reported ? "Reported" : "Denied"}</span></li>)}
            {!symptoms.size && <li><span>Symptoms</span><span>Not collected</span></li>}
            <li><span>Mood</span><span lang={mood ? language(mood) : undefined}>{mood ?? (mood === null ? "Unclear" : "Not collected")}</span></li>
          </ul>
        </li>
        <li>
          <details className="transcript-details"><summary>Hindi transcript <span className="meta">{transcript.length} saved turns</span></summary>
          {transcript.length ? <ol className="transcript">
            {transcript.map(({ id, speaker, payload }) => payload.type === "utterance" && <li id={`event-${id}`} key={id}>
              <strong className="meta">{label(speaker)}</strong>
              <p lang={language(payload.text)}>{payload.text}</p>
            </li>)}
          </ol> : <p>No saved call turns for this check-in.</p>}</details>
        </li>
      </ul>
    </>
  );
}

export function ReadStatus({ kind, noun, retry }: { kind: "loading" | "error"; noun: string; retry: () => void }) {
  return <div className="record-status">
    <p role="status" className={kind === "error" ? "recovery" : "meta"}>
      {kind === "loading" ? `Loading saved ${noun}…` : `Couldn’t load saved ${noun}.`}
    </p>
    {kind === "error" && <button type="button" className="button secondary" onClick={retry}>Retry {noun}</button>}
  </div>;
}

export function CheckInRecord({ patientId, timezone, list, detail, id, source, select }: {
  patientId: string; timezone: string; list: { result: Load<Summary[]>; retry: () => void }; detail: { result: Load<Detail>; retry: () => void };
  id?: string; source?: string; select: (id: string) => void;
}) {
  const { result, retry } = list;
  const history = result.kind === "ready" ? result.data : [];
  const date = new Intl.DateTimeFormat("en-IN", { timeZone: timezone, dateStyle: "medium", timeStyle: "short" });
  return <section id="record" tabIndex={-1} className="surface" aria-labelledby="record-title">
    <div className="section-heading">
      <h2 id="record-title">Check-in record</h2>
      <label className="history">
        <span className="sr-only">Check-in history</span>
        <select value={id ?? ""} disabled={!history.length} onChange={(event) => select(event.target.value)}>
          {!id && <option value="">{result.kind === "ready" ? "No check-ins" : "History unavailable"}</option>}
          {id && !history.some((item) => item.id === id) && <option value={id}>Linked check-in</option>}
          {history.map((item) => <option key={item.id} value={item.id}>#{item.id.slice(0, 6)} · {label(item.origin)} · {date.format(new Date(item.created_at))}</option>)}
        </select>
        <ChevronDown aria-hidden="true" />
      </label>
    </div>
    {result.kind !== "ready" ? <ReadStatus kind={result.kind} noun="history" retry={retry} /> : <>
      {history.length > 0 && <p className="meta">Latest {history.length} in {timezone}</p>}
      {id ? <SavedRecord {...detail} patientId={patientId} source={source} clock={date} /> : <p className="record-status muted">No saved check-ins yet. Choose a scenario to start.</p>}
    </>}
  </section>;
}
