# AI Client Finder — Cloud Starter

A browser-based freelance prospect CRM starter. This first scaffold includes:
- React + Vite dashboard
- Cloudflare Worker API
- Neon PostgreSQL storage using one compact JSONB document per saved lead
- Password-gated single-owner API (set secrets before deployment)
- Lead create/list/delete and JSON export
- No local application server required after deployment

**Important:** This is a starter build, not yet an automated lead-discovery engine. Real discovery requires a search provider/API integration and source-specific compliance checks. The UI does not invent leads.

## Architecture
- Frontend: React/Vite, deployable to GitHub Pages or Cloudflare Pages
- API: Cloudflare Worker
- Database: Neon PostgreSQL
- Source: GitHub

## 1. Create the database
Create a free Neon project, then run `database/schema.sql` in the Neon SQL editor.
Copy the connection string for the Worker secret `DATABASE_URL`.

## 2. Configure and deploy the API
Install Wrangler on a development machine only when preparing deployment:
```bash
cd worker
npm install
npx wrangler secret put DATABASE_URL
npx wrangler secret put APP_PASSWORD
npx wrangler secret put SESSION_SECRET
```
Use a long random value for `SESSION_SECRET` (at least 32 characters).
Set `ALLOWED_ORIGIN` in `worker/wrangler.toml` to your deployed frontend origin.
Then:
```bash
npx wrangler deploy
```
Copy the Worker URL.

## 3. Configure the frontend
Create `frontend/.env.production`:
```env
VITE_API_BASE_URL=https://YOUR-WORKER.workers.dev
```
For GitHub Pages, set the correct Vite `base` in `frontend/vite.config.js` to `/<repo-name>/`.
For Cloudflare Pages, use `/` as the base.

Build:
```bash
cd frontend
npm install
npm run build
```
Deploy `frontend/dist` to Cloudflare Pages, or publish it with GitHub Actions.

## 4. GitHub Pages deployment
- Push this repository to GitHub.
- In repository Settings → Pages, choose GitHub Actions.
- Add `VITE_API_BASE_URL` as a repository Actions variable.
- The included workflow builds and deploys the frontend.

## Data minimization
Only saved leads are persisted. Temporary search results should remain in memory and be discarded unless the user explicitly saves them. The database stores a compact JSONB payload plus indexed metadata (id, created_at, service, status). Do not store scraped page copies, passwords, private personal data, or unnecessary screenshots.

## Current MVP scope
Included: login, saved-lead list, manual lead entry, deletion, JSON export.
Next: search-provider integration, AI qualification/scoring, proposal generation, outreach tracking, CSV export, user-configurable service/location searches.

## Security notes
- Never put database credentials or AI/search API keys in frontend code.
- Set a unique strong `APP_PASSWORD` and `SESSION_SECRET`.
- Configure `ALLOWED_ORIGIN` to your exact deployed site origin.
- This starter is single-owner. Before supporting multiple users, add per-user accounts and ownership checks.
