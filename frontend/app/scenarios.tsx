import { Check, PackageOpen, TriangleAlert, ArrowRight, Phone } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export const scenarioLabels = { normal: "Normal", ran_out: "Ran out", red: "Chest pain + BP 190/110" } as const;
type Scenario = keyof typeof scenarioLabels;
const scenarioInfo = {
  normal: { icon: Check, title: "A normal day", tone: "normal", result: "Family summary", text: "3/3 doses · Sugar 120 · BP 130/80", expectation: "Confirmed readings. No visit task or urgent incident." },
  ran_out: { icon: PackageOpen, title: "Medicine ran out", tone: "warning", result: "ASHA follow-up", text: "2/3 doses · Sugar 210 · Dizziness", expectation: "A missed dose with a reason, a visit task and a family summary." },
  red: { icon: TriangleAlert, title: "Chest pain + high BP", tone: "red", result: "Urgent incident", text: "Chest pain · BP 190/110 · Call interrupted", expectation: "One red incident. Acknowledge it, then resolve it separately." },
} as const;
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
    <div className="section-heading"><div><h2 id="scenario-title">Choose a scenario</h2><p className="muted">Run these in order for a complete demo, or jump to any outcome.</p></div><a href="/instructions#sample-scenarios">What should I show?</a></div>
    <div className="scenario-buttons" aria-describedby="scenario-note" role="group" aria-label="Synthetic scenarios">
      {(Object.keys(scenarioLabels) as Scenario[]).map((scenario) => {
        const info = scenarioInfo[scenario]; const Icon = info.icon;
        return <button className={`scenario-choice ${info.tone}`} type="button" key={scenario} aria-label={`${pending?.scenario === scenario ? (running ? "Running scenario: " : "Retry saved run: ") : "Run scenario: "}${info.title}`} aria-describedby={`scenario-${scenario}-facts scenario-${scenario}-expectation`}
          disabled={!patientId || !loaded} aria-disabled={running || Boolean(pending && pending.scenario !== scenario)} onClick={() => void start(scenario)}>
          <span className="scenario-heading"><Icon aria-hidden="true" /><span className={`status ${info.tone}`}>{info.result}</span></span>
          <strong>{info.title}</strong><span className="scenario-facts" id={`scenario-${scenario}-facts`}>{info.text}</span><span className="scenario-expectation" id={`scenario-${scenario}-expectation`}>{info.expectation}</span>
          <span className="scenario-run">{pending?.scenario === scenario ? (running ? "Running scenario…" : "Retry saved run") : "Run scenario"}<ArrowRight aria-hidden="true" /></span>
        </button>;
      })}
    </div>
    <div className="scenario-foot"><p id="scenario-note" className="meta">Replays send no calls or messages. Telegram sending below is a separate action.</p></div>
    <p role="status" aria-atomic="true" className="replay-status">{message || "Ready when you are. Choose a scenario above to begin."}</p>
    <div className="live-roleplay-callout"><div><h3>Want to role-play a real call?</h3><p>Follow the Hindi script and operator steps for an authorized phone test.</p></div><a className="button accent" href="/instructions#live-roleplay"><Phone aria-hidden="true" /> Open real-call guide <ArrowRight aria-hidden="true" /></a></div>
  </section>;
}
