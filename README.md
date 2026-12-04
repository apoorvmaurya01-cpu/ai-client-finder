# AI Client Finder

A browser-based freelancer prospecting workspace with a self-built public-web research backend.

## What it does

- Accepts one natural-language instruction such as: "Find 25 restaurants in the USA that need better Instagram reels and have a public contact email."
- Searches public HTML search pages and inspects official business websites.
- Extracts email addresses only when published on public website/contact pages.
- Detects linked social profiles and scores visible opportunity signals with transparent rules.
- Creates personalised first-contact email drafts.
- Saves selected prospects in the browser and exports them as JSON.

## Business-owner perspective and automation opportunity analysis

The Client Finder now has a deterministic owner-perspective reasoning layer. For each inspected business website it looks for public signals such as forms, booking language, quote requests, FAQs, ecommerce wording, public contact details and social links. It then recommends a relevant workflow automation, explains a possible owner problem, suggests the business value, creates a demo plan and gives a discovery question to validate the hypothesis.

Important: this is transparent rules-based reasoning, not a hosted generative AI model. It does not know the owner's private thoughts or internal processes. Every inferred problem is labeled as a hypothesis or unverified until confirmed with the owner. The system avoids claiming that a missing homepage form proves lost leads.

Worldwide automation briefs can search across multiple regional markets. Public search engines may still limit or vary results, and worldwide discovery is not exhaustive.

## No paid AI or search APIs

The backend does not use OpenAI, paid AI models, Google Custom Search, or third-party search APIs. It uses its own Python research code and public web pages. This is a deterministic rules-based engine, not a generative AI model. Public search engines can rate-limit or change their HTML, so results are not guaranteed complete.


## First sellable automation: Enquiry Follow-up

A free-first Google Apps Script product is available in [automation-products/enquiry-follow-up](automation-products/enquiry-follow-up/README.md). It includes a public enquiry form, Google Sheets CRM, owner email notifications, a private dashboard, follow-up tracking, Gmail reply drafts for human review, and optional daily summaries. It uses Google-native services rather than paid APIs. See its setup guide and limitations before deploying for a customer.

## Deploy the website

GitHub Pages is deployed automatically from `frontend/` when the frontend or deployment workflow changes:

https://apoorvmaurya01-cpu.github.io/ai-client-finder/

## Deploy the research backend (one-time)

1. Open https://render.com/ and sign in with GitHub.
2. Choose **New → Blueprint**.
3. Select the repository `apoorvmaurya01-cpu/ai-client-finder`.
4. Render reads the root `render.yaml` and creates the Python web service.
5. Wait for the service to become **Live**. Its default address is based on the service name: `https://apoorv-client-finder-engine.onrender.com`.

The frontend is configured to call that address. If Render assigns a different service URL, set the frontend build variable `VITE_RESEARCH_BACKEND` to the actual URL in the GitHub Pages workflow and redeploy.

Render's free web service can sleep when idle and take a little time to wake up. The service does not require your PC to stay on.

## Limitations and responsible use

- Search results and emails must be verified before outreach.
- The engine does not bypass CAPTCHAs, logins, robots restrictions, or anti-bot controls.
- It does not send emails automatically.
- Public pages may omit contact details or block automated requests.
- Saved leads are stored in the current browser; export backups regularly.
