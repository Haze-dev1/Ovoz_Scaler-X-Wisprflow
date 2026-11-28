import { ChevronDown } from "lucide-react";
import { useEffect, useState } from "react";

type Summary = {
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

type Detail = Summary & {
  patient_id: string;
  mode: "demo" | "live";
  events: Event[];
  doses: { id: string; medicine: string; response: { status: "taken" | "missed" | "unclear"; reason: string | null } | null }[];
  readings: Reading[];
};

type Load<T> = { kind: "loading" | "error" } | { kind: "ready"; data: T };
const historyLimit = 25;
const checkInId = /^[a-f0-9]{32}$/;
const label = (value: string) => value.charAt(0).toUpperCase() + value.slice(1).replaceAll("_", " ");
const language = (text: string) => /\p{Script=Devanagari}/u.test(text) ? "hi" : undefined;

export async function read<T>(route: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${route}`, { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Demo service unavailable");
  return response.json();
}

function useRecordRead<T>(route: string) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Load<T>>({ kind: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    read<T>(route, controller.signal).then(
      (data) => { if (!controller.signal.aborted) setResult({ kind: "ready", data }); },
      () => { if (!controller.signal.aborted) setResult({ kind: "error" }); },
    );
    return () => controller.abort();
  }, [route, attempt]);
  return { result, retry: () => { setResult({ kind: "loading" }); setAttempt((value) => value + 1); } };
}

function readingText(reading: Reading | undefined) {
  if (!reading) return "Not collected";
  if (reading.state === "unmeasured") return "Not measured";
  if (reading.state === "unclear") return "Unclear";
  if (reading.state === "candidate") return "Awaiting confirmation";
  const { value, systolic, diastolic, unit } = reading.candidate;
  return `${reading.kind === "glucose" ? value : `${systolic}/${diastolic}`} ${unit} — Confirmed`;
}

function SavedRecord({ id, patientId }: { id: string; patientId: string }) {
  const { result, retry } = useRecordRead<Detail>(`check-ins/${id}`);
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
  return (
    <>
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
          <h3>Hindi transcript</h3>
          {transcript.length ? <ol className="transcript">
            {transcript.map(({ id, speaker, payload }) => payload.type === "utterance" && <li id={`event-${id}`} key={id}>
              <strong className="meta">{label(speaker)}</strong>
              <p lang={language(payload.text)}>{payload.text}</p>
            </li>)}
          </ol> : <p>No saved call turns for this check-in.</p>}
        </li>
      </ul>
    </>
  );
}

function ReadStatus({ kind, noun, retry }: { kind: "loading" | "error"; noun: string; retry: () => void }) {
  return <div className="record-status">
    <p role="status" className={kind === "error" ? "recovery" : "meta"}>
      {kind === "loading" ? `Loading saved ${noun}…` : `Couldn’t load saved ${noun}.`}
    </p>
    {kind === "error" && <button type="button" className="button secondary" onClick={retry}>Retry {noun}</button>}
  </div>;
}

export function CheckInRecord({ patientId, timezone }: { patientId: string; timezone: string }) {
  const { result, retry } = useRecordRead<Summary[]>(`check-ins?${new URLSearchParams({ patient_id: patientId, mode: "demo", limit: String(historyLimit) })}`);
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("check-in");
    if (id && checkInId.test(id)) setSelected(id);
  }, []);
  const history = result.kind === "ready" ? result.data : [];
  const id = selected ?? history[0]?.id;
  const date = new Intl.DateTimeFormat("en-IN", { timeZone: timezone, dateStyle: "medium", timeStyle: "short" });
  return <section id="record" tabIndex={-1} className="surface" aria-labelledby="record-title">
    <div className="section-heading">
      <h2 id="record-title">Check-in record</h2>
      <label className="history">
        <span className="sr-only">Check-in history</span>
        <select value={id ?? ""} disabled={!history.length} onChange={(event) => {
          const next = event.target.value;
          const url = new URL(window.location.href);
          url.searchParams.set("check-in", next);
          window.history.replaceState(window.history.state, "", url);
          setSelected(next);
        }}>
          {!id && <option value="">{result.kind === "ready" ? "No check-ins" : "History unavailable"}</option>}
          {id && !history.some((item) => item.id === id) && <option value={id}>Linked check-in</option>}
          {history.map((item) => <option key={item.id} value={item.id}>{date.format(new Date(item.created_at))} · {label(item.origin)}</option>)}
        </select>
        <ChevronDown aria-hidden="true" />
      </label>
    </div>
    {result.kind !== "ready" ? <ReadStatus kind={result.kind} noun="history" retry={retry} /> : <>
      {history.length > 0 && <p className="meta">Latest {history.length} in {timezone}</p>}
      {id ? <SavedRecord key={id} id={id} patientId={patientId} /> : <p className="record-status muted">No saved check-ins yet. Replay is not connected.</p>}
    </>}
  </section>;
}
