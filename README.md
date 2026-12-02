# AI Client Finder

A cloud-first prospect research workspace for an independent freelancer based in India, selling creative and digital services to Indian and international businesses.

## What is implemented
- Search public web results by service, business niche and location (DuckDuckGo HTML search, no search API key).
- Show source links, snippets, heuristic fit scores and a possible service-specific opportunity.
- Draft a respectful first-contact message in a natural freelancer voice, with the user's portfolio.
- Save only leads the user explicitly chooses; temporary results are not persisted.
- Private password login and compact Neon PostgreSQL JSONB lead storage.

**Important:** Search results are genuine public search listings, but the snippets may be incomplete or stale. The score is a heuristic, not AI-verified intent. Manually open each source and confirm the business and opportunity before contacting it. No emails are guessed and no outreach is sent automatically.

## Deployment
The frontend is published through GitHub Pages using the repository Actions workflow. The API and database are separate cloud services; the Worker deployment requires Cloudflare and Neon configuration.

## One-time cloud setup
The source code is in GitHub. The live site still needs your own Cloudflare and Neon accounts/secrets; I cannot create accounts or handle your private passwords/database credentials for you.

### A. Neon database
1. Create a free project at Neon.
2. Open SQL Editor and run `database/schema.sql`.
3. Copy the PostgreSQL connection string. Keep it private.

### B. Cloudflare
1. Create a Cloudflare account and enable Workers & Pages.
2. Create an API token with permission to deploy Workers, and find your Cloudflare Account ID.
3. In GitHub repository Settings → Secrets and variables → Actions, add these **Repository secrets**:
   - `CLOUDFLARE_API_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID`
   - `DATABASE_URL` (Neon connection string)
   - `APP_PASSWORD` (choose your private app password)
   - `SESSION_SECRET` (a random secret at least 32 characters)
4. The workflow deploys the Worker named `ai-client-finder-api`. Its default workers.dev URL is based on your Cloudflare account subdomain. After first deploy, copy the Worker URL.

### C. Connect frontend to API
1. In GitHub repository Settings → Secrets and variables → Actions → Variables, add `VITE_API_BASE_URL` with the full Worker URL, e.g. `https://ai-client-finder-api.YOUR-SUBDOMAIN.workers.dev`.
2. In Settings → Pages, choose **GitHub Actions** as the source.
3. In Actions, run **Deploy AI Client Finder** (or push a new commit). The frontend will publish to:
   `https://apoorvmaurya01-cpu.github.io/ai-client-finder/`

The Worker CORS origin is set to `https://apoorvmaurya01-cpu.github.io`.

## Privacy and data minimisation
Only saved leads are persisted. Unsaved search results stay in request memory and are discarded. Do not store private personal contact data or unnecessary page copies.

## Local build
```bash
cd frontend
npm install
npm run build
```
