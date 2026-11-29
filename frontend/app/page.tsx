import type { Metadata } from "next";
import { ArrowRight, AudioLines, Check, Phone, PackageOpen, Activity, ClipboardCheck, Users, Stethoscope } from "lucide-react";
import { SiteHeader, SiteFooter } from "./site-header";
import { LanguagePreview } from "./language-preview";

export const metadata: Metadata = {
  title: "Ovoz | When ‘I’m fine’ leaves questions",
  description: "Phone check-ins in a familiar local language. Explore the Hindi prototype and Telugu/Kannada conversation previews, with saved doses, readings and follow-up.",
};

export default function Home() {
  return <>
    <SiteHeader active="home" />
    <div className="home-backdrop" aria-hidden="true"><svg viewBox="0 0 1440 1000" fill="none"><defs><linearGradient id="hero-line-fade" x1="720" y1="80" x2="720" y2="950" gradientUnits="userSpaceOnUse"><stop stopColor="#cfdfd8" stopOpacity="0" /><stop offset=".45" stopColor="#cfdfd8" stopOpacity=".45" /><stop offset="1" stopColor="#cfdfd8" /></linearGradient></defs>{Array.from({ length: 32 }, (_, i) => { const y = 150 + i * 26; return <path key={i} d={`M0 ${y + 100} L120 ${y} H1320 L1440 ${y + 100}`} stroke="url(#hero-line-fade)" strokeWidth=".75" />; })}</svg></div>
    <main id="main" className="home shell" tabIndex={-1}>
      <section className="home-hero" aria-labelledby="home-title">
        <h1 id="home-title">“I’m fine” leaves<br /><span>a lot unanswered.</span></h1>
        <p className="hero-description">A phone check-in in a familiar local language, about medicines, sugar and BP. See what your parent reports and what needs follow-up. Try the Hindi prototype, with Telugu and Kannada conversation previews.</p>
        <div className="hero-actions"><a className="button accent" href="/care-team">Try the Hindi prototype <ArrowRight aria-hidden="true" /></a><a className="button secondary" href="#how-it-works">How Ovoz works</a></div>
        <p className="meta">For parents managing diabetes or high BP. No app for them to learn.</p>
      </section>

      <section className="product-preview" id="how-it-works" aria-labelledby="preview-title">
        <div className="preview-bar"><h2 id="preview-title">One call. A clearer picture.</h2><span>Kamla Devi, 67 · Fictional sample</span></div>
        <div className="preview-lanes">
          <LanguagePreview />
          <div className="preview-lane"><h3><ClipboardCheck aria-hidden="true" /> Answers with context <ArrowRight aria-hidden="true" /></h3>
            <dl className="preview-facts"><div><dt>Morning doses</dt><dd>2 of 3 taken</dd></div><div><dt>Yellow pill</dt><dd className="warning-text">Missed · Ran out</dd></div><div><dt>Sugar</dt><dd>210 mg/dL <span>Confirmed</span></dd></div><div><dt>Blood pressure</dt><dd>Not measured</dd></div><div><dt>Dizziness</dt><dd>Reported</dd></div></dl>
          </div>
          <div className="preview-lane"><h3><Users aria-hidden="true" /> A task for the care team</h3><div className="preview-task"><span className="status warning">Visit task</span><h4>Sunita · ASHA worker</h4><p>Medicine ran out.<br />Dizziness reported.</p><p className="meta">The saved check-in gives her a reason to follow up.</p></div><a className="preview-link" href="/care-team">Explore the saved result <ArrowRight aria-hidden="true" /></a></div>
        </div>
        {["nw", "ne", "sw", "se"].map((position) => <span key={position} className={`frame-mark ${position}`} aria-hidden="true" />)}
      </section>

      <section className="purpose-section" aria-labelledby="purpose-title">
        <div><h2 id="purpose-title">Ask about the pill.<br />Then ask what happened.</h2><p className="lede">Meet Kamla, our fictional patient. She’s 67 and can answer a phone call. Reading a tablet strip is harder. Her son lives in another city, and <span lang="hi">“सब ठीक है”</span> leaves him with little to go on.</p><p className="muted">Ovoz starts with the words she uses: the yellow pill before breakfast, or the small pink pill after tea. If she missed one, it asks why.</p></div>
        <ul className="how-list">
          <li><Phone aria-hidden="true" /><div><h3>A call she already knows how to answer</h3><p>Familiar words on a keypad phone. She doesn’t have to install an app, find a menu or type an answer.</p></div></li>
          <li><PackageOpen aria-hidden="true" /><div><h3>The reason behind a missed dose</h3><p>Forgotten, ran out, discomfort or cost: the reported reason stays with the record, so follow-up has context.</p></div></li>
          <li><Check aria-hidden="true" /><div><h3>Numbers she confirms herself</h3><p>Ovoz reads sugar and BP back before saving them as confirmed. “Not measured” and “unclear” remain visible to the care team.</p></div></li>
        </ul>
      </section>

      <section className="home-demo" aria-labelledby="demo-title">
        <div><h2 id="demo-title">A specific next step<br />for each person.</h2><p>Family needs to know what changed. An ASHA worker needs to know whom to visit and why. The doctor view keeps urgent incidents and their follow-up visible.</p><p>Try three fictional days in Kamla’s life and see how the saved answers change the next step.</p></div>
        <div className="scenario-preview"><span><Check aria-hidden="true" /> Normal day <b>Family: a factual summary</b></span><span><Activity aria-hidden="true" /> Medicine ran out <b>ASHA: a visit with a reason</b></span><span><AudioLines aria-hidden="true" /> Chest pain + high BP <b>Doctor: an urgent incident</b></span><a className="button accent" href="/care-team">Open demo workspace <ArrowRight aria-hidden="true" /></a></div>
      </section>

      <section className="home-team" aria-labelledby="team-title">
        <h2 id="team-title">The team behind Ovoz.</h2>
        <ul><li><h3>Devansh</h3><p>Forward Deployed Engineer @ eigi.ai</p></li><li><h3>Meenal</h3><p>Growth @ Matiks</p></li><li><h3>Rashmin</h3><p>Product &amp; growth @ eigi.ai</p></li></ul>
      </section>
      <aside className="scope-note" aria-labelledby="clinical-boundary-title"><div className="scope-heading"><Stethoscope aria-hidden="true" /><h2 id="clinical-boundary-title">Medical decisions stay with clinicians.</h2></div><dl><div><dt>Ovoz</dt><dd>Records self-reported doses, readings and symptoms.</dd></div><div><dt>Your clinician</dt><dd>Makes diagnosis and prescription decisions.</dd></div></dl></aside>
    </main><SiteFooter />
  </>;
}
