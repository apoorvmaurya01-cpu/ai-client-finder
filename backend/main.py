import re
import time
from urllib.parse import urljoin, urlparse, parse_qs, unquote
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

APP_ORIGIN = "https://apoorvmaurya01-cpu.github.io"
app = FastAPI(title="Client Finder Research Engine", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[APP_ORIGIN, "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ApoorvClientResearch/1.0; +https://apoorvmaurya01-cpu.github.io/ai-client-finder/)",
    "Accept": "text/html,application/xhtml+xml",
}
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
SOCIAL_HOSTS = ("instagram.com", "facebook.com", "linkedin.com", "youtube.com", "tiktok.com")


class ResearchRequest(BaseModel):
    niche: str = Field(min_length=2, max_length=100)
    location: str = Field(default="United States", max_length=100)
    service: str = Field(default="Video Editing", max_length=60)
    quantity: int = Field(default=25, ge=5, le=50)


def get(url, timeout=12):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code == 200 and "text/html" in r.headers.get("content-type", ""):
            return r.text
    except requests.RequestException:
        pass
    return ""


def unwrap(url):
    p = urlparse(url)
    if "duckduckgo.com" in p.netloc:
        target = parse_qs(p.query).get("uddg", [""])[0]
        return unquote(target) if target else url
    return url


def search_web(query, limit=12):
    """
    Search ordinary public HTML result pages (not a paid/search API).
    Try more than one public search page because any one provider can
    rate-limit or change its markup.
    """
    q = requests.utils.quote(query)
    sources = [
        ("https://html.duckduckgo.com/html/?q=" + q, "ddg"),
        ("https://lite.duckduckgo.com/lite/?q=" + q, "ddg"),
        ("https://www.bing.com/search?q=" + q, "bing"),
    ]
    blocked = ("duckduckgo.com", "bing.com", "microsoft.com", "google.com",
               "wikipedia.org", "yelp.com", "yellowpages.com")
    for search_url, engine in sources:
        html = get(search_url, timeout=15)
        if not html:
            continue
        soup = BeautifulSoup(html, "html.parser")
        rows, seen_urls = [], set()

        if engine == "bing":
            anchors = soup.select("li.b_algo h2 a")
            for a in anchors:
                parent = a.find_parent("li", class_="b_algo")
                snippet_node = parent.select_one(".b_caption p") if parent else None
                raw_url = a.get("href", "")
                url = unwrap(raw_url)
                host = urlparse(url).netloc.lower()
                if not url.startswith(("http://", "https://")) or not host:
                    continue
                if any(x in host for x in blocked) or url in seen_urls:
                    continue
                seen_urls.add(url)
                rows.append({"name": a.get_text(" ", strip=True), "url": url,
                             "snippet": snippet_node.get_text(" ", strip=True) if snippet_node else ""})
                if len(rows) >= limit:
                    return rows
        else:
            items = soup.select(".result")
            if not items:
                items = soup.select("tr")
            for item in items:
                a = item.select_one(".result__a, a.result-link")
                if not a:
                    continue
                url = unwrap(a.get("href", ""))
                host = urlparse(url).netloc.lower()
                if not url.startswith(("http://", "https://")) or not host:
                    continue
                if any(x in host for x in blocked) or url in seen_urls:
                    continue
                seen_urls.add(url)
                snippet = item.select_one(".result__snippet, .result-snippet")
                rows.append({"name": a.get_text(" ", strip=True), "url": url,
                             "snippet": snippet.get_text(" ", strip=True) if snippet else ""})
                if len(rows) >= limit:
                    return rows
        if rows:
            return rows
    return []


def inspect_site(candidate, service):
    url = candidate["url"]
    html = get(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)[:25000]
    title = soup.title.get_text(" ", strip=True) if soup.title else candidate["name"]
    emails = set(EMAIL_RE.findall(html))
    for a in soup.select('a[href^="mailto:"]'):
        emails.add(a.get("href", "").split(":", 1)[-1].split("?")[0])
    socials = {}
    contact_urls = []
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"])
        host = urlparse(href).netloc.lower()
        if any(s in host for s in SOCIAL_HOSTS):
            socials.setdefault(next((s for s in SOCIAL_HOSTS if s in host), "social"), href)
        label = (a.get_text(" ", strip=True) + " " + a["href"]).lower()
        if any(k in label for k in ("contact", "about", "team", "get-in-touch")):
            if urlparse(href).netloc == urlparse(url).netloc:
                contact_urls.append(href)
    for contact in contact_urls[:2]:
        page = get(contact)
        if page:
            emails.update(EMAIL_RE.findall(page))
            for match in re.findall(r'href=["\']mailto:([^"\']+)', page, re.I):
                emails.add(match.split("?")[0])
    emails = sorted(e for e in emails if not any(x in e.lower() for x in ("example.com", "wix.com", "sentry.io")))

    lower = (title + " " + text + " " + candidate["snippet"]).lower()
    score = 35
    evidence = []
    if not emails:
        evidence.append("No public email was found on the pages checked.")
    else:
        score += 12
        evidence.append("A public email address is listed on the website.")
    if not socials:
        score += 10
        evidence.append("No linked social profile was found in the website navigation.")
    if any(k in lower for k in ("instagram", "reels", "youtube", "video")):
        score += 8
        evidence.append("The site references social or video content.")
    if any(k in lower for k in ("menu", "book now", "reservations", "order online", "shop")):
        score += 5
    if service == "Video Editing":
        if any(k in lower for k in ("instagram", "reels", "youtube", "video", "social")):
            score += 10
        opportunity = "Review the latest public social posts and assess whether consistent short-form video could improve product or service discovery."
    elif service == "Graphic Design":
        opportunity = "Review the public brand, menus and promotional graphics for consistency and clarity before proposing a specific design improvement."
        if any(k in lower for k in ("menu", "offers", "promotion", "brand")):
            score += 8
    elif service == "Web Development":
        opportunity = "Review the website on mobile and check navigation, speed and enquiry paths for a specific improvement."
        if not soup.select_one("meta[name='viewport']"):
            score += 12
            evidence.append("The website does not expose a mobile viewport meta tag.")
    else:
        opportunity = "Review the public customer journey and identify one evidence-based improvement relevant to the requested service."
    score = min(95, score)
    domain = urlparse(url).netloc.lower().removeprefix("www.")
    return {
        "name": title[:140] or candidate["name"],
        "website": url,
        "domain": domain,
        "email": emails[0] if emails else "",
        "all_emails": emails[:4],
        "socials": socials,
        "service": service,
        "score": score,
        "evidence": evidence,
        "opportunity": opportunity,
        "source_url": url,
        "snippet": candidate["snippet"],
    }


@app.get("/health")
def health():
    return {"ok": True, "engine": "public-web-research", "version": "1.0.0"}


@app.post("/research")
def research(body: ResearchRequest):
    service_terms = {
        "Video Editing": '"Instagram" OR "reels" OR "video"',
        "Graphic Design": '"menu" OR "branding" OR "promotions"',
        "Web Development": '"website" OR "official site"',
        "Social Media Management": '"Instagram" OR "Facebook" OR "social media"',
    }
    qualifier = service_terms.get(body.service, '"official website"')
    queries = [
        f'"{body.niche}" "{body.location}" {qualifier}',
        f'{body.niche} {body.location} official website contact',
        f'{body.niche} {body.location} business Instagram website',
    ]
    candidates, seen = [], set()
    for query in queries:
        for item in search_web(query, limit=body.quantity):
            host = urlparse(item["url"]).netloc.lower().removeprefix("www.")
            if host and host not in seen:
                seen.add(host)
                candidates.append(item)
        if len(candidates) >= body.quantity * 2:
            break
        time.sleep(1.0)
    if not candidates:
        raise HTTPException(status_code=503, detail="The public search page returned no results. Try again later or change the niche/location.")

    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(inspect_site, item, body.service) for item in candidates[:body.quantity * 2]]
        for future in as_completed(futures):
            try:
                lead = future.result()
                if lead:
                    results.append(lead)
            except Exception:
                continue
    results.sort(key=lambda x: (bool(x["email"]), x["score"]), reverse=True)
    return {
        "results": results[:body.quantity],
        "searched": len(candidates),
        "inspected": len(results),
        "notice": "Results are gathered from public pages. Email addresses and opportunity signals must be verified before outreach.",
    }
