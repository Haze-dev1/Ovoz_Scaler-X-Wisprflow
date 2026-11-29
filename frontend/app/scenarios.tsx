import { Phone } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export const scenarioLabels = { normal: "Normal", ran_out: "Ran out", red: "Chest pain + BP 190/110" } as const;
type Scenario = keyof typeof scenarioLabels;
type Run = { id: string; scenario: Scenario; date: string };
type Observation =
  | { kind: "start" | "yes" | "no" | "disconnect" }
  | { kind: "missed_reason"; reason: "ran_out" }
  | { kind: "red_symptom"; symptom: "chest_pain" }
  | { kind: "glucose"; value: number }
  | { kind: "bp"; systolic: number; diastolic: number }
  | { kind: "mood"; report: string };
type Turn = { turn_id: string; step: string };
const yes = { kind: "yes" } as const;
const no = { kind: "no" } as const;
const bp = (systolic: number, diastolic: number): Observation => ({ kind: "bp", systolic, diastolic });
const glucose = (value: number): Observation => ({ kind: "glucose", value });
const replies: Record<Scenario, [string, Observation][]> = {
  normal: [
    ["dose", yes], ["dose", yes], ["dose", yes],
    ["glucose_measured", yes], ["glucose_value", glucose(120)], ["glucose_confirm", yes],
    ["bp_measured", yes], ["bp_value", bp(130, 80)], ["bp_confirm", yes],
    ["dizziness", no], ["chest_pain", no], ["breathlessness", no], ["swelling", no],
    ["mood", { kind: "mood", report: "आज मेरा मन ठीक है।" }],
  ],
  ran_out: [
    ["dose", no], ["missed_reason", { kind: "missed_reason", reason: "ran_out" }], ["dose", yes], ["dose", yes],
    ["glucose_measured", yes], ["glucose_value", glucose(210)], ["glucose_confirm", yes], ["bp_measured", no],
    ["dizziness", yes], ["chest_pain", no], ["breathlessness", no], ["swelling", no],
    ["mood", { kind: "mood", report: "आज मेरा मन ठीक है।" }],
  ],
  red: [
    ["dose", { kind: "red_symptom", symptom: "chest_pain" }],
    ["red", bp(190, 110)], ["red_bp_confirm", yes], ["red", { kind: "disconnect" }],
  ],
};

export async function write<T>(route: string, body: object, idempotencyKey?: string): Promise<T> {
  const response = await fetch(`/api/${route}`, {
    method: "POST", headers: { "Content-Type": "application/json", ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}) },
    body: JSON.stringify(body), signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error(`Request returned ${response.status}`);
  return response.json();
}

async function replay(run: Run, patientId: string, onSaved: (id: string) => void) {
  const created = await write<{ id: string; initial_attempt_id: string }>("check-ins", {
    patient_id: patientId, local_date: run.date, origin: "scenario", mode: "demo", scenario_run_id: run.id,
  }, run.id);
  onSaved(created.id);
  let turn: Turn | undefined;
  let sequence = 0;
  async function submit(observation: Observation) {
    turn = await write<Turn>(`check-ins/${created.id}/dialogue`, {
      attempt_id: created.initial_attempt_id, key: `${run.id}:${++sequence}`, after_turn_id: turn?.turn_id ?? null, observation,
    });
    return turn.step;
  }
  let step = await submit({ kind: "start" });
  if (step !== "identity") return step;
  step = await submit(yes);
  if (step === "consent") step = await submit(yes);
  for (const [expected, observation] of replies[run.scenario]) {
    if (step === "closed") return step; // E.g. a saved refusal; do not submit routine inputs.
    if (step !== expected) throw new Error("Unexpected saved dialogue step");
    step = await submit(observation);
  }
  if (step !== "closed") throw new Error("The saved dialogue did not close");
  return step;
}

export function ScenarioControls({ patientId, timezone, onSaved, refresh }: {
  patientId: string | null; timezone: string; onSaved: (id: string) => void; refresh: () => void;
}) {
  const storageKey = `ovoz-pending-replay:${patientId}`;
  const lock = useRef(false);
  const [pending, setPending] = useState<Run | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (!patientId) return;
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey) ?? "null") as Run | null;
      if (saved && Object.hasOwn(scenarioLabels, saved.scenario)) setPending(saved);
    } catch { /* A fresh run remains possible if browser storage is unavailable. */ }
    setLoaded(true);
  }, [patientId, storageKey]);

  async function start(scenario: Scenario) {
    if (!patientId || !loaded || lock.current || (pending && pending.scenario !== scenario)) return;
    lock.current = true;
    setRunning(true);
    const run = pending ?? {
      id: crypto.randomUUID(), scenario, date: new Intl.DateTimeFormat("sv-SE", { timeZone: timezone, dateStyle: "short" }).format(),
    };
    setPending(run);
    try { sessionStorage.setItem(storageKey, JSON.stringify(run)); } catch { /* In-tab retry still keeps the run key. */ }
    setMessage(`Running ${scenarioLabels[scenario]}…`);
    try {
      await replay(run, patientId, onSaved);
      setPending(null);
      try { sessionStorage.removeItem(storageKey); } catch { /* Storage is optional. */ }
      setMessage("Replay ended. See the saved record for its outcome.");
    } catch {
      setMessage("Replay paused. Retry the same run to recover its saved progress.");
    } finally {
      lock.current = false;
      setRunning(false);
      refresh();
    }
  }

  return <section className="surface scenarios" aria-labelledby="scenario-title">
    <div className="section-heading">
      <h2 id="scenario-title">Scenario replay</h2>
      <button type="button" className="button secondary" disabled aria-describedby="scenario-note"><Phone aria-hidden="true" /> Call now</button>
    </div>
    <div className="scenario-buttons" aria-describedby="scenario-note" role="group" aria-label="Synthetic scenarios">
      {(Object.keys(scenarioLabels) as Scenario[]).map((scenario) => <button className="button" type="button" key={scenario}
        disabled={!patientId || !loaded} aria-disabled={running || Boolean(pending && pending.scenario !== scenario)} onClick={() => void start(scenario)}>
        {pending?.scenario === scenario ? (running ? "Running: " : "Retry: ") : ""}{scenarioLabels[scenario]}
      </button>)}
    </div>
    <p id="scenario-note" className="meta">Synthetic replay only. No real calls or messages are sent.</p>
    {message && <p role="status" className="meta replay-status">{message}</p>}
  </section>;
}
