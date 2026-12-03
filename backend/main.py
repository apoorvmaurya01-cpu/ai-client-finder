import re
import base64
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
    params = parse_qs(p.query)
    if "duckduckgo.com" in p.netloc:
        target = params.get("uddg", [""])[0]
        return unquote(target) if target else url
    if p.netloc.endswith("google.com") and p.path == "/url":
        target = params.get("q", params.get("url", [""]))[0]
        return unquote(target) if target else url
    if p.netloc.endswith("search.yahoo.com") and p.path.startswith("/r/"):
        target = params.get("u", [""])[0]
        if target.startswith("http"):
            return unquote(target)
    # Bing wraps organic destinations in /ck/a?u=a1<base64-url>.
    if p.netloc.endswith("bing.com") and p.path.startswith("/ck/a"):
        wrapped = params.get("u", [""])[0]
        if wrapped.startswith("a1"):
            encoded = wrapped[2:]
            try:
                encoded += "=" * (-len(encoded) % 4)
                decoded = base64.urlsafe_b64decode(encoded).decode("utf-8", "ignore")
                if decoded.startswith(("http://", "https://")):
                    return decoded
            except Exception:
                pass
        for key in ("url", "r"):
            target = params.get(key, [""])[0]
            if target.startswith(("http://", "https://")):
                return unquote(target)
    return url


def search_web(query, limit=12):
    """
    Best-effort search of public HTML pages only. No search API, API key,
    paid proxy, or browser automation is used.
    """
    q = requests.utils.quote(query)
    sources = [
        ("https://www.google.com/search?q=" + q + "&num=20", "google"),
        ("https://www.bing.com/search?q=" + q, "bing"),
        ("https://search.yahoo.com/search?p=" + q, "yahoo"),
        ("https://www.mojeek.com/search?q=" + q, "mojeek"),
        ("https://html.duckduckgo.com/html/?q=" + q, "ddg"),
        ("https://lite.duckduckgo.com/lite/?q=" + q, "ddg"),
    ]
    blocked = ("duckduckgo.com", "bing.com", "microsoft.com", "google.com",
               "yahoo.com", "mojeek.com", "wikipedia.org", "yelp.com",
               "yellowpages.com", "tripadvisor.com", "opentable.com",
               "restaurantji.com", "hungryhuy.com", "ubereats.com",
               "doordash.com", "grubhub.com", "mapquest.com",
               "foursquare.com", "facebook.com", "instagram.com")
    for search_url, engine in sources:
        try:
            response = requests.get(
                search_url,
                headers={
                    **HEADERS,
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Referer": search_url.split("/", 3)[0] + "//" + search_url.split("/", 3)[2] + "/",
                },
                timeout=15,
            )
            if response.status_code != 200 or "html" not in response.headers.get("content-type", "").lower():
                print(f"SEARCH {engine}: HTTP {response.status_code}, type={response.headers.get('content-type','')}")
                continue
            html = response.text
        except requests.RequestException as exc:
            print(f"SEARCH {engine}: {type(exc).__name__}: {exc}")
            continue

        soup = BeautifulSoup(html, "html.parser")
        rows, seen_urls = [], set()
        selectors = {
            "google": ["div.MjjYud a[href]", "a[jsname][href]"],
            "bing": ["li.b_algo h2 a[href]"],
            "yahoo": ["div.algo a[href]", "h3 a[href]"],
            "mojeek": ["ul.results-standard li a.ob[href]", "a.ob[href]"],
            "ddg": [".result a.result__a[href]", "a.result-link[href]"],
        }
        anchors = []
        for selector in selectors[engine]:
            anchors.extend(soup.select(selector))
        # Last-resort extraction: keep only external links that look like
        # result links; this handles harmless search-page markup changes.
        if not anchors:
            anchors = soup.select("a[href]")
        for a in anchors:
            url = unwrap(a.get("href", ""))
            parsed = urlparse(url)
            host = parsed.netloc.lower().removeprefix("www.")
            if not url.startswith(("http://", "https://")) or not host:
                continue
            if any(x in host for x in blocked) or url in seen_urls:
                continue
            title = a.get_text(" ", strip=True)
            if len(title) < 3:
                continue
            # Avoid links to search controls, privacy pages, and generic menus.
            if any(x in (parsed.path + " " + title).lower() for x in
                   ("/preferences", "/settings", "/privacy", "/help", "sign in")):
                continue
            seen_urls.add(url)
            parent = a.find_parent(["li", "div", "article", "tr"]) or a.parent
            snippet_node = parent.select_one("p, .result__snippet, .b_caption") if parent else None
            rows.append({
                "name": title[:220],
                "url": url,
                "snippet": snippet_node.get_text(" ", strip=True)[:500] if snippet_node else "",
            })
            if len(rows) >= limit:
                print(f"SEARCH {engine}: {len(rows)} results")
                return rows
        print(f"SEARCH {engine}: HTTP 200 but parsed {len(rows)} candidate links; bytes={len(html)}")
        if rows:
            return rows
        if any(token in html.lower() for token in ("captcha", "unusual traffic", "verify you are human", "robot check")):
            print(f"SEARCH {engine}: anti-bot challenge detected")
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


@app.get("/diagnostics/search")
def diagnostics_search(q: str = "restaurants United States Instagram reels", limit: int = 5):
    """Show exactly what each public HTML search source returns from Render."""
    q = q[:240]
    encoded = requests.utils.quote(q)
    sources = [
        ("google", "https://www.google.com/search?q=" + encoded + "&num=10"),
        ("bing", "https://www.bing.com/search?q=" + encoded),
        ("yahoo", "https://search.yahoo.com/search?p=" + encoded),
        ("mojeek", "https://www.mojeek.com/search?q=" + encoded),
        ("duckduckgo", "https://html.duckduckgo.com/html/?q=" + encoded),
        ("duckduckgo_lite", "https://lite.duckduckgo.com/lite/?q=" + encoded),
    ]
    checks = []
    for name, url in sources:
        item = {"source": name, "http_status": None, "content_type": "",
                "bytes": 0, "page_title": "", "candidate_links": 0,
                "challenge": False, "error": ""}
        try:
            response = requests.get(
                url,
                headers={
                    **HEADERS,
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                },
                timeout=12,
            )
            item["http_status"] = response.status_code
            item["content_type"] = response.headers.get("content-type", "")
            item["bytes"] = len(response.content)
            soup = BeautifulSoup(response.text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else ""
            item["page_title"] = title[:140]
            text_sample = response.text[:150000].lower()
            item["challenge"] = any(x in text_sample for x in (
                "captcha", "unusual traffic", "verify you are human",
                "robot check", "automated requests", "access denied"
            ))
            item["candidate_links"] = len([
                a for a in soup.select("a[href]")
                if (a.get("href", "").startswith("http")
                    and urlparse(a.get("href", "")).netloc)
            ])
        except requests.RequestException as exc:
            item["error"] = f"{type(exc).__name__}: {str(exc)[:220]}"
        checks.append(item)
    found = search_web(q, limit=max(1, min(limit, 10)))
    return {
        "ok": bool(found),
        "query": q,
        "count": len(found),
        "results": found,
        "provider_checks": checks,
        "note": "Diagnostics use public HTML pages only; no paid search API."
    }

@app.post("/research")
def research(body: ResearchRequest):
    service_terms = {
        "Video Editing": "official website video content Instagram reels YouTube",
        "Graphic Design": "official website branding visual identity promotional design",
        "Web Development": "official website contact about",
        "Social Media Management": "official website social media content",
        "SEO": "official website local search business",
    }
    base = f"{body.niche} {body.location}"
    queries = [
        f"{base} official website contact",
        f"{base} business website about us",
        f"{base} {service_terms.get(body.service, 'official business website')}",
        f"{base} independent business website contact",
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
