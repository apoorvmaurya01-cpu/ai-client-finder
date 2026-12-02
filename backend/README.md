# Client Finder research engine

This is the application's own backend. It does not call OpenAI, paid AI services, Google Custom Search, or a third-party search API. It retrieves public HTML search pages and public business websites, then extracts visible contact details and applies transparent rule-based opportunity scoring.

## Deploy

Deploy this repository as a Render Blueprint using the root `render.yaml`. The service is configured for Render's free web-service tier. Free instances can sleep when idle and may take time to wake up. Public search pages may rate-limit or change their HTML; the engine does not bypass CAPTCHAs or access controls.

## Important

- Only publicly displayed business contact details are collected.
- No emails are sent automatically.
- Every result must be checked before contacting.
- Search results are not guaranteed complete or error-free.
- This is a deterministic research engine, not a generative AI model.
