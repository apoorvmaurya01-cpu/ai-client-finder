import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { Search, Users, Save, ExternalLink, Trash2, Download, Globe, Briefcase, Mail, Copy, LoaderCircle } from "lucide-react";
import "./style.css";
import { understandPrompt } from "./promptParser";

const KEY = "acf_saved_leads_v2";
const BACKEND = import.meta.env.VITE_RESEARCH_BACKEND || "https://apoorv-client-finder-engine.onrender.com";

function serviceValue(service) {
  const offers = {
    "Video Editing": "I can turn your existing footage into polished short-form videos with strong hooks, clean subtitles, purposeful pacing and platform-ready exports.",
    "Graphic Design": "I can create consistent, professional visual assets—from promotional creatives and menus to social posts—that make your brand easier to recognise.",
    "Web Development": "I can build or improve a fast, mobile-friendly website with clear navigation and a simple path for customers to enquire or book.",
    "Social Media Management": "I can help plan a consistent content presence, create platform-ready posts and keep the brand voice clear.",
    "SEO": "I can improve the foundations of your website's search visibility with clear page structure, useful content and local-intent optimisation.",
    "Animation": "I can create purposeful motion graphics and short animations that explain products, strengthen campaigns and make brand content more engaging.",
    "Copywriting": "I can write clear, audience-focused website and campaign copy with stronger structure, useful calls to action and a consistent brand voice.",
    "UI/UX Design": "I can improve interface clarity and user flows with practical wireframes, visual hierarchy and mobile-first design thinking.",
    "Email Marketing": "I can help plan focused email campaigns, write useful messages and improve newsletter consistency and calls to action.",
    "Paid Advertising": "I can help prepare ad creative and campaign messaging, with clear testing ideas and landing-page alignment.",
    "Virtual Assistance": "I can support recurring admin workflows, research, organisation and customer-facing tasks with clear processes.",
    "Photography": "I can create or edit product and brand imagery that presents the business consistently across its website and social channels.",
    "Translation": "I can translate and localise customer-facing content so it reads naturally for the intended audience.",
    "Data Entry": "I can organise and maintain accurate digital records, product listings and structured business information."
  };
  return offers[service] || "I can help improve your brand's digital presence with practical, well-presented creative work.";
}
function whyHire(lead) {
  const evidence = lead.evidence || [];
  const hasVideoProof = evidence.some(x => /contains a public video link|references social\/video channels/i.test(x));
  const hasSocialProof = evidence.some(x => /links to at least one social profile/i.test(x));
  const hasDesignSignals = evidence.some(x => /design-relevant business content/i.test(x));
  const hasSeoGap = evidence.some(x => /no meta description/i.test(x));
  const reasons = [];
  if (lead.service === "Video Editing") {
    reasons.push(hasVideoProof
      ? "The website already uses video or social channels, so you can propose turning existing material into stronger short-form edits."
      : "A video-editing need is not proven yet; check recent public posts and pitch only if you find a clear content gap.");
  } else if (lead.service === "Graphic Design") {
    reasons.push(hasDesignSignals
      ? "The site contains menus, offers or brand material where your design portfolio can demonstrate a more consistent visual treatment."
      : "Review the brand and promotional graphics first, then suggest one visible design improvement.");
  } else if (lead.service === "Web Development") {
    reasons.push("You can review the live website on mobile and offer a focused fix only if you can demonstrate a navigation, layout or enquiry issue.");
  } else if (lead.service === "Social Media Management") {
    reasons.push(hasSocialProof
      ? "The website links to social profiles; you can review their recent activity and offer a practical content-consistency plan."
      : "No linked social profile was verified; check the business's active channels before making a social-management pitch.");
  } else if (lead.service === "SEO") {
    reasons.push(hasSeoGap
      ? "The homepage is missing a meta description, giving you one specific SEO issue to review and explain."
      : "You can offer a small, evidence-led SEO review of titles, descriptions and local search pages.");
  }
  reasons.push("Your portfolio lets the owner judge your actual work before deciding whether to discuss a project.");
  return reasons;
}
function nextSteps(lead) {
  const tasks = ["Open the website and verify the business is active.", "Check its latest social posts and identify one specific improvement.", "Review the portfolio and choose 1–2 relevant examples.", "Personalise the email with that observation, then send it manually.", "Follow up once after 3–5 working days if there is no reply."];
  if (!lead.email) tasks.splice(3, 0, "Find a contact form or official social message route; no public email was found.");
  return tasks;
}
function pitchFor(lead) {
  return `Hi ${lead.name || "there"} team,

I came across ${lead.name || "your business"} and noticed ${lead.opportunity || "an opportunity to strengthen your online presence"}. I have not assumed this is a problem—I'd love to share one or two specific ideas after reviewing your current content.

I'm Apoorv, a freelance ${(lead.service || "creative").toLowerCase()} professional based in India. ${serviceValue(lead.service)}

You can see my work here: https://apoorvmaurya01-cpu.github.io/apoorv-portfolio/

Would you be open to me sending a couple of tailored ideas?

Regards,
Apoorv`;
}

function mailtoFor(lead) {
  const subject = `A quick ${(lead.service || "creative").toLowerCase()} idea for ${lead.name || "your team"}`;
  return `mailto:${lead.email || ""}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(pitchFor(lead))}`;
}

function App() {
  const [prompt, setPrompt] = useState("Find 25 restaurants in the United States that need better Instagram reels and have a public contact email");
  const [results, setResults] = useState([]);
  const [saved, setSaved] = useState(() => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; } });
  const [view, setView] = useState("find");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [filter, setFilter] = useState("");
  const parsed = useMemo(() => understandPrompt(prompt), [prompt]);

  function persist(next) { setSaved(next); localStorage.setItem(KEY, JSON.stringify(next)); }
  async function research(e) {
    e?.preventDefault();
    if (!prompt.trim()) { setStatus("Describe the type of clients you want to find."); return; }
    setBusy(true); setStatus("Waking up the research engine and searching public business pages…"); setResults([]);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 55000);
    try {
      const response = await fetch(BACKEND + "/research", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(parsed),
        signal: controller.signal
      });
      const raw = await response.text();
      let data = {};
      try { data = raw ? JSON.parse(raw) : {}; } catch { /* Render/proxy errors can be HTML, not JSON. */ }
      if (!response.ok) {
        if ([502, 503, 504].includes(response.status)) {
          throw new Error("The free research server or a public search source is temporarily busy (HTTP " + response.status + "). Wait 20–30 seconds and try again. Your saved leads are safe.");
        }
        if (response.status === 429) throw new Error("Too many searches were sent too quickly. Wait a minute, then try again.");
        throw new Error(data.detail || data.error || ("Research failed (HTTP " + response.status + "). Please try again."));
      }
      setResults(data.results || []);
      setStatus((data.results || []).length ? `Checked ${data.inspected} public websites. Found ${data.results.length} prospects. ${data.notice || ""}` : "No suitable public prospects found. Try another niche or location.");
    } catch (err) {
      if (err.name === "AbortError") {
        setStatus("This search took too long and was stopped. Try a smaller niche or a more specific location. Your saved leads are safe.");
      } else if (err.message.includes("Failed to fetch")) {
        setStatus("Could not connect to the research server. It may be waking up or temporarily unavailable. Wait 20–30 seconds and try again. Your saved leads are safe.");
      } else {
        setStatus(err.message || "Research failed. Please try again.");
      }
    } finally {
      window.clearTimeout(timeout);
      setBusy(false);
    }
  }
  function saveLead(lead) {
    if (saved.some(x => x.domain === lead.domain)) { setStatus("This business is already saved."); return; }
    persist([{ ...lead, id: crypto.randomUUID(), savedAt: new Date().toISOString() }, ...saved]);
    setStatus("Prospect saved on this device.");
  }
  function remove(id) { persist(saved.filter(x => x.id !== id)); }
  function exportData() {
    const a = document.createElement("a"), u = URL.createObjectURL(new Blob([JSON.stringify(saved, null, 2)], { type: "application/json" }));
    a.href = u; a.download = "client-finder-leads.json"; a.click(); URL.revokeObjectURL(u);
  }
  async function copy(text) {
    try { await navigator.clipboard.writeText(text); setStatus("Outreach draft copied."); }
    catch { setStatus("Clipboard access was blocked by the browser."); }
  }
  const shownSaved = saved.filter(x => JSON.stringify(x).toLowerCase().includes(filter.toLowerCase()));

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Briefcase /></div><div><b>Client Finder</b><small>FREELANCE GROWTH DESK</small></div></div>
      <div className="nav-label">WORKSPACE</div>
      <button className={"nav-item " + (view === "find" ? "active" : "")} onClick={() => setView("find")}><Search /> Find clients</button>
      <button className={"nav-item " + (view === "saved" ? "active" : "")} onClick={() => setView("saved")}><Users /> Saved leads <span>{saved.length}</span></button>
      <div className="sidebar-note"><b>Research first. Pitch second.</b><p>Public business research, contact discovery and opportunity scoring—without paid AI services.</p></div>
      <div className="sidebar-bottom"><div className="cloud-status"><i /> Own research engine · No paid AI</div></div>
    </aside>
    <main className="main">
      <header className="topbar"><div className="crumb">Workspace / {view === "find" ? "Find clients" : "Saved leads"}</div>{view === "saved" && <button className="icon-btn" onClick={exportData}><Download /></button>}</header>
      <section className="content">
        {status && <div className={`alert ${/researching|waking up/i.test(status) ? "info" : /no suitable|no results|already saved|try again later/i.test(status) ? "warning" : /failed|error|not deployed|blocked|unavailable|could not/i.test(status) ? "error" : "success"}`} role="status" onClick={() => setStatus("")}>{status} ×</div>}
        {view === "find" ? <>
          <div className="page-heading"><div><p className="eyebrow">AUTOMATED PROSPECT RESEARCH</p><h1>Tell me who to find.</h1><p className="muted">Write one instruction. The research engine searches public web pages, checks business sites and looks for public contact emails.</p></div><span className="research-tag"><Globe /> No third-party search API</span></div>
          <form className="panel lead-form" onSubmit={research}>
            <div className="panel-head"><div><h2>Your client-finding instruction</h2><p className="muted">Example: Find 30 dentists in London who need better social media videos and list their public emails.</p></div></div>
            <div className="form-grid"><label className="wide">What clients should I find?<textarea className="research-prompt" rows="4" value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Find 30 restaurants in the USA that need video editing and have public contact emails…" /></label></div>
            <div className="form-footer"><span className="tiny muted">Interpreted as: {parsed.quantity} · {parsed.niche} · {parsed.location} · {parsed.service}</span><button className="primary" disabled={busy}>{busy ? <LoaderCircle className="spin" /> : <Search />} {busy ? "Researching…" : "Find clients automatically"}</button></div>
          </form>
          <section className="profile-panel">
            <div className="profile-avatar">AM</div><div className="profile-copy"><p className="eyebrow">YOUR FREELANCER PROFILE</p><h2>Apoorv Maurya <span>Independent Freelancer · India</span></h2><p>Video editing · Graphic design · Creative digital services</p><a href="https://apoorvmaurya01-cpu.github.io/apoorv-portfolio/" target="_blank" rel="noreferrer">View portfolio ↗</a></div>
            <div className="profile-promise"><b>Why a client should consider hiring you</b><p>Clear communication, focused creative execution and work samples they can review before starting. Every pitch is tailored to the prospect's visible business context—not a mass-send template.</p></div>
          </section>
          <div className="research-principles"><div><b>Clear prospect identity</b><small>Business name, official website and public contact route</small></div><div><b>Evidence-led fit</b><small>See what was actually found and why a lead ranked higher</small></div><div><b>Next actions</b><small>Personalised pitch plus a practical task checklist for each lead</small></div></div>
          {results.length > 0 && <><div className="toolbar"><div><h2>{results.length} prospects discovered</h2><p className="muted">Ranked by niche match and service-specific website evidence; a public email is shown as a contactability signal.</p></div><button className="secondary" onClick={() => copy(results.map(pitchFor).join("\n\n----------------\n\n"))}><Copy /> Copy all pitches</button></div>
            <div className="prospect-grid">{results.map((lead, i) => <article className="prospect-card" key={lead.domain + i}>
              <div className="prospect-top"><span className="source-type">#{i + 1} · {lead.domain}</span><span className="score-chip">Fit score {lead.score}/100</span></div>
              <h3>{lead.name}</h3><p className="prospect-url">{lead.website}</p>
              <div className="opportunity"><b>Potential opportunity</b><br />{lead.opportunity}</div>
              <div className="evidence"><b>Why this lead ranked here</b>{(lead.evidence || []).map((x, j) => <p key={j}>• {x}</p>)}{lead.snippet && <p>Search excerpt: {lead.snippet}</p>}<p className="score-explain">The fit score is a rule-based indicator from visible website signals—not a guarantee that the business needs or will buy the service.</p></div>
              <div className="hire-reasons"><b>Why they may hire you</b><ul>{whyHire(lead).map((x,j)=><li key={j}>{x}</li>)}</ul><p>{serviceValue(lead.service)}</p></div>
              <div className="lead-meta">{lead.email ? <><Mail size={13} /> {lead.email}</> : "No public email found on checked pages"}</div>
              <div className="lead-links">{Object.entries(lead.socials || {}).map(([k, v]) => <a key={k} href={v} target="_blank" rel="noreferrer">{k} ↗</a>)}</div>
              <div className="prospect-actions"><a href={lead.website} target="_blank" rel="noreferrer"><ExternalLink /> Open website</a>{lead.email && <a href={mailtoFor(lead)}><Mail /> Draft email</a>}<button className="primary" onClick={() => saveLead(lead)}><Save /> Save prospect</button></div>
              <details className="pitch"><summary>Personalised first email</summary><p>{pitchFor(lead)}</p><button className="secondary" onClick={() => copy(pitchFor(lead))}><Copy /> Copy email</button></details>
              <details className="task-list"><summary>What to do next · 5-step action plan</summary><ol>{nextSteps(lead).map((task,j)=><li key={j}>{task}</li>)}</ol></details>
            </article>)}</div>
          </>}
          <p className="disclaimer">This uses an original rule-based research backend, not an AI model or a paid search API. Public search pages may rate-limit automated requests. Email addresses are only included when found on public pages; verify each prospect before outreach. The app does not send emails automatically.</p>
        </> : <>
          <div className="page-heading"><div><p className="eyebrow">YOUR FREELANCE PIPELINE</p><h1>Saved prospects.</h1><p className="muted">Your selected prospects saved in this browser.</p></div></div>
          <div className="toolbar"><h2>{saved.length} saved leads</h2><input className="searchbox" placeholder="Filter saved leads…" value={filter} onChange={e => setFilter(e.target.value)} /></div>
          {shownSaved.map((p, i) => <article className="lead-card" key={p.id || p.domain + i}><div className="lead-main"><div className="avatar">{p.name?.[0] || "?"}</div><div className="lead-info"><h3>{p.name}</h3><div className="lead-meta">{p.domain} · {p.service} · score {p.score}</div><p>{p.opportunity}</p><p>{p.email || "No public email found"}</p><div className="lead-links"><a href={p.website} target="_blank" rel="noreferrer">Website ↗</a></div></div></div><button className="icon-btn danger" onClick={() => remove(p.id)}><Trash2 /></button><details className="pitch"><summary>View personalised first email</summary><p>{pitchFor(p)}</p><button className="secondary" onClick={() => copy(pitchFor(p))}><Copy /> Copy email</button></details></article>)}
          {saved.length === 0 && <div className="empty panel"><h3>No saved prospects yet</h3><p className="muted">Run a search and save the businesses worth contacting.</p></div>}
          <p className="disclaimer">Saved prospects remain in this browser. Use Export to keep a backup.</p>
        </>}
        <footer className="footer-note">AI Client Finder · Self-built research engine · No paid AI or search API</footer>
      </section>
    </main>
  </div>;
}
createRoot(document.getElementById("root")).render(<App />);
