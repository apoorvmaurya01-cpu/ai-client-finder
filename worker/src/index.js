import { neon } from "@neondatabase/serverless";

const json = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", ...headers },
  });

function corsHeaders(request, env) {
  const origin = request.headers.get("Origin") || "";
  const allowed = env.ALLOWED_ORIGIN || "";
  if (origin && origin === allowed) {
    return {
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Credentials": "true",
      "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Vary": "Origin",
    };
  }
  return {};
}

const enc = new TextEncoder();
function toB64Url(bytes) {
  let s = "";
  for (const b of new Uint8Array(bytes)) s += String.fromCharCode(b);
  return btoa(s).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
}
async function sign(value, secret) {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return toB64Url(await crypto.subtle.sign("HMAC", key, enc.encode(value)));
}
async function makeSession(env) {
  const exp = Date.now() + 1000 * 60 * 60 * 24 * 7;
  const body = toB64Url(enc.encode(JSON.stringify({ exp })));
  return `${body}.${await sign(body, env.SESSION_SECRET)}`;
}
async function validSession(request, env) {
  const raw = request.headers.get("Cookie") || "";
  const token = raw.split(";").map(x => x.trim()).find(x => x.startsWith("acf_session="))?.slice("acf_session=".length);
  if (!token || !env.SESSION_SECRET) return false;
  const [body, signature] = token.split(".");
  if (!body || !signature || signature !== await sign(body, env.SESSION_SECRET)) return false;
  try {
    const payload = JSON.parse(atob(body.replaceAll("-", "+").replaceAll("_", "/")));
    return payload.exp > Date.now();
  } catch { return false; }
}
function cookie(value, maxAge) {
  return `acf_session=${value}; HttpOnly; Secure; SameSite=None; Path=/; Max-Age=${maxAge}`;
}
function getDb(env) {
  if (!env.DATABASE_URL) throw new Error("DATABASE_URL secret is not configured");
  return neon(env.DATABASE_URL);
}


function cleanText(s=""){return s.replace(/<[^>]*>/g," ").replace(/&amp;/g,"&").replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/\\s+/g," ").trim()}
function searchTarget(raw){try{const u=new URL(raw,"https://duckduckgo.com"),v=u.searchParams.get("uddg");return v?decodeURIComponent(v):u.href}catch{return raw}}
function draftPitch(name,service,location,opportunity){const offers={"Video Editing":"short-form reels and video edits","Graphic Design":"consistent social and promotional design","Web Development":"a clear, mobile-friendly website","Social Media Management":"a consistent content plan","Copywriting":"clearer messaging that encourages enquiries","SEO":"better visibility in relevant searches","Animation & Motion Design":"motion-led brand visuals","Photography":"stronger product and brand photography"};return "Hi "+name+" team,\\n\\nI’m Apoorv, an independent creative freelancer based in India. I came across your business while researching "+location+". "+opportunity+" I work on "+(offers[service]||"creative services")+", and I had a couple of ideas that may fit your brand. Would it be alright if I shared a few relevant examples?\\n\\nPortfolio: https://apoorvmaurya01-cpu.github.io/apoorv-portfolio/\\n\\nNo pressure — thought I’d reach out because the work could be relevant."}
function relevanceScore(title,snippet,service,need){const t=(title+" "+snippet).toLowerCase();let n=45;for(const [w,v] of [["instagram",5],["facebook",3],["youtube",4],["reels",9],["website",2],["outdated",12],["2022",6],["2021",7],["2020",8],["no website",18],["coming soon",14]])if(t.includes(w))n+=v;if(service==="Video Editing"&&/video|reel|instagram|youtube|content/.test(t))n+=10;if(service==="Graphic Design"&&/brand|logo|design|menu|poster/.test(t))n+=10;if(service==="Web Development"&&/website|web|online|shop/.test(t))n+=10;if(need&&need.toLowerCase().split(/\\s+/).some(w=>w.length>4&&t.includes(w)))n+=5;return Math.min(92,n)}
async function findPublicProspects(b){const service=String(b.service||"Video Editing").slice(0,80),location=String(b.location||"India").slice(0,100),niche=String(b.niche||"small businesses").slice(0,120),need=String(b.need||"").slice(0,180);const term=service==="Video Editing"?"Instagram reels video content":service==="Graphic Design"?"branding logo social media design":service==="Web Development"?"business website":service==="SEO"?"local business Google search":service==="Social Media Management"?"Instagram social media":service+" business";const queries=['"'+niche+'" "'+location+'" '+term,'"'+niche+'" "'+location+'" Instagram business','"'+niche+'" "'+location+'" contact official'];const found=[];for(const q of queries){const r=await fetch("https://html.duckduckgo.com/html/?q="+encodeURIComponent(q),{headers:{"User-Agent":"Mozilla/5.0 (compatible; ProspectResearch/1.0)","Accept":"text/html"}});if(!r.ok)continue;const html=await r.text(),re=/<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>([\\s\\S]*?)<\\/a>/gi;let m,count=0;while((m=re.exec(html))&&count<12){let source_url=searchTarget(m[1]),name=cleanText(m[2]);if(!/^https?:/.test(source_url)||!name||/duckduckgo\\.com|wikipedia\\.org/.test(source_url)||found.some(x=>x.source_url===source_url))continue;const start=Math.max(0,html.lastIndexOf('class="result ',m.index)-100),block=html.slice(start,Math.min(html.length,re.lastIndex+1400)),snippet=cleanText((block.match(/class="result__snippet"[^>]*>([\\s\\S]*?)<\\/[^>]+>/i)||[])[1]||"");const score=relevanceScore(name,snippet,service,need),evidence=snippet||"Public result matched the selected niche and location; manually verify the need.";const opportunity=/outdated|2020|2021|2022/i.test(name+" "+snippet)?"Some indexed content appears dated; check whether the current content and website are maintained.":/no website|coming soon/i.test(name+" "+snippet)?"The result suggests the website may be missing or incomplete; verify before proposing a site.":service==="Video Editing"?"Review recent social posts for consistent short-form video; tailored reels may help present the business.":service==="Graphic Design"?"Review promotional visuals and branding for consistency before suggesting a refresh.":"Review the public "+service.toLowerCase()+" presence and identify one specific improvement.";const domain=new URL(source_url).hostname.replace(/^www\\./,"");found.push({name,website:/instagram\\.com|facebook\\.com|linkedin\\.com/.test(source_url)?"":source_url,location,service,score,evidence,opportunity,pitch:draftPitch(name,service,location,opportunity),source_url,domain});count++}}return found.sort((a,b)=>b.score-a.score).slice(0,18)}
\nexport default {
  async fetch(request, env) {
    const cors = corsHeaders(request, env);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    const url = new URL(request.url);
    try {
      if (url.pathname === "/api/health") return json({ ok: true, app: "AI Client Finder API" }, 200, cors);

      if (url.pathname === "/api/login" && request.method === "POST") {
        const body = await request.json();
        if (!env.APP_PASSWORD || body.password !== env.APP_PASSWORD) return json({ error: "Invalid password" }, 401, cors);
        const token = await makeSession(env);
        return json({ ok: true }, 200, { ...cors, "Set-Cookie": cookie(token, 604800) });
      }
      if (url.pathname === "/api/logout" && request.method === "POST") {
        return json({ ok: true }, 200, { ...cors, "Set-Cookie": cookie("", 0) });
      }
      if (!(await validSession(request, env))) return json({ error: "Please sign in" }, 401, cors);

      if (url.pathname === "/api/me") return json({ authenticated: true }, 200, cors);\n      if (url.pathname === "/api/discover" && request.method === "POST") { const body = await request.json(); return json({ results: await findPublicProspects(body), notice: "Public search results; verify before contacting." }, 200, cors); }

      const sql = getDb(env);
      if (url.pathname === "/api/leads" && request.method === "GET") {
        const rows = await sql`SELECT id, created_at, service, status, payload FROM leads ORDER BY created_at DESC LIMIT 500`;
        return json({ leads: rows }, 200, cors);
      }
      if (url.pathname === "/api/leads" && request.method === "POST") {
        const lead = await request.json();
        const required = ["name", "service"];
        if (required.some(k => typeof lead[k] !== "string" || !lead[k].trim())) {
          return json({ error: "Lead name and service are required" }, 400, cors);
        }
        const id = crypto.randomUUID();
        const service = lead.service.slice(0, 100);
        const status = typeof lead.status === "string" ? lead.status.slice(0, 40) : "New";
        const clean = {
          name: lead.name.slice(0, 200),
          website: typeof lead.website === "string" ? lead.website.slice(0, 500) : "",
          location: typeof lead.location === "string" ? lead.location.slice(0, 160) : "",
          service,
          opportunity: typeof lead.opportunity === "string" ? lead.opportunity.slice(0, 2000) : "",
          contact: typeof lead.contact === "string" ? lead.contact.slice(0, 300) : "",
          lead_score: Number.isFinite(Number(lead.lead_score)) ? Math.max(0, Math.min(100, Number(lead.lead_score))) : null,
          pitch: typeof lead.pitch === "string" ? lead.pitch.slice(0, 5000) : "",
          status,
          source_url: typeof lead.source_url === "string" ? lead.source_url.slice(0, 500) : "",
        };
        const rows = await sql`
          INSERT INTO leads (id, service, status, payload)
          VALUES (${id}::uuid, ${service}, ${status}, ${JSON.stringify(clean)}::jsonb)
          RETURNING id, created_at, service, status, payload
        `;
        return json({ lead: rows[0] }, 201, cors);
      }
      const match = url.pathname.match(/^\/api\/leads\/([0-9a-f-]+)$/i);
      if (match && request.method === "DELETE") {
        await sql`DELETE FROM leads WHERE id = ${match[1]}::uuid`;
        return json({ ok: true }, 200, cors);
      }
      return json({ error: "Not found" }, 404, cors);
    } catch (error) {
      return json({ error: error?.message || "Server error" }, 500, cors);
    }
  },
};
