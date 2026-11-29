"use client";

import { useRef, useState } from "react";
import { Send } from "lucide-react";
import type { Detail } from "./check-in-record";

export type TelegramCapability = { available: boolean; reason: string };

export function TelegramDemo({ detail, capability, refresh }: {
  detail?: Detail; capability: TelegramCapability; refresh: () => void;
}) {
  const lock = useRef(false);
  const [busy, setBusy] = useState(false);
  const [attempted, setAttempted] = useState<string>();
  const [feedback, setFeedback] = useState<{ id: string; text: string }>();
  const notice = detail?.actions.find((action) => action.purpose === "telegram_demo_summary");
  const message = busy ? "Sending the selected sample…" : notice
    ? notice.provider_id ? "Sent to Telegram. Open your bot chat to show the received message."
      : notice.status === "failed" ? "Telegram rejected this send. It will not resend automatically."
        : "The send outcome is uncertain. Check your bot chat; this sample will not resend."
    : feedback && detail?.id === feedback.id ? feedback.text
      : !capability.available ? capability.reason
        : !detail?.ended_at ? "Finish a sample scenario above, then send its saved summary." : "Ready to send this selected fictional sample.";

  async function send() {
    if (!detail?.ended_at || !capability.available || lock.current || notice || attempted === detail.id) return;
    const id = detail.id;
    lock.current = true; setBusy(true); setAttempted(id);
    try {
      const response = await fetch(`/api/demo/telegram/${id}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: "{}", signal: AbortSignal.timeout(25000),
      });
      if (!response.ok) {
        if ([400, 403, 404, 409, 422, 429, 503].includes(response.status)) setAttempted(undefined);
        const error = await response.json();
        throw new Error(typeof error.detail === "string" ? error.detail : "Couldn’t confirm the send. Refresh the record and check your bot chat.");
      }
      const result = await response.json();
      setFeedback({ id, text: result.state === "sent" ? "Sent to Telegram. Open your bot chat to show the received message."
        : result.state === "failed" ? "Telegram rejected this send. It will not resend automatically."
          : "The send outcome is uncertain. Check your bot chat before any further action." });
    } catch (error) {
      setFeedback({ id, text: error instanceof Error && error.name !== "TimeoutError" && error.name !== "TypeError" ? error.message
        : "Couldn’t confirm the send. Check your bot chat; this page won’t retry automatically." });
    } finally { lock.current = false; setBusy(false); refresh(); }
  }

  return <section id="sample-telegram" className="telegram-demo" aria-labelledby="telegram-demo-title">
    <div><h2 id="telegram-demo-title"><Send aria-hidden="true" /> Show Telegram working</h2>
      <p>Send this sample’s saved summary to the configured private chat, then show the message in Telegram. No operator token or attempt ID needed.</p>
      <a href="/instructions#telegram-delivery">See the previous receipt and recording steps</a>
    </div>
    <div className="telegram-demo-action"><button className="button" type="button" onClick={() => void send()}
      disabled={busy || !capability.available || !detail?.ended_at || Boolean(notice) || attempted === detail?.id}>
      <Send aria-hidden="true" />{busy ? "Sending…" : notice?.provider_id ? "Sent to Telegram" : "Send sample to Telegram"}
    </button><p role="status" aria-live="polite" aria-atomic="true" className="meta">{message}</p></div>
  </section>;
}
