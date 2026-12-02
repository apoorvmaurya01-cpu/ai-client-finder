# AI Client Finder

A free, browser-only prospecting workspace hosted on GitHub Pages.

## What this version does
- Creates targeted Google searches from your service, market, location, niche and opportunity criteria.
- Lets you inspect genuine public results yourself and manually record verified businesses.
- Drafts a simple first-contact message using your service and portfolio.
- Saves selected leads in this browser and exports them as JSON.

## No paid API or account required
This version does not use OpenAI, a paid search API, Cloudflare, Neon, or a server password. It runs as a static website on GitHub Pages.

## Important limitations
- It opens targeted search pages; it does not automatically scrape or rank search results.
- Saved leads are stored in this browser only. Clearing browser site data can remove them. Use Export regularly to back them up.
- It does not sync leads between devices.
- Verify each business and opportunity before contacting it. No contact details are guessed and no messages are sent automatically.

## Website
https://apoorvmaurya01-cpu.github.io/ai-client-finder/

## Deploy
GitHub Actions builds `frontend` and publishes `frontend/dist` to GitHub Pages.
