import { AudioLines, ArrowUpRight } from "lucide-react";

export function SiteHeader({ active }: { active: "home" | "demo" | "guide" | "live" }) {
  return <>
    <a className="skip-link" href="#main">Skip to main</a>
    <header className="site-header shell">
      <a className="brand" href="/" aria-label="Ovoz home"><AudioLines aria-hidden="true" /><span>ovoz<span className="brand-dot">.</span></span></a>
      <nav aria-label="Main navigation">
        <a href="/" aria-current={active === "home" ? "page" : undefined}>Overview</a>
        <a href="/care-team" aria-current={active === "demo" ? "page" : undefined}>Demo workspace</a>
        <a href="/instructions" aria-current={active === "guide" ? "page" : undefined}>Demo guide</a>
      </nav>
      <a className="nav-action" href={active === "demo" ? "/instructions" : "/care-team"}>{active === "demo" ? "How to demo" : "Try the demo"}<ArrowUpRight aria-hidden="true" /></a>
    </header>
  </>;
}

export function SiteFooter() {
  return <footer className="site-footer shell"><a className="brand" href="/">ovoz.</a><p>A voice check-in. A human follow-up.</p><a href="/live">Operator call review <ArrowUpRight aria-hidden="true" /></a><span>Hackathon prototype · Fictional demo data</span></footer>;
}
