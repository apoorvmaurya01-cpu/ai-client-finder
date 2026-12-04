import os
import re
import base64
import xml.etree.ElementTree as ET
import time
from urllib.parse import urljoin, urlparse, parse_qs, unquote
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from problem_engine import diagnose_business

APP_ORIGIN = "https://apoorvmaurya01-cpu.github.io"
app = FastAPI(title="Client Finder Research Engine", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[APP_ORIGIN, "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
VALID_EMAIL_TLDS = {
    "com", "net", "org", "edu", "gov", "mil", "int", "io", "co", "biz",
    "info", "us", "uk", "ca", "au", "in", "de", "fr", "jp", "me", "tv",
    "nz", "za", "sg", "ph", "my", "br", "mx", "es", "it", "nl", "se",
    "no", "dk", "fi", "ch", "at", "be", "pl", "ru", "ua", "kr", "cn",
    "hk", "tw", "ae", "sa", "il", "ie", "pt", "gr", "tr", "th", "id",
    "vn", "ar", "cl", "pe", "pro", "xyz", "ai", "app", "shop", "store",
    "online", "site", "studio", "design", "agency", "restaurant", "cafe",
    "food", "bar", "travel", "photography", "media", "marketing", "digital",
    "tech", "law", "health", "solutions", "group", "services", "company",
    "global", "world",
}
NON_CLIENT_MAILBOXES = {
    "jobs", "careers", "hr", "recruiting", "recruitment", "support",
    "privacy", "legal", "abuse", "security", "postmaster", "webmaster",
    "press", "media", "editorial", "newsletter",
    "noreply", "no-reply", "donotreply",
}


def is_valid_business_email(email):
    value = email.strip().lower()
    if not EMAIL_RE.fullmatch(value):
        return False
    local, domain = value.rsplit("@", 1)
    tld = domain.rsplit(".", 1)[-1]
    if tld not in VALID_EMAIL_TLDS or local in NON_CLIENT_MAILBOXES or local.startswith("ufe0e"):
        return False
    if any(term in value for term in (
        "example.com", "example@", "mysite.com", "test@", "sample@",
        "yourname@", "yourdomain", "wix.com", "wixpress.com", "sentry",
        "domain.com", "email.com",
    )):
        return False
    return True
SOCIAL_HOSTS = ("instagram.com", "facebook.com", "linkedin.com", "youtube.com", "tiktok.com")


class ResearchRequest(BaseModel):
    niche: str = Field(min_length=2, max_length=100)
    location: str = Field(default="United States", max_length=100)
    service: str = Field(default="Video Editing", max_length=60)
    quantity: int = Field(default=25, ge=5, le=50)


def get(url, timeout=5):
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code == 200 and "html" in r.headers.get("content-type", "").lower():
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


def search_market_for_location(location):
    value = (location or "").strip().lower()
    if any(term in value for term in ("india", "mumbai", "delhi", "bengaluru", "bangalore", "lucknow", "hyderabad", "pune", "chennai")):
        return "IN"
    if any(term in value for term in ("united kingdom", "london", "manchester", "england", "scotland", "wales")) or value == "uk":
        return "GB"
    if any(term in value for term in ("canada", "toronto", "vancouver", "montreal")):
        return "CA"
    if any(term in value for term in ("australia", "sydney", "melbourne", "brisbane", "perth")):
        return "AU"
    if "singapore" in value:
        return "SG"
    if any(term in value for term in ("united arab emirates", "uae", "dubai", "abu dhabi")):
        return "AE"
    if any(term in value for term in ("new zealand", "auckland", "wellington")):
        return "NZ"
    if any(term in value for term in ("germany", "berlin", "munich", "hamburg")):
        return "DE"
    if any(term in value for term in ("france", "paris", "lyon", "marseille")):
        return "FR"
    if any(term in value for term in ("japan", "tokyo", "osaka", "kyoto")):
        return "JP"
    if any(term in value for term in ("united states", "usa", "new york", "nyc", "seattle", "los angeles", "chicago", "austin", "miami")) or value in ("us", "usa"):
        return "US"
    return "US"


def search_web(query, limit=12, market="US", niche=""):
    """
    Bounded public-HTML search. Providers that are currently rate-limiting or
    timing out are not retried in a long fallback chain. No API keys or paid
    search services are used.
    """
    q = requests.utils.quote(query)
    market = (market or "US").upper()
    market_suffix = "&cc=" + market + "&mkt=en-" + market + "&setlang=en"
    blocked = (
        "duckduckgo.com", "bing.com", "microsoft.com", "google.com",
        "yahoo.com", "mojeek.com", "qwant.com", "qwantjunior.com", "ecosia.org",
        "marginalia.nu", "marginalia-search.com", "ip2location.com", "welcometothejungle.com",
        "github.com", "creativecommons.org", "wikipedia.org", "startpage.com", "swisscows.com", "marginalia.nu", "ask.com", "aol.com", "eater.com", "resy.com", "the50.com", "yelp.com",
        "yellowpages.com", "tripadvisor.com", "opentable.com",
        "restaurantji.com", "hungryhuy.com", "ubereats.com",
        "doordash.com", "grubhub.com", "mapquest.com",
        "foursquare.com", "facebook.com", "instagram.com",
        "chamberofcommerce.com", "manta.com", "bbb.org",
        "zomato.com", "justdial.com", "sulekha.com",
        "merchantcircle.com", "superpages.com",
    )
    requested_limit = max(1, int(limit))
    provider_limit = min(max(requested_limit * 2, 12), 30)
    aggregate_limit = min(max(requested_limit * 3, requested_limit), 36)
    directory_title_terms = (
        "best restaurants", "best dentists", "best gyms", "top 10",
        "near me", "directory", "business listings", "list of",
        "restaurant bookings", "worlds best restaurants", "world's best restaurants", "world's 50 best restaurants",
    )

    sources = [
        # Free public search pages only; unavailable providers fail quickly.
        ("bing_rss", "https://www.bing.com/search?format=rss&q=" + q + market_suffix),
        ("bing", "https://www.bing.com/search?q=" + q + market_suffix),
        ("brave", "https://search.brave.com/search?q=" + q),
        ("qwant", "https://www.qwant.com/?q=" + q + "&t=web&locale=en_" + market),
        ("startpage", "https://www.startpage.com/sp/search?query=" + q + "&language=english"),
        ("swisscows", "https://swisscows.com/en/web?query=" + q + "&region=" + market.lower()),
        ("marginalia", "https://search.marginalia.nu/search?query=" + q),
    ]

    def collect(source):
        engine, search_url = source
        found = []
        try:
            response = requests.get(
                search_url,
                headers={
                    **HEADERS,
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "application/rss+xml,application/xml,text/html,application/xhtml+xml,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                },
                timeout=(2.5, 4),
            )
            ctype = response.headers.get("content-type", "").lower()
            if response.status_code != 200:
                print(f"SEARCH {engine}: HTTP {response.status_code}, type={ctype}")
                return found

            # Bing may return RSS/XML for the same search endpoint. Parse it
            # as a first-class result format rather than discarding valid leads.
            if "xml" in ctype or "rss" in ctype or response.text.lstrip().startswith(("<?xml", "<rss", "<feed")):
                try:
                    root = ET.fromstring(response.text)
                    for result in root.findall(".//item"):
                        title = (result.findtext("title") or "").strip()
                        raw_url = (result.findtext("link") or "").strip()
                        description = BeautifulSoup(
                            result.findtext("description") or "", "html.parser"
                        ).get_text(" ", strip=True)
                        target = unwrap(raw_url)
                        parsed = urlparse(target)
                        host = parsed.netloc.lower().removeprefix("www.")
                        if parsed.scheme not in ("http", "https") or not host or len(title) < 3:
                            continue
                        is_directory_host = any(host == item or host.endswith("." + item) for item in DISCOVERY_DIRECTORY_HOSTS)
                        if any(term in title.lower() for term in directory_title_terms) and not is_directory_host:
                            continue
                        if niche and not niche_evidence(niche, title + " " + description)[0] and not is_directory_host:
                            continue
                        if host == parsed_url_host(search_url) or (any(x in host for x in blocked) and not is_directory_host):
                            continue
                        if not any(x["url"] == target for x in found):
                            found.append({
                                "name": title[:220],
                                "url": target,
                                "snippet": description[:500],
                            })
                        if len(found) >= provider_limit:
                            break
                    print(f"SEARCH {engine}: RSS/XML, usable candidates={len(found)}")
                    return found
                except ET.ParseError as exc:
                    print(f"SEARCH {engine}: invalid RSS/XML: {str(exc)[:180]}")
                    return found

            if "html" not in ctype:
                print(f"SEARCH {engine}: unsupported content type={ctype}")
                return found
            soup = BeautifulSoup(response.text, "html.parser")
            # Search-engine markup changes frequently; inspect all anchors and
            # keep only external-looking, non-directory destinations.
            for anchor in soup.select("a[href]"):
                target = unwrap(anchor.get("href", "").strip())
                parsed = urlparse(target)
                host = parsed.netloc.lower().removeprefix("www.")
                title = anchor.get_text(" ", strip=True)
                if parsed.scheme not in ("http", "https") or not host or len(title) < 3:
                    continue
                if host == parsed_url_host(search_url):
                    continue
                if any(x in host for x in blocked):
                    continue
                is_directory_host = any(host == item or host.endswith("." + item) for item in DISCOVERY_DIRECTORY_HOSTS)
                if any(term in title.lower() for term in directory_title_terms) and not is_directory_host:
                    continue
                if any(x in (parsed.path + " " + title).lower() for x in
                       ("/preferences", "/settings", "/privacy", "/help", "sign in", "learn more")):
                    continue
                if any(x in host for x in blocked) and not is_directory_host:
                    continue
                parent = anchor.find_parent(["li", "div", "article", "tr"]) or anchor.parent
                snippet_node = parent.select_one("p, .result__snippet, .b_caption") if parent else None
                snippet = snippet_node.get_text(" ", strip=True)[:500] if snippet_node else ""
                if niche and not niche_evidence(niche, title + " " + snippet)[0] and not is_directory_host:
                    continue
                found.append({
                    "name": title[:220],
                    "url": target,
                    "snippet": snippet,
                })
                if len(found) >= provider_limit:
                    break
            print(f"SEARCH {engine}: HTTP 200, usable candidates={len(found)}")
        except requests.RequestException as exc:
            print(f"SEARCH {engine}: {type(exc).__name__}: {str(exc)[:180]}")
        return found

    # Run the two currently plausible providers concurrently so one slow
    # provider cannot consume the whole request budget.
    collected, seen_hosts = [], set()
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        futures = [pool.submit(collect, source) for source in sources]
        for future in as_completed(futures):
            for item in future.result():
                host = urlparse(item["url"]).netloc.lower().removeprefix("www.")
                if host and host not in seen_hosts:
                    seen_hosts.add(host)
                    collected.append(item)
                if len(collected) >= aggregate_limit:
                    return collected[:aggregate_limit]
    return collected[:aggregate_limit]


def parsed_url_host(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


DISCOVERY_DIRECTORY_HOSTS = (
    "yelp.com", "tripadvisor.com", "opentable.com", "eater.com", "resy.com",
    "the50.com", "restaurantji.com", "hungryhuy.com", "yellowpages.com",
    "zomato.com", "justdial.com", "sulekha.com", "foursquare.com",
    "mapquest.com", "doordash.com", "ubereats.com", "grubhub.com",
    "manta.com", "bbb.org", "merchantcircle.com", "superpages.com",
    "chamberofcommerce.com", "nytimes.com", "seattletimes.com",
    "latimes.com", "sfchronicle.com", "washingtonpost.com",
    "webmd.com", "zocdoc.com", "healthgrades.com", "opencare.com",
    "vitals.com", "doctor.com", "carecredit.com", "practo.com", "lybrate.com",
    "clinicspots.com", "expatfocus.com", "premiumsites.org", "searchdomainhere.com",
    "infatuation.com", "grubstreet.com", "timeout.com", "thrillist.com",
)
SOCIAL_OR_SEARCH_HOSTS = (
    "facebook.com", "instagram.com", "linkedin.com", "youtube.com",
    "tiktok.com", "twitter.com", "x.com", "apps.apple.com", "play.google.com",
    "punchdrink.com", "thrillist.com", "safegraph.com", "marginalia.nu", "marginalia-search.com", "qwantjunior.com", "google.com", "bing.com", "microsoft.com",
    "duckduckgo.com", "search.brave.com", "qwant.com", "ecosia.org",
    "startpage.com", "swisscows.com", "mojeek.com", "yahoo.com",
)


def candidate_matches_niche(niche, candidate):
    searchable = " ".join((
        candidate.get("name", ""),
        candidate.get("snippet", ""),
        candidate.get("url", ""),
    )).lower()
    matches, _ = niche_evidence(niche, searchable)
    return matches


def is_directory_candidate(candidate):
    host = parsed_url_host(candidate.get("url", ""))
    title = candidate.get("name", "").lower()
    return (
        any(host == item or host.endswith("." + item) for item in DISCOVERY_DIRECTORY_HOSTS)
        or any(term in title for term in (
            "best restaurants", "best dentists", "best gyms", "top 10",
            "near me", "directory", "business listings", "list of",
            "world's best restaurants", "world's 50 best restaurants",
        ))
    )


def expand_directory_page(candidate, niche, limit=12):
    """Turn public directory/article pages into official business-site candidates."""
    html = get(candidate["url"], timeout=3.5)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    source_host = parsed_url_host(candidate["url"])
    found, seen = [], set()
    generic_labels = {
        "website", "official website", "visit website", "view website",
        "menu", "book now", "directions", "read more", "learn more",
        "more info", "visit site", "official site",
    }
    for anchor in soup.select("a[href]"):
        target = unwrap(urljoin(candidate["url"], anchor.get("href", "").strip()))
        parsed = urlparse(target)
        host = parsed.netloc.lower().removeprefix("www.")
        if parsed.scheme not in ("http", "https") or not host or host == source_host:
            continue
        if any(host == item or host.endswith("." + item) for item in DISCOVERY_DIRECTORY_HOSTS):
            continue
        if any(host == item or host.endswith("." + item) for item in SOCIAL_OR_SEARCH_HOSTS):
            continue
        if any(item in host for item in ("doubleclick", "googleadservices", "taboola", "outbrain")):
            continue
        parent = anchor.find_parent(["article", "li", "section", "div"]) or anchor.parent
        heading = parent.select_one("h1, h2, h3, h4") if parent else None
        if not heading:
            for ancestor in anchor.parents:
                if getattr(ancestor, "name", None) not in ("article", "li", "section", "div"):
                    continue
                if len(ancestor.select("a[href]")) > 8:
                    continue
                possible = ancestor.select_one("h1, h2, h3, h4")
                if possible:
                    parent, heading = ancestor, possible
                    break
        label = anchor.get_text(" ", strip=True).lower()
        name = heading.get_text(" ", strip=True) if heading else anchor.get_text(" ", strip=True)
        generic_link = (
            label in generic_labels or "visit website" in label
            or "external link" in label or "get our app" in label
            or "book a table" in label or "app icon" in label
        )
        if len(name) < 3 or (not heading and generic_link):
            continue
        if host in seen:
            continue
        seen.add(host)
        snippet = parent.get_text(" ", strip=True)[:500] if parent else ""
        found.append({"name": name[:220], "url": target, "snippet": snippet})
        if len(found) >= limit:
            break
    return found

NICHE_SYNONYMS = {
    "restaurant": ("restaurant", "cafe", "café", "bistro", "eatery", "diner", "grill", "kitchen", "dining", "pizzeria", "pizza", "takeaway", "food delivery", "trattoria"),
    "dentist": ("dentist", "dental", "dentistry", "orthodont"),
    "gym": ("gym", "fitness", "health club", "crossfit", "pilates"),
    "hotel": ("hotel", "motel", "resort", "lodging", "inn"),
    "salon": ("salon", "hair", "barber", "beauty"),
    "law firm": ("law firm", "attorney", "lawyer", "legal"),
    "real estate": ("real estate", "realtor", "property", "estate agent"),
    "photographer": ("photographer", "photography", "photo studio"),
    "plumber": ("plumber", "plumbing"),
    "agency": ("agency", "marketing agency", "creative agency"),
}
DIRECTORY_TERMS = (
    "directory", "business listings", "top 10", "best restaurants",
    "best dentists", "best gyms", "near me", "tripadvisor", "opentable",
    "yelp", "yellow pages", "restaurantji", "mapquest", "foursquare",
    "doordash", "ubereats", "grubhub",
)
GENERIC_WORDS = {
    "the", "and", "for", "with", "near", "best", "top", "local", "business",
    "businesses", "company", "companies", "official", "website", "websites",
    "in", "of", "a", "an", "to", "that", "who",
}


def niche_evidence(niche, content):
    lower = content.lower()
    key = niche.lower().strip()
    if key in ("businesses", "any business", "all businesses", "companies", "service providers", "local businesses"):
        broad_hits = [term for term in ("contact", "enquiry", "inquiry", "services", "products", "about us", "book", "quote", "shop", "company") if term in lower]
        return bool(broad_hits), broad_hits[:4]
    for group, terms in NICHE_SYNONYMS.items():
        if group in key or any(term in key for term in terms[:2]):
            hits = [term for term in terms if term in lower]
            return bool(hits), hits[:4]
    tokens = [x for x in re.findall(r"[a-z0-9]+", key) if x not in GENERIC_WORDS and len(x) > 2]
    if not tokens:
        return True, []
    hits = [token for token in tokens if token in lower]
    return bool(hits), hits[:4]


COUNTRY_LOCATION_HINTS = {
    "united states": (
        "united states", "usa", "seattle", "new york", "nyc", "los angeles",
        "chicago", "austin", "miami", "san francisco", "boston", "atlanta",
        "dallas", "houston", "portland", "denver", "nashville", "san diego",
        "phoenix", "orlando", "philadelphia", "detroit", "minneapolis",
        "tampa", "charlotte", "new orleans", "cleveland", "columbus",
        "pittsburgh", "indianapolis", "baltimore", "salt lake city",
        "san antonio", "sacramento", "san jose", "california", "texas",
        "florida", "washington", "illinois", "massachusetts", "georgia",
        "colorado", "oregon", "arizona", "new jersey", "north carolina",
        "south carolina", "virginia", "ohio", "michigan", "nevada",
    ),
    "usa": (
        "united states", "usa", "seattle", "new york", "nyc", "los angeles",
        "chicago", "austin", "miami", "san francisco", "boston", "atlanta",
        "dallas", "houston", "portland", "denver", "nashville", "san diego",
        "phoenix", "orlando", "philadelphia", "california", "texas", "florida",
    ),
    "india": (
        "india", "delhi", "new delhi", "mumbai", "bombay", "bengaluru",
        "bangalore", "hyderabad", "pune", "chennai", "madras", "lucknow",
        "kolkata", "calcutta", "ahmedabad", "jaipur", "surat", "indore",
        "bhopal", "nagpur", "kochi", "coimbatore", "chandigarh", "noida",
        "gurgaon", "gurugram", "mysuru", "mysore", "mangalore", "patna",
        "ranchi", "dehradun", "uttar pradesh", "maharashtra", "karnataka",
        "telangana", "tamil nadu", "west bengal", "rajasthan", "gujarat",
    ),
    "united kingdom": (
        "united kingdom", "uk", "england", "scotland", "wales",
        "northern ireland", "london", "manchester", "birmingham", "liverpool",
        "leeds", "bristol", "glasgow", "edinburgh", "cardiff", "belfast",
        "sheffield", "nottingham", "leicester", "oxford", "cambridge",
        "newcastle", "brighton",
    ),
    "uk": (
        "united kingdom", "uk", "england", "scotland", "wales",
        "london", "manchester", "birmingham", "liverpool", "leeds",
        "bristol", "glasgow", "edinburgh", "cardiff", "belfast",
    ),
    "canada": (
        "canada", "toronto", "vancouver", "montreal", "calgary", "ottawa",
        "edmonton", "winnipeg", "quebec city", "halifax", "victoria",
    ),
    "australia": (
        "australia", "sydney", "melbourne", "brisbane", "perth", "adelaide",
        "canberra", "gold coast", "hobart",
    ),
}
CITY_LOCATION_ALIASES = {
    "new york city": ("new york city", "new york", "nyc"),
    "new york": ("new york", "nyc"),
    "los angeles": ("los angeles",),
    "bengaluru": ("bengaluru", "bangalore"),
    "bangalore": ("bangalore", "bengaluru"),
    "mumbai": ("mumbai", "bombay"),
    "kolkata": ("kolkata", "calcutta"),
    "chennai": ("chennai", "madras"),
    "gurgaon": ("gurgaon", "gurugram"),
    "gurugram": ("gurugram", "gurgaon"),
    "delhi ncr": ("delhi", "new delhi", "noida", "gurgaon", "gurugram"),
}


def location_evidence(location, text, url=""):
    raw = (location or "").strip().lower()
    if not raw or raw in ("anywhere", "worldwide", "global", "any location"):
        return True, ["No location restriction"]
    normalized = raw.replace("united states of america", "united states")
    if normalized in COUNTRY_LOCATION_HINTS:
        terms = COUNTRY_LOCATION_HINTS[normalized]
    else:
        primary = normalized.split(",")[0].strip()
        terms = CITY_LOCATION_ALIASES.get(primary, (primary,))
    hits = [
        term for term in terms
        if term and re.search(r"\b" + re.escape(term) + r"\b", text, re.I)
    ]
    host = urlparse(url).netloc.lower()
    country_tlds = {
        "india": (".in", ".co.in"),
        "united states": (".us",),
        "usa": (".us",),
        "united kingdom": (".uk", ".co.uk"),
        "uk": (".uk", ".co.uk"),
        "canada": (".ca",),
        "australia": (".au", ".com.au"),
    }
    if not hits and normalized in country_tlds and host.endswith(country_tlds[normalized]):
        hits.append(normalized + " country-code domain")
    return bool(hits), hits


def owner_perspective_analysis(niche, lower, soup, emails, contact_urls, socials):
    """Deterministic, evidence-led owner-perspective analysis; hypotheses are not facts."""
    has_form = bool(soup.find_all("form"))
    booking_terms = ("book appointment", "book a consultation", "schedule", "appointment", "reservation", "book now")
    booking_signal = any(term in lower for term in booking_terms)
    booking_links = []
    for anchor in soup.find_all("a", href=True):
        label = (anchor.get_text(" ", strip=True) + " " + anchor.get("href", "")).lower()
        if any(term in label for term in ("book", "booking", "appointment", "reserve", "schedule")):
            booking_links.append(anchor.get("href", "")[:240])
    faq_signal = any(term in lower for term in ("frequently asked", "faq", "common questions", "help center"))
    quote_signal = any(term in lower for term in ("request a quote", "get a quote", "free estimate", "pricing enquiry"))
    commerce_signal = any(term in lower for term in ("add to cart", "shopping cart", "checkout", "shop now", "product details"))
    niche_text = (niche + " " + lower[:12000]).lower()
    appointment_business = any(term in niche_text for term in ("clinic", "dentist", "doctor", "salon", "spa", "therap", "consult", "fitness", "gym", "tutor", "coaching", "lawyer", "real estate", "realtor", "hotel"))
    signals = []
    if has_form: signals.append({"signal":"A form is present on the checked homepage.","type":"positive"})
    else: signals.append({"signal":"No HTML form was detected on the checked homepage; a separate contact or booking page may still exist.","type":"gap"})
    if emails: signals.append({"signal":"A public email address is published on the checked site.","type":"positive"})
    if booking_signal or booking_links: signals.append({"signal":"Booking or appointment language/links are visible.","type":"positive"})
    if faq_signal: signals.append({"signal":"FAQ or help content is visible on the checked page.","type":"positive"})
    if quote_signal: signals.append({"signal":"The site mentions quote or estimate requests.","type":"positive"})
    if commerce_signal: signals.append({"signal":"Ecommerce or checkout language is visible.","type":"positive"})
    if socials: signals.append({"signal":"The site links to public social profiles.","type":"positive"})
    if appointment_business and not booking_signal and not booking_links:
        product = "Appointment and reminder workflow"
        problem = "Prospective customers may need to contact the business and wait for a response before arranging an appointment."
        thought = "If enquiries arrive while staff are busy, how many potential bookings wait for a reply or are never confirmed?"
        solution = "An appointment request form, calendar-based booking process, confirmation message and reminder workflow."
        value = "Reduce manual back-and-forth and make appointment requests easier to track; measure conversion impact with the business."
        demo = "Show a test appointment request moving from new enquiry to confirmed booking, with a reminder prepared."
        verify = "Check the contact/booking pages and ask whether appointments are handled manually before pitching this gap."
        fit = 18; confidence = "Hypothesis — homepage only"
    elif commerce_signal:
        product = "Order enquiry and customer support workflow"
        problem = "Customers may ask repeated questions about products, delivery or order status."
        thought = "How much time does the team spend answering the same product and order questions?"
        solution = "A structured support intake form that categorizes questions, routes them to the right person and tracks resolution."
        value = "Reduce repeated manual sorting and make unanswered customer questions visible."
        demo = "Submit sample delivery, product and order questions and show them categorized in a support queue."
        verify = "Check whether the store already has a helpdesk or order-status portal; do not pitch a duplicate system."
        fit = 17; confidence = "Hypothesis — public ecommerce signals"
    elif quote_signal or appointment_business or not has_form:
        product = "Enquiry capture and follow-up CRM"
        problem = "Website visitors may enquire by email or phone, leaving follow-up dependent on someone remembering to log and respond."
        thought = "Can the team see who owns each new enquiry and when it needs a follow-up?"
        solution = "A lightweight enquiry form, shared lead sheet, instant owner notification, status tracking and follow-up reminders."
        value = "Make enquiries visible, reduce forgotten follow-ups and give the owner a simple view of open opportunities."
        demo = "Submit a sample enquiry, show it in a lead dashboard, then create a follow-up reminder and reply draft."
        verify = "Ask how website and social enquiries are recorded, who replies, and how follow-ups are tracked."
        fit = 16 if not has_form else 12; confidence = "Hypothesis — checked homepage signals"
    elif faq_signal:
        product = "FAQ triage and human handoff workflow"
        problem = "Repeated questions may require staff to locate the same information and reply individually."
        thought = "Which common questions consume staff time, and which should be answered from an approved FAQ versus escalated?"
        solution = "An approved-answer library with a structured enquiry form and human handoff for uncertain questions."
        value = "Reduce repeated lookup work while keeping a person in control of answers."
        demo = "Demonstrate three approved FAQ responses and one question routed to a human."
        verify = "Ask for the top five repeated questions and confirm whether an existing helpdesk handles them."
        fit = 14; confidence = "Hypothesis — FAQ content detected"
    else:
        product = "Enquiry capture and follow-up CRM"
        problem = "The public website does not reveal how incoming enquiries are assigned or followed up."
        thought = "Do enquiries from website and social channels land in one place, and can the team see which still need a reply?"
        solution = "A small enquiry tracker with notifications, owner assignment and human-approved follow-up drafts."
        value = "Improve visibility and consistency without replacing the business's existing tools."
        demo = "Show one sample enquiry being captured, assigned, tracked and followed up."
        verify = "Ask the owner to describe the current enquiry process; treat this as discovery, not a confirmed problem."
        fit = 10; confidence = "Unverified hypothesis — internal workflow is not public"
    if not has_form: signals.append({"signal":"A missing homepage form does not prove that enquiries are lost; it is only a prompt to investigate.","type":"caution"})
    if booking_links: signals.append({"signal":"Potential booking links found: " + ", ".join(booking_links[:3]),"type":"evidence"})
    return diagnose_business(niche, lower, soup, emails, contact_urls, socials)

def inspect_site(candidate, service, niche, diagnostics=None, location=""):
    url = candidate["url"]

    def reject(reason):
        if diagnostics is not None:
            diagnostics[url] = reason
        return None
    parsed_url = urlparse(url)
    if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        return reject("invalid_url")
    candidate_host = parsed_url.netloc.lower().removeprefix("www.")
    if any(candidate_host == item or candidate_host.endswith("." + item) for item in DISCOVERY_DIRECTORY_HOSTS):
        return reject("directory_or_publisher_domain")
    html = get(url)
    if not html:
        return reject("website_unreachable_or_blocked")
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)[:35000]
    title = soup.title.get_text(" ", strip=True) if soup.title else candidate["name"]
    lower = (title + " " + text + " " + candidate.get("snippet", "")).lower()
    if any(term in (candidate.get("name", "") + " " + title).lower() for term in DIRECTORY_TERMS):
        return reject("directory_or_listicle_page")
    matches_niche, niche_hits = niche_evidence(niche, lower)
    if not matches_niche:
        return reject("requested_niche_not_confirmed")
    matches_location, location_hits = location_evidence(location, lower, url)
    if not matches_location:
        return reject("requested_location_not_confirmed")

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
            if urlparse(href).netloc.lower().removeprefix("www.") == parsed_url.netloc.lower().removeprefix("www."):
                contact_urls.append(href)
    if not emails:
        for contact in list(dict.fromkeys(contact_urls))[:1]:
            page = get(contact)
            if page:
                emails.update(EMAIL_RE.findall(page))
                for match in re.findall(r'href=["\']mailto:([^"\']+)', page, re.I):
                    emails.add(match.split("?")[0])
    emails = sorted(
        {
            e.strip(" .,:;<>") for e in emails
            if is_valid_business_email(e)
        },
        key=lambda value: (
            0 if value.rsplit("@", 1)[1] == candidate_host else 1,
            0 if value.split("@", 1)[0] in ("contact", "info", "hello", "sales", "enquiries", "enquiry", "office") else 1,
            value,
        ),
    )

    score = 25
    evidence = [f"Website content matches the requested niche ({', '.join(niche_hits)})." if niche_hits else "Website content matches the requested niche."]
    if location_hits and location_hits[0] != "No location restriction":
        evidence.append(f"Public page confirms the requested location ({', '.join(location_hits[:3])}).")
    score += 25
    if emails:
        score += 12
        evidence.append("A public email address was found on the business website or its contact page.")
    else:
        evidence.append("No public email was found on the checked website pages; use its official contact route if available.")
    if contact_urls:
        score += 5
        evidence.append("The website links to an internal contact/about page.")

    has_social_video = any(k in lower for k in ("instagram", "reels", "youtube", "video", "tiktok"))
    video_hosts = ("youtube.com", "youtu.be", "vimeo.com", "tiktok.com")
    linked_hosts = [urlparse(a.get("href", "")).netloc.lower() for a in soup.find_all("a", href=True)]
    has_video_link = any(video_host in link_host for video_host in video_hosts for link_host in linked_hosts)
    has_video_embed = bool(soup.select("video, iframe[src*='youtube'], iframe[src*='vimeo']"))
    has_social = bool(socials)
    if service == "Video Editing":
        if has_video_link or has_video_embed:
            score += 18
            evidence.append("The website contains a public video link or embedded video.")
        elif has_social_video or has_social:
            score += 10
            evidence.append("The website references social/video channels, creating a possible short-form content fit.")
        else:
            evidence.append("No direct public video/social-content need was verified; inspect recent posts before pitching.")
        opportunity = (
            "The website contains video content. Review its latest public posts and propose one specific short-form edit "
            "that could showcase its products, atmosphere or customer experience."
            if has_video_link or has_video_embed else
            "Check the business's current social channels first. If its posts rely mainly on static images or irregular videos, "
            "offer one short-form reel concept tailored to its products or services."
        )
    elif service == "Graphic Design":
        design_signals = [k for k in ("menu", "offers", "promotions", "brand", "services", "products") if k in lower]
        if design_signals:
            score += min(18, 6 + 3 * len(design_signals))
            evidence.append("The website contains design-relevant business content: " + ", ".join(design_signals[:4]) + ".")
        opportunity = "Review the visible brand identity and promotional materials, then suggest one concrete improvement to improve consistency and clarity."
    elif service == "Web Development":
        if not soup.select_one("meta[name='viewport']"):
            score += 12
            evidence.append("The website is missing a standard mobile viewport declaration.")
        if not soup.find("form"):
            evidence.append("No enquiry form was detected on the homepage; check the contact page before suggesting one.")
        if soup.find("form"):
            score += 5
            evidence.append("A form is present on the website.")
        opportunity = "Check the site on mobile and test its navigation and enquiry journey; pitch only a specific issue you can reproduce."
    elif service == "Social Media Management":
        if has_social:
            score += 15
            evidence.append("The website links to at least one social profile.")
        else:
            evidence.append("No social profile link was detected on the website; this does not confirm the business is inactive on social media.")
        opportunity = "Review the linked social profiles for posting consistency and content quality, then suggest a practical monthly content plan."
    elif service == "SEO":
        if soup.title and soup.select_one("meta[name='description']"):
            score += 10
            evidence.append("The homepage has a title and meta description.")
        elif not soup.select_one("meta[name='description']"):
            evidence.append("The homepage has no meta description tag.")
            score += 5
        opportunity = "Audit a few important pages for titles, descriptions, local intent and useful service information; pitch only issues you can demonstrate."
    else:
        evidence.append("The business website was checked for the requested service; confirm a specific unmet need before pitching.")
        opportunity = f"Review the business's public website and channels, then identify one specific, verifiable improvement related to {service.lower()}. Do not assume the business needs the service without evidence."

    owner_plan = owner_perspective_analysis(niche, lower, soup, emails, contact_urls, socials)
    if service in ("Business Automation", "AI Automation", "Automation"):
        score += owner_plan["automation_fit_score"]
        evidence.extend(item["signal"] for item in owner_plan["owner_signals"] if item["type"] in ("gap", "caution"))
        opportunity = owner_plan["owner_problem_hypothesis"] + " Recommended offer: " + owner_plan["recommended_automation"] + "."
    score = min(95, score)
    domain = parsed_url.netloc.lower().removeprefix("www.")
    if diagnostics is not None:
        diagnostics[url] = "qualified"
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
        "owner_problem_hypothesis": owner_plan["owner_problem_hypothesis"],
        "owner_perspective": owner_plan["owner_perspective"],
        "recommended_automation": owner_plan["recommended_automation"],
        "automation_solution": owner_plan["automation_solution"],
        "business_value": owner_plan["business_value"],
        "demo_plan": owner_plan["demo_plan"],
        "discovery_question": owner_plan["discovery_question"],
        "diagnosis_confidence": owner_plan["diagnosis_confidence"],
        "owner_signals": owner_plan["owner_signals"],
        "automation_fit_score": owner_plan["automation_fit_score"],
        "ranked_automation_alternatives": owner_plan.get("ranked_automation_alternatives", []),
        "evidence_strength_score": owner_plan.get("evidence_strength_score", 0),
        "commercial_priority_score": owner_plan.get("commercial_priority_score", 0),
        "automation_family": owner_plan.get("automation_family", "Unqualified"),
        "rejection_reason": owner_plan.get("rejection_reason", ""),
        "source_url": url,
        "snippet": soup.get_text(" ", strip=True)[:500],
    }

@app.get("/health")
def health():
    return {
        "ok": True,
        "engine": "public-web-research",
        "version": "1.1.0",
        "build_commit": os.getenv("RENDER_GIT_COMMIT", "unknown"),
    }


@app.get("/diagnostics/search")
def diagnostics_search(q: str = "restaurants United States Instagram reels", limit: int = 5, market: str = "US"):
    """Show exactly what each public HTML search source returns from Render."""
    q = q[:240]
    encoded = requests.utils.quote(q)
    market = (market or "US").upper()
    market_suffix = "&cc=" + market + "&setlang=en-" + market
    sources = [
        ("bing_rss", "https://www.bing.com/search?format=rss&q=" + encoded + market_suffix),
        ("bing", "https://www.bing.com/search?q=" + encoded + market_suffix),
        ("brave", "https://search.brave.com/search?q=" + encoded),
        ("qwant", "https://www.qwant.com/?q=" + encoded + "&t=web&locale=en_" + market),
        ("startpage", "https://www.startpage.com/sp/search?query=" + encoded + "&language=english"),
        ("swisscows", "https://swisscows.com/en/web?query=" + encoded + "&region=" + market.lower()),
        ("marginalia", "https://search.marginalia.nu/search?query=" + encoded),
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
                timeout=8,
            )
            item["http_status"] = response.status_code
            item["content_type"] = response.headers.get("content-type", "")
            item["bytes"] = len(response.content)
            if name == "bing_rss":
                try:
                    root = ET.fromstring(response.text)
                    samples = []
                    for result in root.findall(".//item"):
                        result_title = (result.findtext("title") or "").strip()
                        result_url = (result.findtext("link") or "").strip()
                        if result_title and result_url:
                            samples.append({"name": result_title[:160], "url": result_url})
                    item["candidate_samples"] = samples[:10]
                    item["candidate_links"] = len(samples)
                    item["page_title"] = "Bing RSS"
                except ET.ParseError as exc:
                    item["error"] = f"Invalid RSS XML: {exc}"
                checks.append(item)
                continue
            soup = BeautifulSoup(response.text, "html.parser")
            title = soup.title.get_text(" ", strip=True) if soup.title else ""
            item["page_title"] = title[:140]
            text_sample = response.text[:150000].lower()
            item["challenge"] = any(x in text_sample for x in (
                "captcha", "unusual traffic", "verify you are human",
                "robot check", "automated requests", "access denied"
            ))
            anchors = soup.select("a[href]")
            item["candidate_links"] = len([
                a for a in anchors
                if (a.get("href", "").startswith("http")
                    and urlparse(a.get("href", "")).netloc)
            ])
            samples, sample_hosts = [], set()
            search_hosts = ("google.com", "bing.com", "yahoo.com", "mojeek.com", "duckduckgo.com", "qwant.com", "ecosia.org", "startpage.com", "swisscows.com", "marginalia.nu", "ask.com", "aol.com")
            for anchor in anchors:
                target = unwrap(anchor.get("href", ""))
                parsed = urlparse(target)
                host = parsed.netloc.lower().removeprefix("www.")
                label = anchor.get_text(" ", strip=True)
                if parsed.scheme not in ("http", "https") or not host or len(label) < 3:
                    continue
                if any(x in host for x in search_hosts) or host in sample_hosts:
                    continue
                sample_hosts.add(host)
                samples.append({"name": label[:160], "url": target})
                if len(samples) >= 10:
                    break
            item["candidate_samples"] = samples
        except requests.RequestException as exc:
            item["error"] = f"{type(exc).__name__}: {str(exc)[:220]}"
        checks.append(item)
    found, seen = [], set()
    for check in checks:
        for sample in check.get("candidate_samples", []):
            host = urlparse(sample["url"]).netloc.lower().removeprefix("www.")
            if host and host not in seen:
                seen.add(host)
                found.append(sample)
    found = found[:max(1, min(limit * 2, 20))]
    return {
        "ok": bool(found),
        "query": q,
        "count": len(found),
        "results": found,
        "provider_checks": checks,
        "note": "Diagnostics show raw public HTML search links; no paid search API."
    }

def build_search_queries(body):
    service_terms = {
        "Video Editing": '"Instagram" reels video content YouTube',
        "Graphic Design": '"branding" design promotional graphics',
        "Web Development": '"website" online booking enquiry',
        "Social Media Management": '"Instagram" social media content',
        "SEO": '"local search" website',
        "Animation": '"animation" OR "motion graphics" video',
        "Copywriting": '"website copy" OR "content writing" OR blog',
        "UI/UX Design": '"website design" OR "app interface" user experience',
        "Email Marketing": '"newsletter" OR "email updates" OR subscribe',
        "Paid Advertising": '"advertise" OR "promotions" OR "campaign"',
        "Virtual Assistance": '"contact us" OR "bookings" OR "customer support"',
        "Photography": '"photo gallery" OR "product photos" OR photography',
        "Translation": '"language" OR "multilingual" OR translation',
        "Data Entry": '"products" OR "catalog" OR "inventory"',
    }
    broad_locations = {
        "united states": ("United States", ["New York City", "Los Angeles", "Chicago"]),
        "usa": ("United States", ["New York City", "Los Angeles", "Chicago"]),
        "us": ("United States", ["New York City", "Los Angeles", "Chicago"]),
        "india": ("India", ["Delhi", "Mumbai", "Bengaluru"]),
        "united kingdom": ("United Kingdom", ["London", "Manchester", "Birmingham"]),
        "uk": ("United Kingdom", ["London", "Manchester", "Birmingham"]),
        "canada": ("Canada", ["Toronto", "Vancouver", "Montreal"]),
        "australia": ("Australia", ["Sydney", "Melbourne", "Brisbane"]),
    }
    location_key = body.location.lower().strip()
    if location_key in ("worldwide", "global", "anywhere", "any location"):
        return [
            '"business websites" "contact us" "customer enquiry" official website',
            '"service businesses" "request a quote" OR "book an appointment" website',
            '"small business" "contact" "services" official site United Kingdom OR India OR Australia',
        ]
    location_config = broad_locations.get(location_key)
    if location_config:
        country, locations = location_config
        niche_key = body.niche.lower()
        if country == "India" and ("dentist" in niche_key or "dental" in niche_key):
            return [
                f'site:practo.com dentist "{locations[0]}" "India"',
                f'site:justdial.com dentist "{locations[1]}" "India"',
                f'site:sulekha.com dentist "{locations[2]}" "India"',
            ]
        queries = [
            f'"{body.niche}" "{city}" "{country}" official website contact'
            for city in locations
        ]
        # Discover the requested type of business first. The freelancer's
        # service is evaluated on the official site after discovery; adding it
        # here can bias search results toward unrelated service providers.
        return queries

    base = f'"{body.niche}" "{body.location}"'
    return [
        f'{base} official website "contact us"',
        f'{base} {service_terms.get(body.service, "official business website")} official site',
        f'independent {base} business website contact about',
    ]


@app.post("/research")
def research(body: ResearchRequest):
    queries = build_search_queries(body)
    raw_candidates, fallback_candidates, seen_sources = [], [], set()
    search_market = search_market_for_location(body.location)
    if search_market == "IN" and ("dentist" in body.niche.lower() or "dental" in body.niche.lower()):
        raw_candidates.extend([
            {"name": "Dentists in Delhi - Practo", "url": "https://www.practo.com/delhi/dentist", "snippet": "Dentists and dental clinics in Delhi, India"},
            {"name": "Dentists in Mumbai - Justdial", "url": "https://www.justdial.com/Mumbai/Dentists", "snippet": "Dentists and dental clinics in Mumbai, India"},
            {"name": "Dentists in Bengaluru - Sulekha", "url": "https://www.sulekha.com/dentists/bangalore", "snippet": "Dentists and dental clinics in Bengaluru, India"},
            {"name": "Dentists in Delhi - Lybrate", "url": "https://www.lybrate.com/delhi/dentist", "snippet": "Dentists and dental clinics in Delhi, India"},
        ])
        seen_sources.update(parsed_url_host(item["url"]) for item in raw_candidates)
    elif search_market == "IN" and "restaurant" in body.niche.lower():
        raw_candidates.extend([
            {"name": "Restaurants in Delhi - Zomato", "url": "https://www.zomato.com/ncr/restaurants", "snippet": "Restaurants in Delhi NCR, India"},
            {"name": "Restaurants in Mumbai - Justdial", "url": "https://www.justdial.com/Mumbai/Restaurants", "snippet": "Restaurants in Mumbai, India"},
            {"name": "Restaurants in Bengaluru - Sulekha", "url": "https://www.sulekha.com/restaurants/bangalore", "snippet": "Restaurants in Bengaluru, India"},
            {"name": "Restaurants in Delhi - Justdial", "url": "https://www.justdial.com/Delhi/Restaurants", "snippet": "Restaurants in Delhi, India"},
        ])
        seen_sources.update(parsed_url_host(item["url"]) for item in raw_candidates)
    # Three targeted searches keep discovery relevant while covering multiple city pages.
    for query in queries[:3]:
        for item in search_web(query, limit=body.quantity, market=search_market_for_location(body.location), niche=body.niche):
            source_host = parsed_url_host(item.get("url", ""))
            if not source_host or source_host in seen_sources:
                continue
            seen_sources.add(source_host)
            if candidate_matches_niche(body.niche, item) or is_directory_candidate(item):
                raw_candidates.append(item)
            else:
                fallback_candidates.append(item)
        if len(raw_candidates) >= 12:
            break
        time.sleep(0.4)

    if fallback_candidates:
        raw_candidates.extend(fallback_candidates[:max(0, 12 - len(raw_candidates))])

    directory_limit = 4
    directory_sources = [item for item in raw_candidates if is_directory_candidate(item)][:directory_limit]
    candidates = [item for item in raw_candidates if not is_directory_candidate(item)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        expansions = [pool.submit(expand_directory_page, item, body.niche, 12) for item in directory_sources]
        for future in as_completed(expansions):
            try:
                candidates.extend(item for item in future.result() if candidate_matches_niche(body.niche, item))
            except Exception:
                continue

    unique_candidates, seen = [], set()
    for candidate in candidates:
        host = parsed_url_host(candidate.get("url", ""))
        if host and host not in seen:
            seen.add(host)
            unique_candidates.append(candidate)
    candidates = unique_candidates
    if not candidates:
        raise HTTPException(status_code=503, detail="The public search page returned no results. Try again later or change the niche/location.")

    results = []
    inspection_diagnostics = {}
    inspect_candidates = candidates[:min(body.quantity + 3, 8)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        future_items = {
            pool.submit(inspect_site, item, body.service, body.niche, inspection_diagnostics, body.location): item
            for item in inspect_candidates
        }
        for future in as_completed(future_items):
            item = future_items[future]
            try:
                lead = future.result()
                if lead:
                    results.append(lead)
            except Exception as exc:
                inspection_diagnostics[item["url"]] = "inspection_error:" + type(exc).__name__ + ":" + str(exc)[:160]
    results.sort(key=lambda x: (x.get("commercial_priority_score", 0), x.get("evidence_strength_score", 0), x["score"], bool(x["email"])), reverse=True)
    return {
        "results": results[:body.quantity],
        "searched": len(candidates),
        "inspected": len(inspect_candidates),
        "qualified": len(results),
        "candidate_samples": [
            {"name": item.get("name", ""), "website": item.get("url", "")}
            for item in inspect_candidates
        ],
        "inspection_diagnostics": [
            {"website": url, "reason": reason}
            for url, reason in inspection_diagnostics.items()
        ],
        "notice": "Results are gathered from public pages. Email addresses and opportunity signals must be verified before outreach.",
    }
