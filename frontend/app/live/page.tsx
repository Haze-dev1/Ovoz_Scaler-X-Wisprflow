"use client";

import { SiteHeader, SiteFooter } from "../site-header";

import { useState } from "react";
import { label, type Detail } from "../check-in-record";

type Incident = { id: string; check_in_id: string; rule_reasons: string[]; acknowledgement: object | null; resolution: object | null };
type Visit = { id: string; check_in_id: string; reason: string; state: string; completion_note: string | null };

export default function LiveWorkspace() {
  const [token, setToken] = useState("");
  const [attempt, setAttempt] = useState("");
  const [record, setRecord] = useState<Detail | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [visits, setVisits] = useState<Visit[]>([]);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("Enter your operator token and the saved attempt ID to review a call.");
  const [busy, setBusy] = useState(false);
  const [telegram, setTelegram] = useState("");

  async function request<T>(path: string, post = false, body: object = {}): Promise<T> {
    const response = await fetch(`/api/live/eigi/${path}`, {
      method: post ? "POST" : "GET", cache: "no-store", signal: AbortSignal.timeout(25000),
      headers: { Authorization: `Bearer ${token}`, ...(post ? { "Content-Type": "application/json" } : {}) },
      ...(post ? { body: JSON.stringify(body) } : {}),
    });
    if (!response.ok) {
      if (response.status === 401) throw new Error("The operator token was not accepted.");
      if (response.status === 404) throw new Error("Live mode is off, or this attempt was not found.");
      if (response.status === 409) throw new Error("This action conflicts with the saved state. Reload the call before trying again.");
      throw new Error("The live service is unavailable. Check backend setup and try again.");
    }
    return response.json();
  }

  async function load() {
    const [detail, followUp] = await Promise.all([
      request<Detail>(`attempts/${attempt}`), request<{ incidents: Incident[]; tasks: Visit[] }>("follow-up"),
    ]);
    setRecord(detail);
    const notice = detail.actions.find((action) => action.purpose === "telegram_summary");
    setTelegram(notice ? notice.provider_id ? "Sent to Telegram. Recipient receipt is not verified." : notice.status === "failed" ? "Telegram rejected the send. Check configuration; it will not resend automatically." : "Telegram outcome is uncertain. Check your chat before any further action; this send will not retry." : "");
    setIncidents(followUp.incidents.filter((incident) => incident.check_in_id === detail.id));
    setVisits(followUp.tasks.filter((visit) => visit.check_in_id === detail.id));
  }

  async function act(action?: string, body: object = {}) {
    if (busy) return;
    setBusy(true);
    setMessage(action ? "Saving operator action…" : "Loading saved call…");
    try {
      if (action) await request(action, true, body);
      await load();
      setMessage(action ? "Action saved. The current record is shown below." : "Saved call loaded. Refresh to see new answers.");
    } catch (error) {
      setRecord(null); setIncidents([]); setVisits([]);
      setMessage(error instanceof Error ? error.message : "Unable to load the saved call.");
    } finally { setBusy(false); }
  }

  async function sendTelegram() {
    if (busy) return;
    setBusy(true);
    setTelegram("Sending saved summary…");
    try {
      await request(`attempts/${attempt}/telegram`, true);
      await load();
    } catch (error) {
      setTelegram(error instanceof Error ? error.message : "Telegram outcome is uncertain. Reload before trying again.");
    } finally { setBusy(false); }
  }

  return <>
    <SiteHeader active="live" />
    <main id="main" className="shell workspace" tabIndex={-1}>
      <div className="page-intro"><div><h1>From a real call to a saved record.</h1><p>Private operator review for authorized fictional role-play tests.</p></div><a className="text-link" href="/instructions#live-roleplay">Read the live-call guide →</a></div>
      <section className="surface" aria-labelledby="live-title">
        <h2 id="live-title">Review a live check-in</h2>
        <p className="muted">Authorized Kamla role-play calls only. Follow-up actions are recorded. Telegram sends only when you choose the action below; doctor transfer remains separate.</p>
        <form className="operator-form" onSubmit={(event) => { event.preventDefault(); void act(); }}>
          <label>Operator token<input type="password" autoComplete="off" value={token} required
            onChange={(event) => { setToken(event.target.value); setRecord(null); setIncidents([]); }} /></label>
          <label>Attempt ID<input value={attempt} required pattern="[a-f0-9]{32}" spellCheck={false}
            onChange={(event) => { setAttempt(event.target.value.trim()); setRecord(null); setIncidents([]); }} /></label>
          <div className="actions">
            <button className="button" disabled={busy || !token || !/^[a-f0-9]{32}$/.test(attempt)}>{busy ? "Loading…" : "Load / refresh call"}</button>
            <button className="button secondary" type="button" onClick={() => { setToken(""); setRecord(null); setIncidents([]); setMessage("Signed out. The operator token was cleared from this page."); }}>Sign out</button>
          </div>
        </form>
        <p role="status" aria-live="polite">{message}</p>
        <p className="meta">Your operator token stays in this page’s memory and is cleared when you leave or sign out.</p>
      </section>
      {record && <>
        <section className="surface" aria-labelledby="outcome-title">
          <h2 id="outcome-title">Saved result</h2>
          <p><span className={`status ${record.severity ?? ""}`}>{label(record.severity ?? "not assessed")}</span> · {label(record.lifecycle)} · {label(record.outcome ?? "no final outcome")}</p>
          <ul className="rows">{record.readings.map((reading) => <li key={reading.kind}>
            <strong>{label(reading.kind)} · {label(reading.state)}</strong>
            <p>{reading.candidate.value ?? [reading.candidate.systolic, reading.candidate.diastolic].map((value) => value ?? "?").join(" / ")} {reading.candidate.unit}</p>
          </li>)}</ul>
          <h3>Telegram summary</h3>
          <p className="meta">Send this fictional check-in to your configured private Telegram chat. This does not notify or acknowledge a doctor.</p>
          <button className="button secondary" type="button" disabled={busy || !record.ended_at || record.actions.some((action) => action.purpose === "telegram_summary")} onClick={() => void sendTelegram()}>Send summary to Telegram</button>
          <p role="status" aria-live="polite" className="meta">{telegram}</p>
          <h3>Due doses</h3><ul className="rows">{record.doses.map((dose) => <li key={dose.id}>{dose.medicine} · {label(dose.response?.status ?? "unanswered")}{dose.response?.reason && ` · ${label(dose.response.reason)}`}</li>)}</ul>
        </section>
        <section className="surface" aria-labelledby="incident-title"><h2 id="incident-title">Doctor follow-up</h2>
          {!incidents.length && <p>No saved red incident for this check-in.</p>}
          <ul className="follow-up-list">{incidents.map((incident) => <li className="follow-up-item" key={incident.id}>
            <strong>{incident.rule_reasons.map(label).join(" · ")}</strong>
            <p>{incident.resolution ? "Resolved" : incident.acknowledgement ? "Acknowledged · awaiting resolution" : "Not acknowledged"}</p>
            {!incident.resolution && <button className="button secondary" disabled={busy} onClick={() => void act(`incidents/${incident.id}/${incident.acknowledgement ? "resolve" : "acknowledge"}`)}>{incident.acknowledgement ? "Resolve incident" : "Acknowledge incident"}</button>}
          </li>)}</ul>
          <h3>Recipient actions</h3><ul className="rows">{record.actions.map((action) => <li key={action.action_key}>{label(action.recipient_role)} · {label(action.purpose)} · {label(action.status)}</li>)}</ul>
          <p className="meta">Created means saved for follow-up. It does not mean delivered or acknowledged by a recipient.</p>
        </section>
        <section className="surface" aria-labelledby="visits-title"><h2 id="visits-title">ASHA follow-up</h2>
          {!visits.length && <p>No saved visit task for this check-in.</p>}
          <ul className="follow-up-list">{visits.map((visit) => <li className="follow-up-item" key={visit.id}>
            <strong>{label(visit.reason)} · {label(visit.state)}</strong>
            {visit.state === "completed" ? <p className="saved-note">{visit.completion_note}</p> : <form className="operator-form" onSubmit={(event) => { event.preventDefault(); void act(`tasks/${visit.id}/complete`, { note: notes[visit.id]?.trim() }); }}>
              <label>Visit note<input required maxLength={500} value={notes[visit.id] ?? ""} onChange={(event) => setNotes({ ...notes, [visit.id]: event.target.value })} /></label>
              <button className="button secondary" disabled={busy || !notes[visit.id]?.trim()}>Complete visit task</button>
            </form>}
          </li>)}</ul>
        </section>
        <section className="surface" aria-labelledby="transcript-title"><h2 id="transcript-title">Saved dialogue</h2>
          <ol className="rows">{record.events.filter((event) => event.payload.type === "utterance").map((event) => <li key={event.id}><strong>{label(event.speaker)}</strong><p lang="hi">{"text" in event.payload ? event.payload.text : ""}</p></li>)}</ol>
          <p className="meta">Application-owned dialogue entries, not a complete Eigi audio transcript.</p>
        </section>
      </>}
      <a href="/care-team">Return to synthetic demo</a>
    </main><SiteFooter />
  </>;
}
