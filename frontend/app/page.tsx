import type { Metadata } from "next";
import { ArrowRight, AudioLines, Check, Phone, PackageOpen, Activity, ArrowUpRight } from "lucide-react";
import { SiteHeader, SiteFooter } from "./site-header";

export const metadata: Metadata = {
  title: "Ovoz | Daily Hindi check-ins on an ordinary phone",
  description: "Hindi phone check-ins for older Indians managing diabetes or high BP. Familiar pill descriptions, confirmed readings and clear follow-up for family and care workers.",
};

export default function Home() {
  return <>
    <SiteHeader active="home" />
    <main id="main" className="home shell" tabIndex={-1}>
      <section className="home-hero" aria-labelledby="home-title">
        <h1 id="home-title">Daily Hindi check-ins.<br /><span>On an ordinary phone.</span></h1>
        <p className="hero-description">For older Indians managing diabetes or high BP. Ovoz asks about familiar pills and daily routines, confirms readings, and records why a dose was missed. Family and care workers see what needs follow-up.</p>
        <div className="hero-actions"><a className="button accent" href="/care-team">Explore the demo <ArrowRight aria-hidden="true" /></a><a className="button secondary" href="/instructions">How to show it</a></div>
        <p className="meta">No patient app, smartphone or mobile data needed. No reading or typing.</p>
      </section>

      <section className="call-story" aria-label="Illustrative check-in to follow-up">
        <div className="call-scene">
          <div className="scene-heading"><span><Phone aria-hidden="true" /> A call to Kamla</span><span className="status normal">Illustrative conversation</span></div>
          <div className="voice-line" aria-hidden="true">{[12,23,17,36,46,24,56,35,19,41,60,32,22,48,29,16,38,52,25,14,33,20,42,27,12].map((h,i)=><i key={i} style={{height:h}} />)}</div>
          <p className="speech" lang="hi">“कमला जी, आज नाश्ते से पहले पीली गोली ली थी?”</p>
          <p className="speech reply" lang="hi">“नहीं, दवा खत्म हो गई है।”</p>
          <p className="meta">“No, I’ve run out of my medicine.”</p>
        </div>
        <div className="story-bridge"><ArrowRight aria-hidden="true" /></div>
        <div className="story-outcome"><span className="status warning">Missed dose · Ran out</span><h2>Sunita knows why<br />to follow up.</h2><p>Ovoz saves the missed dose and its reason. Sunita, the ASHA worker, has a visit task with the check-in as context. Family can see the same reported details.</p><a href="/care-team">See the saved outcome <ArrowUpRight aria-hidden="true" /></a></div>
      </section>

      <section className="purpose-section" aria-labelledby="purpose-title">
        <div><h2 id="purpose-title">Ask about the pill.<br />Then ask what happened.</h2><p className="lede">Meet Kamla, our fictional patient. She’s 67 and can answer a phone call. Reading a tablet strip is harder. Her son lives in another city, and <span lang="hi">“सब ठीक है”</span> leaves him with little to go on.</p><p className="muted">Ovoz starts with the words she uses: the yellow pill before breakfast, or the small pink pill after tea. If she missed one, it asks why.</p></div>
        <ul className="how-list">
          <li><Phone aria-hidden="true" /><div><h3>A call she already knows how to answer</h3><p>Simple Hindi on a keypad phone. She doesn’t have to install an app, find a menu or type an answer.</p></div></li>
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
        <ul><li><h3>Devansh</h3><p>FDE @ eigi.ai</p></li><li><h3>Meenal</h3><p>Growth @ Matiks</p></li><li><h3>Rashmin</h3><p>Product &amp; growth @ eigi.ai</p></li></ul>
      </section>
      <aside className="scope-note"><h2>Medical decisions stay with clinicians.</h2><p>Ovoz records self-reported doses, readings and symptoms. Diagnosis and prescription decisions belong to a clinician.</p></aside>
    </main><SiteFooter />
  </>;
}
