import type { Metadata } from "next";
import { ArrowRight, ClipboardCheck, HeartPulse, PhoneCall, ShieldCheck, Users } from "lucide-react";

export const metadata: Metadata = { title: "Ovoz | Hindi voice check-ins" };

const steps = [
  { icon: PhoneCall, title: "A short daily call", text: "One question at a time, in Hindi: doses, sugar, BP and how the day felt." },
  { icon: ClipboardCheck, title: "Every number confirmed", text: "Readings are read back and saved only after the patient agrees." },
  { icon: Users, title: "The right person follows up", text: "Family gets a summary, the ASHA worker a visit, the doctor anything urgent." },
];

export default function Home() {
  return <>
    <header className="masthead">
      <div className="shell masthead-inner">
        <div className="identity"><a className="wordmark" href="/">Ovoz</a><span>Hindi voice check-ins</span></div>
      </div>
    </header>
    <main id="main" className="shell home">
      <section className="hero" aria-labelledby="home-title">
        <p className="eyebrow"><HeartPulse aria-hidden="true" /> For older adults living with diabetes or high blood pressure</p>
        <h1 id="home-title">A daily check-in call, so no missed dose or high reading goes unnoticed.</h1>
        <p className="lede">Ovoz records what the patient reports and routes follow-up to their care team. It never diagnoses or changes a prescription.</p>
      </section>

      <nav className="entry-grid" aria-label="Choose where to start">
        <a className="entry primary" href="/care-team">
          <span className="entry-tag">No setup needed</span>
          <h2>Try a sample check-in</h2>
          <p>Replay three calls for a fictional patient: a normal day, a medicine that ran out, and chest pain with high BP. See the saved record and follow-up.</p>
          <span className="entry-cta">Open the care-team view <ArrowRight aria-hidden="true" /></span>
        </a>
        <a className="entry" href="/live">
          <span className="entry-tag">Operator token required</span>
          <h2>Review a real phone call</h2>
          <p>Look up an authorized test call by its attempt ID, read the saved dialogue and facts, and acknowledge or resolve any urgent incident.</p>
          <span className="entry-cta">Open call review <ArrowRight aria-hidden="true" /></span>
        </a>
      </nav>

      <section className="steps" aria-labelledby="steps-title">
        <h2 id="steps-title" className="sr-only">How it works</h2>
        {steps.map(({ icon: Icon, title, text }) => <div key={title} className="step">
          <Icon aria-hidden="true" />
          <h3>{title}</h3>
          <p className="muted">{text}</p>
        </div>)}
      </section>

      <p className="meta home-note"><ShieldCheck aria-hidden="true" /> Prototype. Sample data is fictional; no calls or messages are sent from the sample view.</p>
    </main>
  </>;
}
