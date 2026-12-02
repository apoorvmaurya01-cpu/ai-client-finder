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

export default {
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

      if (url.pathname === "/api/me") return json({ authenticated: true }, 200, cors);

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
