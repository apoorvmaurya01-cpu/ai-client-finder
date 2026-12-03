import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { Search, Users, Save, ExternalLink, Trash2, Download, Globe, Briefcase, Mail, Copy, LoaderCircle } from "lucide-react";
import "./style.css";

const KEY = "acf_saved_leads_v2";
const BACKEND = import.meta.env.VITE_RESEARCH_BACKEND || "https://apoorv-client-finder-engine.onrender.com";

function understandPrompt(raw) {
  const text = raw.trim();
  const lower = text.toLowerCase();
  const count = Number((lower.match(/\b(\d{1,2})\b/) || [])[1]) || 25;

  let service = "Video Editing";
  if (/\bseo\b/.test(lower)) service = "SEO";
  else if (/social media management|social media marketing/.test(lower)) service = "Social Media Management";
  else if (/graphic design|logo|branding|menu design|poster/.test(lower)) service = "Graphic Design";
  else if (/web development|web design|build a website|website development/.test(lower)) service = "Web Development";
  else if (/video editing|reels|short[- ]form video|video content|youtube shorts|tiktok videos/.test(lower)) service = "Video Editing";

  const locationMatch = lower.match(/\b(?:in|around|near|from)\s+(?:the\s+)?([a-z][a-z\s,.-]{1,45}?)(?=\s+(?:that|who|which|needing|need|with|for|looking|requiring|and|having)\b|[,.;]|$)/i);
  let location = "United States";
  if (locationMatch) {
    const rawLocation = locationMatch[1].trim().replace(/\s+/g, " ");
    const key = rawLocation.replace(/[,.]/g, "").trim();
    const known = {
      "united states": "United States", "united states of america": "United States",
      "usa": "United States", "us": "United States", "america": "United States",
      "united kingdom": "United Kingdom", "uk": "United Kingdom", "great britain": "United Kingdom",
      "india": "India", "lucknow": "Lucknow, India", "mumbai": "Mumbai, India",
      "delhi": "Delhi, India", "bangalore": "Bengaluru, India", "bengaluru": "Bengaluru, India"
    };
    location = known[key] || rawLocation.replace(/\b[a-z]/g, c => c.toUpperCase());
  } else if (/\blucknow\b/.test(lower)) location = "Lucknow, India";
  else if (/\bmumbai\b/.test(lower)) location = "Mumbai, India";
  else if (/\b(delhi|new delhi)\b/.test(lower)) location = "Delhi, India";
  else if (/\b(india|indian)\b/.test(lower)) location = "India";
  else if (/\b(worldwide|global|international)\b/.test(lower)) location = "Worldwide";

  let cleaned = text.replace(/^\s*(please\s+)?(find|search|discover|look for|get me|find me)\s+/i, "");
  cleaned = cleaned.replace(/\b\d{1,2}\b/g, " ").trim();
  const locationPhrase = cleaned.match(/\b(?:in|around|near|from)\s+(?:the\s+)?[a-z][a-z\s,.-]{1,45}?(?=\s+(?:that|who|which|needing|need|with|for|looking|requiring|and|having)\b|[,.;]|$)/i);
  if (locationPhrase) cleaned = cleaned.slice(0, locationPhrase.index);
  cleaned = cleaned.split(/\b(?:that|who|which|needing|need|looking for|requiring|with|having)\b/i)[0];
  const niche = cleaned
    .replace(/\b(?:public|listed|email|emails|mail|contact|details|website|websites|instagram|reels|short[- ]form video|video editing|video content|youtube shorts|tiktok videos|graphic design|branding|logo design|web development|website development|social media management|social media marketing|seo|clients|businesses|business|companies|company|please|better|their|a|an|the|for|to|me|find|search|discover)\b/ig, " ")
    .replace(/[^\p{L}\p{N}\s&'-]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
  return {
    niche: niche.length >= 2 ? niche : "local businesses",
    location,
    service,
    quantity: Math.max(5, Math.min(50, count))
  };
}

function serviceValue(service) {
  const offers = {
    "Video Editing": "I can turn your existing footage into polished short-form videos with strong hooks, clean subtitles, purposeful pacing and platform-ready exports.",
    "Graphic Design": "I can create consistent, professional visual assets—from promotional creatives and menus to social posts—that make your brand easier to recognise.",
    "Web Development": "I can build or improve a fast, mobile-friendly website with clear navigation and a simple path for customers to enquire or book.",
    "Social Media Management": "I can help plan a consistent content presence, create platform-ready posts and keep the brand voice clear.",
    "SEO": "I can improve the foundations of your website's search visibility with clear page structure, useful content and local-intent optimisation."
  };
  return offers[service] || "I can help improve your brand's digital presence with practical, well-presented creative work.";
}
function whyHire(lead) {
  const reasons = [];
  if (lead.email) reasons.push("There is a publicly listed email, so you can contact the business directly.");
  if ((lead.evidence || []).some(x => /social|video/i.test(x))) reasons.push("The checked website references social or video content, which is relevant to your offer.");
  if ((lead.evidence || []).some(x => /no linked social/i.test(x))) reasons.push("The website navigation did not expose a linked social profile; verify their active channels before pitching.");
  reasons.push("Your portfolio gives the owner a place to judge your actual work before committing.");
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
    try {
      const response = await fetch(BACKEND + "/research", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(parsed)
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || "Research failed. Please try again.");
      setResults(data.results || []);
      setStatus((data.results || []).length ? `Checked ${data.inspected} public websites. Found ${data.results.length} prospects. ${data.notice || ""}` : "No suitable public prospects found. Try another niche or location.");
    } catch (err) {
      setStatus(err.message.includes("Failed to fetch") ? "The research backend is not deployed yet. Deploy the Render service from this repository first." : err.message);
    } finally { setBusy(false); }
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
        {status && <div className="alert success" onClick={() => setStatus("")}>{status} ×</div>}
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
          {results.length > 0 && <><div className="toolbar"><div><h2>{results.length} prospects discovered</h2><p className="muted">Businesses are ranked by public contact availability and relevant signals.</p></div><button className="secondary" onClick={() => copy(results.map(pitchFor).join("\n\n----------------\n\n"))}><Copy /> Copy all pitches</button></div>
            <div className="prospect-grid">{results.map((lead, i) => <article className="prospect-card" key={lead.domain + i}>
              <div className="prospect-top"><span className="source-type">#{i + 1} · {lead.domain}</span><span className="score-chip">Fit score {lead.score}/100</span></div>
              <h3>{lead.name}</h3><p className="prospect-url">{lead.website}</p>
              <div className="opportunity"><b>Potential opportunity</b><br />{lead.opportunity}</div>
              <div className="evidence"><b>Why this lead ranked here</b>{(lead.evidence || []).map((x, j) => <p key={j}>• {x}</p>)}{lead.snippet && <p>Search excerpt: {lead.snippet}</p>}<p className="score-explain">The fit score is a rule-based indicator from visible website signals—not a guarantee that the business needs or will buy the service.</p></div>
              <div className="hire-reasons"><b>Why they may hire you</b><ul>{whyHire(lead).map((x,j)=><li key={j}>{x}</li>)}</ul><p>{serviceValue(lead.service)}</p></div>
              <div className="lead-meta">{lead.email ? <><Mail size={13} /> {lead.email}</> : "No public email found on checked pages"}</div>
              <div className="lead-links">{Object.entries(lead.socials || {}).map(([k, v]) => <a key={k} href={v} target="_blank" rel="noreferrer">{k} ↗</a>)}</div>
              <div className="prospect-actions"><a href={lead.website} target="_blank" rel="noreferrer"><ExternalLink /> Open website</a><button className="primary" onClick={() => saveLead(lead)}><Save /> Save prospect</button></div>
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
