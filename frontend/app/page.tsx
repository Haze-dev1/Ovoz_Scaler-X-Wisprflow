import type { Metadata } from "next";
import { ArrowRight, AudioLines, Check, Phone, Users, Activity, ArrowUpRight } from "lucide-react";
import { SiteHeader, SiteFooter } from "./site-header";

export const metadata: Metadata = { title: "Ovoz | A familiar voice. A connected care team." };

export default function Home() {
  return <>
    <SiteHeader active="home" />
    <main id="main" className="home shell" tabIndex={-1}>
      <section className="home-hero" aria-labelledby="home-title">
        <h1 id="home-title">A familiar voice.<br /><span>A connected care team.</span></h1>
        <p className="hero-description">A short Hindi phone call helps older adults share their medicine doses, sugar, BP and symptoms. Ovoz turns their answers into a clear next step for the people who care.</p>
        <div className="hero-actions"><a className="button accent" href="/care-team">Explore the demo <ArrowRight aria-hidden="true" /></a><a className="button secondary" href="/instructions">How to show it</a></div>
        <p className="meta">No patient app. No reading or typing. Just a conversation.</p>
      </section>

      <section className="call-story" aria-label="Illustrative check-in to follow-up">
        <div className="call-scene">
          <div className="scene-heading"><span><Phone aria-hidden="true" /> A call to Kamla</span><span className="status normal">Illustrative conversation</span></div>
          <div className="voice-line" aria-hidden="true">{[12,23,17,36,46,24,56,35,19,41,60,32,22,48,29,16,38,52,25,14,33,20,42,27,12].map((h,i)=><i key={i} style={{height:h}} />)}</div>
          <p className="speech" lang="hi">“कमला जी, आज सुबह पीली गोली ली थी?”</p>
          <p className="speech reply" lang="hi">“नहीं, दवा खत्म हो गई है।”</p>
          <p className="meta">“No, I’ve run out of my medicine.”</p>
        </div>
        <div className="story-bridge"><ArrowRight aria-hidden="true" /></div>
        <div className="story-outcome"><span className="status warning">Needs follow-up</span><h2>An answer becomes<br />a reason to visit.</h2><p>A missed dose and its reason are saved. Sunita, the ASHA worker, gets a follow-up task. Family gets a factual summary.</p><a href="/care-team">See the saved outcome <ArrowUpRight aria-hidden="true" /></a></div>
      </section>

      <section className="purpose-section" aria-labelledby="purpose-title">
        <div><h2 id="purpose-title">Care shouldn’t depend<br />on “I’m fine.”</h2><p className="lede">For families living far away, a quick reassurance leaves a lot unsaid. Ovoz makes room for the details, one familiar question at a time.</p><p className="meta">Designed for older Indians living with diabetes or high blood pressure.</p></div>
        <ol className="how-list">
          <li><Phone aria-hidden="true" /><div><h3>Ask in Hindi</h3><p>Doses are described by familiar colours and routines. Kamla answers on her phone.</p></div></li>
          <li><Check aria-hidden="true" /><div><h3>Confirm before saving</h3><p>Spoken readings are read back. Unknown and unmeasured answers stay visible.</p></div></li>
          <li><Users aria-hidden="true" /><div><h3>Give people a next step</h3><p>A family summary, an ASHA visit task, or an urgent incident for doctor review.</p></div></li>
        </ol>
      </section>

      <section className="home-demo" aria-labelledby="demo-title"><div><h2 id="demo-title">One patient. Three days.<br />Three different outcomes.</h2><p>Meet Kamla Devi, 67, our fictional patient in Sitapur. Replay each scenario and watch the care-team view change.</p></div><div className="scenario-preview"><span><Check aria-hidden="true" /> Normal day <b>Family summary</b></span><span><Activity aria-hidden="true" /> Medicine ran out <b>ASHA follow-up</b></span><span><AudioLines aria-hidden="true" /> Chest pain + high BP <b>Urgent incident</b></span><a className="button accent" href="/care-team">Open demo workspace <ArrowRight aria-hidden="true" /></a></div></section>
      <aside className="scope-note"><h2>A check-in assistant, with people in charge.</h2><p>Ovoz records self-reported information. It never diagnoses or changes a prescription. Sample replays simulate follow-up and contact nobody. Optional Telegram sending is a separate action. In the current optional live test, answers are processed after the call; immediate live alerts and doctor transfers are not demonstrated.</p></aside>
    </main><SiteFooter />
  </>;
}
