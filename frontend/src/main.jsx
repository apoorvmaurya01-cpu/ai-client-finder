import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { Search, Users, Target, Plus, Download, Trash2, LogOut, Globe2, Sparkles, BriefcaseBusiness, Filter, Menu, X } from "lucide-react";
import "./style.css";

const API = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const api = async (path, options = {}) => {
  const response = await fetch(`${API}${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
};

function App() {
  const [authenticated, setAuthenticated] = useState(false);
  const [checking, setChecking] = useState(true);
  const [password, setPassword] = useState("");
  const [leads, setLeads] = useState([]);
  const [query, setQuery] = useState("");
  const [serviceFilter, setServiceFilter] = useState("All services");
  const [showForm, setShowForm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [form, setForm] = useState({ name:"", website:"", location:"", service:"Video Editing", opportunity:"", contact:"", lead_score:"", pitch:"", source_url:"" });

  async function loadLeads() {
    const data = await api("/api/leads");
    setLeads(data.leads || []);
  }
  useEffect(() => {
    api("/api/me").then(() => { setAuthenticated(true); return loadLeads(); })
      .catch(() => {}).finally(() => setChecking(false));
  }, []);

  async function login(e) {
    e.preventDefault(); setBusy(true); setError("");
    try { await api("/api/login", { method:"POST", body:JSON.stringify({ password }) }); setAuthenticated(true); setPassword(""); await loadLeads(); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function logout() {
    await api("/api/logout", { method:"POST" }).catch(()=>{});
    setAuthenticated(false); setLeads([]);
  }
  async function saveLead(e) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      await api("/api/leads", { method:"POST", body:JSON.stringify({ ...form, lead_score:form.lead_score === "" ? null : Number(form.lead_score) }) });
      setForm({ name:"", website:"", location:"", service:"Video Editing", opportunity:"", contact:"", lead_score:"", pitch:"", source_url:"" });
      setShowForm(false); setNotice("Lead saved to your cloud database."); await loadLeads();
    } catch(e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function removeLead(id) {
    if (!confirm("Delete this saved lead?")) return;
    try { await api(`/api/leads/${id}`, { method:"DELETE" }); await loadLeads(); setNotice("Lead deleted."); }
    catch(e) { setError(e.message); }
  }
  const filtered = useMemo(() => leads.filter(row => {
    const p = row.payload || {};
    const text = [p.name,p.website,p.location,p.service,p.opportunity,p.contact].join(" ").toLowerCase();
    return text.includes(query.toLowerCase()) && (serviceFilter === "All services" || p.service === serviceFilter);
  }), [leads, query, serviceFilter]);
  const services = ["Video Editing","Graphic Design","Web Development","Social Media Management","Copywriting","SEO","Animation & Motion Design","Photography","Other"];
  function exportJson() {
    const blob = new Blob([JSON.stringify(leads.map(x=>({ ...x.payload, id:x.id, created_at:x.created_at })), null, 2)], {type:"application/json"});
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "client-finder-leads.json"; a.click(); URL.revokeObjectURL(a.href);
  }

  if (checking) return <div className="loading">Loading your workspace…</div>;
  if (!authenticated) return <main className="login-wrap"><form className="login-card" onSubmit={login}>
    <div className="brand-mark"><Sparkles size={22}/></div><p className="eyebrow">PRIVATE WORKSPACE</p><h1>AI Client Finder</h1>
    <p className="muted">Your freelance prospecting workspace, available from any browser.</p>
    <label>Workspace password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="Enter your workspace password" required /></label>
    {error && <p className="error">{error}</p>}<button className="primary full" disabled={busy}>{busy?"Signing in…":"Sign in"}</button>
    <p className="tiny muted">Set APP_PASSWORD on your cloud Worker before deployment.</p>
  </form></main>;

  return <div className="app-shell">
    <aside className={`sidebar ${mobileMenu?"open":""}`}>
      <div className="brand"><div className="brand-mark"><Sparkles size={20}/></div><div><b>Client Finder</b><small>FREELANCE GROWTH OS</small></div><button className="icon-btn mobile-close" onClick={()=>setMobileMenu(false)}><X/></button></div>
      <div className="nav-label">WORKSPACE</div><div className="nav-item active"><Users size={17}/> Saved leads <span>{leads.length}</span></div>
      <div className="nav-item"><Target size={17}/> Discovery <em>Coming next</em></div>
      <div className="nav-item"><Sparkles size={17}/> AI proposals <em>Coming next</em></div>
      <div className="nav-label second">PREFERENCES</div><div className="nav-item"><Globe2 size={17}/> Global market</div>
      <div className="sidebar-bottom"><div className="cloud-status"><i/> Cloud workspace online</div><button className="nav-item logout" onClick={logout}><LogOut size={17}/> Sign out</button></div>
    </aside>
    <main className="main">
      <header className="topbar"><button className="icon-btn mobile-open" onClick={()=>setMobileMenu(true)}><Menu/></button><div className="crumb">Workspace <span>/</span> Saved leads</div><div className="top-actions"><span className="secure"><i/> Private workspace</span><button className="icon-btn" title="Export JSON" onClick={exportJson}><Download size={18}/></button></div></header>
      <section className="content">
        <div className="page-heading"><div><p className="eyebrow">YOUR FREELANCE PIPELINE</p><h1>Find your next client.</h1><p className="muted">Keep qualified opportunities in one lightweight cloud workspace.</p></div><button className="primary" onClick={()=>{setShowForm(!showForm);setError("");}}><Plus size={17}/> Add lead</button></div>
        {error && <div className="alert error">{error}</div>}{notice && <div className="alert success" onClick={()=>setNotice("")}>{notice} <span>×</span></div>}
        <div className="stats">
          <div className="stat-card"><div className="stat-icon purple"><Users/></div><span>Total saved leads</span><strong>{leads.length}</strong><small>Only leads you choose to save</small></div>
          <div className="stat-card"><div className="stat-icon green"><Target/></div><span>High-potential leads</span><strong>{leads.filter(x=>(x.payload?.lead_score||0)>=75).length}</strong><small>Score of 75 or higher</small></div>
          <div className="stat-card"><div className="stat-icon blue"><BriefcaseBusiness/></div><span>Services represented</span><strong>{new Set(leads.map(x=>x.payload?.service).filter(Boolean)).size}</strong><small>Across your freelance offers</small></div>
        </div>
        {showForm && <form className="lead-form panel" onSubmit={saveLead}><div className="panel-head"><div><h2>Add a prospect</h2><p className="muted">Save only useful, verified information.</p></div><button type="button" className="icon-btn" onClick={()=>setShowForm(false)}>×</button></div>
          <div className="form-grid">
            <label>Business / creator name *<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})} placeholder="e.g. Example Studio"/></label>
            <label>Service *<select value={form.service} onChange={e=>setForm({...form,service:e.target.value})}>{services.map(s=><option key={s}>{s}</option>)}</select></label>
            <label>Website / profile<input value={form.website} onChange={e=>setForm({...form,website:e.target.value})} placeholder="https://…"/></label>
            <label>Location<input value={form.location} onChange={e=>setForm({...form,location:e.target.value})} placeholder="City, country or Remote"/></label>
            <label>Public business contact<input value={form.contact} onChange={e=>setForm({...form,contact:e.target.value})} placeholder="Public email or contact page"/></label>
            <label>Lead score (0–100)<input type="number" min="0" max="100" value={form.lead_score} onChange={e=>setForm({...form,lead_score:e.target.value})} placeholder="Optional"/></label>
            <label className="wide">Opportunity / observed need<textarea value={form.opportunity} onChange={e=>setForm({...form,opportunity:e.target.value})} placeholder="What specific improvement could you offer?"/></label>
            <label className="wide">Personalized pitch<textarea value={form.pitch} onChange={e=>setForm({...form,pitch:e.target.value})} placeholder="Draft proposal…"/></label>
            <label className="wide">Source URL<input value={form.source_url} onChange={e=>setForm({...form,source_url:e.target.value})} placeholder="Where this lead was found"/></label>
          </div><div className="form-footer"><span className="tiny muted">Stored as a compact JSON record in PostgreSQL.</span><button className="primary" disabled={busy}>{busy?"Saving…":"Save lead"}</button></div>
        </form>}
        <div className="toolbar"><div><h2>Saved prospects</h2><p className="muted">{filtered.length} matching records</p></div><div className="filters"><div className="searchbox"><Search size={17}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search saved leads…"/></div><div className="selectbox"><Filter size={15}/><select value={serviceFilter} onChange={e=>setServiceFilter(e.target.value)}><option>All services</option>{services.map(s=><option key={s}>{s}</option>)}</select></div></div></div>
        {filtered.length===0 ? <div className="empty panel"><div className="empty-icon"><Search size={25}/></div><h3>{leads.length?"No matching leads":"Your pipeline starts here"}</h3><p className="muted">{leads.length?"Try another search or service filter.":"Add your first prospect. Automated discovery and AI qualification are the next development milestone."}</p><button className="secondary" onClick={()=>setShowForm(true)}><Plus size={16}/> Add your first lead</button></div> :
          <div className="lead-list">{filtered.map(row=>{const p=row.payload||{};return <article className="lead-card" key={row.id}><div className="lead-main"><div className="avatar">{(p.name||"?").slice(0,1).toUpperCase()}</div><div className="lead-info"><h3>{p.name}</h3><div className="lead-meta">{p.location||"Location not specified"} <span>·</span> {p.service}</div>{p.opportunity&&<p>{p.opportunity}</p>}<div className="lead-links">{p.website&&<a href={p.website} target="_blank" rel="noreferrer">Website ↗</a>}{p.contact&&<span>{p.contact}</span>}{p.source_url&&<a href={p.source_url} target="_blank" rel="noreferrer">Source ↗</a>}</div></div></div><div className="lead-side">{p.lead_score!==null&&p.lead_score!==undefined&&<div className="score"><strong>{p.lead_score}</strong><small>SCORE</small></div>}<span className="status">{p.status||"New"}</span><button className="icon-btn danger" title="Delete lead" onClick={()=>removeLead(row.id)}><Trash2 size={17}/></button></div>{p.pitch&&<details className="pitch"><summary>View personalized pitch</summary><p>{p.pitch}</p></details>}</article>})}</div>}
        <footer className="footer-note">AI Client Finder <span>·</span> Cloud-first starter <span>·</span> Minimal data retention</footer>
      </section>
    </main>
  </div>;
}

createRoot(document.getElementById("root")).render(<App/>);
