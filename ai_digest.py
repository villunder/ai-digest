#!/usr/bin/env python3
"""
AI Digest — noutăți, tips & tricks și unelte AI, cu accent pe Claude și Claude Code.

Arhitectură preluată din cyber-digest:
- surse RSS/Atom agregate în paralel, cu cache HTTP (ETag / Last-Modified) și retry;
- XML securizat (defusedxml sau respingere DOCTYPE), protecție SSRF;
- scorare cu cuvinte-cheie + prioritate pe sursă, deduplicare, fereastră de timp per sursă;
- ieșiri independente: index.html (GitHub Pages), email zilnic (layout compatibil clienți de mail),
  notificări push ntfy pentru știri importante despre Claude / Claude Code.

Categorii (etichete):
  claude  - Claude, Claude Code, Anthropic, MCP, Agent SDK
  tips    - tips & tricks, tutoriale, workflow-uri, bune practici   (se poate combina cu oricare alta)
  tools   - unelte, SDK-uri, release-uri, open-source
  news    - restul noutăților din lumea AI
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import datetime
import functools
import html
import ipaddress
import json
import os
import random
import re
import smtplib
import ssl
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

try:
    import defusedxml.ElementTree as ET
except ImportError:  # fallback: respinge DOCTYPE (entity expansion) înainte de parsare
    import xml.etree.ElementTree as ET
    import xml.parsers.expat

    def _reject_doctype(content_bytes):
        parser = xml.parsers.expat.ParserCreate()
        def _on_doctype(*_a, **_k):
            raise ValueError("Feed XML respins: conține DOCTYPE")
        parser.StartDoctypeDeclHandler = _on_doctype
        parser.Parse(content_bytes, True)

    _orig_fromstring = ET.fromstring
    def _safe_fromstring(content_bytes):
        _reject_doctype(content_bytes)
        return _orig_fromstring(content_bytes)
    ET.fromstring = _safe_fromstring

import sys
for _stream in (sys.stdout, sys.stderr):  # consola Windows (cp1250) nu poate afișa „ș/ț”
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

TZ_RO = ZoneInfo("Europe/Bucharest")
ATOM = "{http://www.w3.org/2005/Atom}"
VERSION = "1.0"

# Lista surselor este în ai_sources.py (verificate, ușor de editat).
from ai_sources import SOURCES as AI_SOURCES  # noqa: E402
from breach_sources import BREACH_SOURCES  # noqa: E402

SOURCES = AI_SOURCES + BREACH_SOURCES

# Termeni pentru breșe / scurgeri de date / ransomware (filtru „breach” și eticheta suplimentară pe surse AI).
KW_BREACH = ["breach", "breached", "data breach", "data leak", "leak", "leaked", "ransomware", "compromised",
             "stolen", "hacked", "cyberattack", "cyber attack", "extortion", "exfiltrated", "data theft",
             "exposed", "intrusion", "unauthorized access"]
# Termeni în română (surse naționale). „ai” singur nu apare aici: în română înseamnă „tu ai”.
KW_BREACH_RO = ["atac cibernetic", "atacuri cibernetice", "atac informatic", "scurgere de date", "scurgeri de date",
                "breșă", "breșe", "breșa de securitate", "date personale", "furt de date", "hackeri", "pirat informatic",
                "fraudă informatică", "amendă gdpr", "amenda gdpr", "ransomware", "phishing", "compromis", "compromise",
                "incident de securitate", "vulnerabilitate"]
KW_AI_RO = ["inteligenta artificiala", "inteligentei artificiale", "ia generativă",
            "chatgpt", "openai", "anthropic", "claude", "gemini", "llm", "deepseek", "model de limbaj"]
# Termeni ambigui (apar și în știri fără legătură cu AI): contează doar în titlu.
KW_AI_RO_TITLE_ONLY = ["copilot", "robot", "robotică", "machine learning", "agenți ai", "agent ai"]
KW_CLAIMED = ["unverified", "claim", "claims", "claimed", "alleged", "allegedly", "threat actor says"]
KW_CONFIRMED = ["confirmed", "confirms", "disclosed", "discloses", "notified", "notifies", "warns customers",
                "warns of", "admits", "acknowledged", "regulatory filing", "8-k"]
KW_ROMANIA = ["romania", "românia", "romanian", "românesc", "bucharest", "bucurești", ".ro"]

SOURCE_BY_NAME = {s["name"]: s for s in SOURCES}

# ==========================================
# CUVINTE-CHEIE
# ==========================================

KW_CLAUDE_STRONG = ["claude code", "claude.md", "claude agent sdk", "agent sdk", "claude opus", "claude sonnet",
                    "claude haiku", "claude desktop", "claude.ai", "claude api", "claude cowork", "claude skills"]
KW_CLAUDE = ["claude", "anthropic", "mcp", "model context protocol", "sonnet", "opus", "haiku",
             "subagent", "subagents", "agent skills", "slash command", "slash commands"]
KW_TIPS = ["tips", "tip:", "tricks", "how to", "how i", "tutorial", "guide", "workflow", "best practices",
           "lessons", "cheatsheet", "cheat sheet", "prompting", "prompt engineering", "hooks", "playbook",
           "getting started", "walkthrough", "patterns", "techniques", "in practice", "my setup"]
KW_TOOLS = ["release", "released", "launch", "launches", "launched", "introducing", "open-source", "open source",
            "sdk", "cli", "plugin", "extension", "framework", "library", "github", "api", "changelog",
            "new feature", "now available", "v1", "v2", "v3", "agent", "agents", "ide"]
KW_HOT = ["announce", "announces", "announced", "introducing", "new model", "launch", "launches", "now available",
          "released", "release", "general availability", "ga", "breakthrough", "benchmark"]
KW_AI = ["ai", "llm", "llms", "gpt", "claude", "anthropic", "openai", "gemini", "mistral", "model", "models",
         "agent", "agents", "agentic", "copilot", "machine learning", "neural", "transformer", "prompt",
         "mcp", "rag", "inference", "fine-tuning", "diffusion", "chatbot", "generative", "deepseek", "qwen", "llama"]

HOURS_LOOKBACK = 48
LONG_WINDOW_HOURS = 168   # surse rare (release-uri, newslettere): o săptămână
NEW_BADGE_HOURS = 6
MAX_WEB_ITEMS = 250
MAX_PER_SOURCE = 8
MAX_PER_RELEASE_SOURCE = 2
MAX_EMAIL_PER_SECTION = 12

NTFY_MIN_SCORE = int(os.getenv("NTFY_MIN_SCORE", "115"))
NTFY_MAX_PER_RUN = 5

MAX_THREADS = min(32, max(8, len(SOURCES)))
REQUEST_TIMEOUT = 12
HTTP_RETRY_ATTEMPTS = 3
HTTP_RETRY_BACKOFF = 1.5
CACHE_FILENAME = "ai_engine_cache.json"

TZ_ABBR = {'UT': '+0000', 'GMT': '+0000', 'UTC': '+0000', 'Z': '+0000', 'EST': '-0500', 'EDT': '-0400',
           'CST': '-0600', 'CDT': '-0500', 'MST': '-0700', 'MDT': '-0600', 'PST': '-0800', 'PDT': '-0700',
           'BST': '+0100', 'CEST': '+0200', 'CET': '+0100'}

FEED_HEALTH = {}
SOURCES_LABEL = f"{len(SOURCES)} surse configurate"

# ==========================================
# HELPERI
# ==========================================

def lookback_for(source_name):
    return LONG_WINDOW_HOURS if SOURCE_BY_NAME.get(source_name, {}).get("long") else HOURS_LOOKBACK


def is_safe_url(url):
    if not url or url == "#":
        return False
    try:
        p = urllib.parse.urlparse(url)
        if p.scheme.lower() not in {"http", "https"} or not p.netloc:
            return False
        host = (p.hostname or "").lower()
        if host == "localhost" or host.endswith(".local"):
            return False
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
        except ValueError:
            pass
        return True
    except ValueError:
        return False


def normalize_url(url):
    if not is_safe_url(url):
        return "#"
    try:
        p = urllib.parse.urlparse(url)
        q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith(("utm_", "fbclid", "gclid", "ref", "source"))]
        return urllib.parse.urlunparse((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", p.params,
                                        urllib.parse.urlencode(q), ""))
    except Exception:
        return url


def parse_pub_date(date_str):
    if not date_str:
        return None
    s = re.sub(r"\s+", " ", date_str).strip()
    for abbr, off in TZ_ABBR.items():
        if s.endswith(f" {abbr}"):
            s = s[:-len(abbr)] + off
            break
    formats = ["%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S.%f %z", "%a, %d %b %Y %H:%M:%S GMT",
               "%a, %d %b %Y %H:%M %z", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ",
               "%a, %d %b %Y %H:%M:%S", "%d %b %Y %H:%M:%S %z", "%d %b %Y %H:%M:%S", "%Y-%m-%d %H:%M:%S%z",
               "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"]
    for fmt in formats:
        try:
            dt = datetime.datetime.strptime(s, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
    try:  # ultimul resort: ISO 8601 (ex. fracțiuni de secundă neobișnuite, fus „+01:00”)
        dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def fold(text):
    """Fără diacritice și minuscule: „Inteligența artificială” = „inteligenta artificiala” (ș/ş, ț/ţ, ă, â, î)."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


@functools.lru_cache(maxsize=None)
def _kw_regex(keywords):
    """O singură expresie compilată pentru toată lista (cuvinte întregi); lista e tuplu, deci cache-abilă."""
    parts = [re.escape(k) if not k[0].isalnum() else r"\b" + re.escape(k) + r"\b" for k in keywords]
    return re.compile("|".join(parts), re.IGNORECASE)


_KW_BREACH_RO_FOLDED = tuple(fold(k) for k in KW_BREACH_RO)


def contains_keyword(text, keywords):
    if not keywords:
        return False
    return _kw_regex(keywords if isinstance(keywords, tuple) else tuple(keywords)).search(text) is not None


def count_keywords(text, keywords):
    return sum(1 for k in keywords if contains_keyword(text, (k,)))


def strip_html(raw):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def first_not_none(*nodes):
    for n in nodes:
        if n is not None:
            return n
    return None


MAX_FEED_BYTES = 20_000_000

# Politețe față de gazde cu rate-limit: cereri simultane maxime per gazdă + mică întârziere aleatorie la Google News.
HOST_LIMITS = {"github.com": 4, "news.google.com": 3}
DEFAULT_HOST_LIMIT = 6
_HOST_SEMS = {}
_HOST_LOCK = threading.Lock()


def _host_sem(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    with _HOST_LOCK:
        if host not in _HOST_SEMS:
            _HOST_SEMS[host] = threading.Semaphore(HOST_LIMITS.get(host, DEFAULT_HOST_LIMIT))
        return host, _HOST_SEMS[host]


def _maybe_gunzip(body, content_encoding):
    """Unele CDN-uri (ex. deepmind.google) trimit gzip chiar fără Accept-Encoding; decomprimăm cu limită de mărime."""
    if body[:2] == b"\x1f\x8b" or "gzip" in (content_encoding or "").lower():
        import zlib
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out = d.decompress(body, MAX_FEED_BYTES)
        if d.unconsumed_tail:
            raise ValueError("feed prea mare după decomprimare")
        return out
    return body


def _fetch(url, headers, timeout):
    host, sem = _host_sem(url)
    with sem:
        if host == "news.google.com":
            time.sleep(random.uniform(0.05, 0.4))
        return _fetch_unlimited(url, headers, timeout)


def _fetch_unlimited(url, headers, timeout):
    last = None
    for attempt in range(HTTP_RETRY_ATTEMPTS):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = _maybe_gunzip(r.read(MAX_FEED_BYTES), r.headers.get("Content-Encoding"))
                return body, r.headers.get("ETag"), r.headers.get("Last-Modified"), 200
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return b"", None, None, 304
            last = e
            if 400 <= e.code < 500 and e.code not in (408, 429):
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
        if attempt < HTTP_RETRY_ATTEMPTS - 1:
            time.sleep(HTTP_RETRY_BACKOFF * (attempt + 1))
    raise last


def _serialize(articles):
    out = []
    for a in articles:
        c = a.copy()
        if isinstance(c.get("date"), datetime.datetime):
            c["date"] = c["date"].isoformat()
        c.pop("date_obj", None)
        out.append(c)
    return out


def _restore(cache_entry):
    arts = copy.deepcopy(cache_entry.get("cached_articles", []))
    for a in arts:
        if isinstance(a.get("date"), str):
            try:
                a["date"] = datetime.datetime.fromisoformat(a["date"])
            except ValueError:
                pass
        a["date_obj"] = a.get("date")
    return arts


def _entry_link(item):
    """RSS: <link>text</link>; Atom: <link rel="alternate" href="..."/> (alegem alternate)."""
    link = item.find("link")
    if link is not None and link.text and link.text.strip():
        return link.text.strip()
    best = None
    for ln in item.findall(f"{ATOM}link"):
        href = ln.attrib.get("href")
        if not href:
            continue
        if ln.attrib.get("rel", "alternate") == "alternate":
            return href
        best = best or href
    return best or "#"


# ==========================================
# DESCĂRCARE & PARSARE
# ==========================================

def candidate_urls(source):
    """URL principal + rezerve (feed alternativ oficial al aceluiași autor, apoi Google News „site:”)."""
    return [source["url"]] + list(source.get("fallbacks", []))


def fetch_single_feed(source, http_cache):
    """Încearcă URL-ul principal, apoi rezervele, în ordine. Prima care răspunde bine câștigă;
    dacă toate eșuează, se întoarce cache-ul vechi (comportamentul de până acum)."""
    cands = candidate_urls(source)
    result = []
    for i, u in enumerate(cands):
        src = {**source, "url": u, "gnews": bool(source.get("gnews")) or u.startswith("https://news.google.com/rss/")}
        result = _fetch_single_url(src, http_cache)
        h = FEED_HEALTH.get(source["name"], {})
        if h.get("ok"):
            if i > 0:
                h["status"] = f"{h.get('status', '')} via rezervă #{i}"
                h["fallback"] = i
            return result
    return result


def _fetch_single_url(source, http_cache):
    headers = {"User-Agent": f"Mozilla/5.0 (compatible; AIDigest/{VERSION})",
               "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml, */*",
               "Accept-Encoding": "gzip"}
    entry = http_cache.get(source["url"], {})
    if entry.get("etag"):
        headers["If-None-Match"] = entry["etag"]
    if entry.get("last_modified"):
        headers["If-Modified-Since"] = entry["last_modified"]

    try:
        content, etag, last_mod, status = _fetch(source["url"], headers, REQUEST_TIMEOUT)
        if status == 304:
            FEED_HEALTH[source["name"]] = {"ok": True, "status": "304"}
            return _restore(entry)
    except Exception as e:
        print(f"[!] Eroare la sursa '{source['name']}': {type(e).__name__}: {str(e)[:100]}")
        stale = _restore(entry)
        FEED_HEALTH[source["name"]] = {"ok": False, "status": f"{type(e).__name__}: {str(e)[:80]}", "stale": len(stale)}
        return stale

    try:
        root = ET.fromstring(content)
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        threshold = now_utc - datetime.timedelta(hours=lookback_for(source["name"]))
        items = root.findall(".//item") or root.findall(f".//{ATOM}entry")
        if not items and entry.get("cached_articles"):
            raise ValueError("feed gol (răspuns trunchiat?); păstrăm articolele din cache")
        articles = []
        for item in items:
            title_n = first_not_none(item.find("title"), item.find(f"{ATOM}title"))
            desc_n = first_not_none(item.find("description"), item.find(f"{ATOM}summary"), item.find(f"{ATOM}content"),
                                    item.find("{http://purl.org/rss/1.0/modules/content/}encoded"))
            date_n = first_not_none(item.find("pubDate"), item.find(f"{ATOM}published"), item.find(f"{ATOM}updated"),
                                    item.find("{http://purl.org/dc/elements/1.1/}date"))

            title = strip_html(title_n.text) if title_n is not None and title_n.text else "Fără titlu"
            if source.get("release"):
                title = f"{source['name'].split(' - ')[0]} {title}"
            link = normalize_url(_entry_link(item))
            desc_raw = desc_n.text if desc_n is not None and desc_n.text else ""
            desc = strip_html(desc_raw)
            desc = (desc[:300] + "...") if len(desc) > 300 else desc

            extra = {}
            if source.get("parse") == "ransomware_live":
                m = re.search(r"(\S.*?) has just published a new victim\s*:\s*(.+)$", title)
                if m:
                    group = re.sub(r"^\W+", "", m.group(1)).strip()
                    victim = m.group(2).strip()
                    cat = item.find("category")
                    country = cat.text.strip() if cat is not None and cat.text else ""
                    title = f"{victim} — revendicat de {group}" + (f" ({country})" if country else "")
                    extra = {"victim": victim, "country": country}

            if source.get("gnews"):
                # Google News: „Titlu - Editor”; curățăm titlul ca dedup-ul pe titlu să prindă și sursa primară.
                gm = re.match(r"^(.*\S)\s+[-–|]\s+([^-–|]{2,60})$", title)
                if gm:
                    title = gm.group(1)
                    extra = {"publisher": gm.group(2).strip()}
                desc = ""  # descrierea Google News repetă titlul + editorul

            pub = parse_pub_date(date_n.text) if date_n is not None and date_n.text else None
            if pub is not None and pub < threshold:
                continue
            articles.append({
                "source": source["name"], "title": title, "link": link, "description": desc,
                "date": (pub or now_utc).isoformat(), "date_obj": pub or now_utc, "date_unknown": pub is None,
                **extra,
            })
        http_cache[source["url"]] = {"etag": etag, "last_modified": last_mod, "cached_articles": _serialize(articles)}
        FEED_HEALTH[source["name"]] = {"ok": True, "status": f"200 ({len(articles)})"}
        return articles
    except Exception as e:
        print(f"[!] Eroare parsare XML pentru '{source['name']}': {e}")
        stale = _restore(entry)
        FEED_HEALTH[source["name"]] = {"ok": False, "status": f"Parse: {str(e)[:80]}", "stale": len(stale)}
        return stale


# ==========================================
# CACHE ATOMIC
# ==========================================

def load_cache():
    if not os.path.exists(CACHE_FILENAME):
        return {}
    try:
        with open(CACHE_FILENAME, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cache(data):
    d = os.path.dirname(os.path.abspath(CACHE_FILENAME)) or "."
    fd, tmp = tempfile.mkstemp(dir=d, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, CACHE_FILENAME)
    except Exception as e:
        if os.path.exists(tmp):
            os.unlink(tmp)
        print(f"[!] Eroare salvare cache: {e}")


def _age_hours(iso, now_utc):
    try:
        return (now_utc - datetime.datetime.fromisoformat(iso)).total_seconds() / 3600
    except (ValueError, TypeError):
        return 0


# ==========================================
# CATEGORIZARE & SCORARE
# ==========================================

def classify(art, now_utc):
    """Completează art cu: tags (set), primary, risk_score (aici „relevanță”), is_new. Returnează False dacă se elimină."""
    src = SOURCE_BY_NAME.get(art["source"], {})
    text = f"{art['title']} {art['description']}".lower()
    title = art["title"].lower()

    is_breach_src = src.get("hint") == "breaches"
    if src.get("filter") == "breach":
        if not (contains_keyword(text, KW_BREACH) or contains_keyword(fold(text), _KW_BREACH_RO_FOLDED)):
            return False
    elif src.get("filter") == "ai_ro":
        # „AI” scris cu majuscule (fără „ai” = „tu ai”); termeni siguri oriunde, termeni ambigui doar în titlu.
        strong = tuple(fold(k) for k in KW_AI_RO)
        weak = tuple(fold(k) for k in KW_AI_RO_TITLE_ONLY)
        if not (re.search(r"\bAI\b|\bIA\b", art["title"] + " " + art["description"])
                or contains_keyword(fold(text), strong) or contains_keyword(fold(title), weak)):
            return False
    elif src.get("filter") and not contains_keyword(text, KW_AI):
        return False
    # Postări de tip „pachet 0.1a1” (ex. micile release-uri de pe blogurile personale) nu sunt articole.
    if not src.get("release") and re.fullmatch(r"[\w.\-]+ v?\d+(\.\d+)+\S*", art["title"].strip()):
        return False

    strong = contains_keyword(text, KW_CLAUDE_STRONG)
    claude = strong or contains_keyword(text, KW_CLAUDE) or src.get("hint") == "claude"
    tips = contains_keyword(title, KW_TIPS) or (src.get("hint") == "tips" and contains_keyword(text, KW_TIPS))
    tools = contains_keyword(text, KW_TOOLS) or src.get("hint") == "tools" or bool(src.get("release"))

    # Sursele „tips” (ex. blogul cuiva) nu sunt automat despre Claude: contează doar dacă textul îl menționează.
    if src.get("hint") == "tips" and not (strong or contains_keyword(text, KW_CLAUDE)):
        claude = False

    primary = "claude" if claude else ("tools" if tools and not tips and src.get("hint") == "tools" else "news")
    if primary == "news" and tools and contains_keyword(title, ["sdk", "cli", "open-source", "open source", "plugin",
                                                                  "framework", "library", "release", "launch"]):
        primary = "tools"

    # Breșe: sursele dedicate au categoria lor; articolele AI cu termeni clari de breșă în titlu primesc doar eticheta.
    breach_in_title = contains_keyword(title, KW_BREACH)
    status = None
    romania = False
    if is_breach_src:
        primary, claude, tips, tools, strong = "breaches", False, False, False, False
        romania = (art.get("country") or "").upper() == "RO" or contains_keyword(text, KW_ROMANIA)
        status = src.get("status")
        if status is None:
            if contains_keyword(text, KW_CLAIMED):
                status = "claimed"
            elif contains_keyword(text, KW_CONFIRMED):
                status = "confirmed"

    tags = {primary}
    if tips:
        tags.add("tips")
    if not is_breach_src and breach_in_title:
        tags.add("breaches")

    # Încrederea în sursă contează cel mai mult; cuvintele-cheie doar ajustează.
    score = int(src.get("priority", 50) * 0.8)
    if is_breach_src:
        if status == "confirmed":
            score += 15
        if romania:
            score += 25
            tags.add("romania")
        if contains_keyword(title, ["million", "millions", "billion"]):
            score += 6
    if claude:
        score += 25
    if strong:
        score += 10
    if "claude code" in text:
        score += 10
    if tips:
        score += 10
    if contains_keyword(title, KW_HOT):
        score += 10
    if tools:
        score += 4
    date = art.get("date")
    if isinstance(date, datetime.datetime):
        age_h = (now_utc - date).total_seconds() / 3600
        art["is_new"] = age_h <= NEW_BADGE_HOURS
        if age_h <= 12:
            score += 10
        elif age_h > 72:
            score -= 10
    else:
        art["is_new"] = False

    art.update({"tags": sorted(tags), "primary": primary, "risk_score": max(score, 0),
                "claim_status": status, "romania": romania})
    return True


_STOP = set("the a an of to in on for and or with by at from is are was were be as it its this that new how why what "
            "after over into about says say has have had will can not no de la le un o si sa pe in cu din pentru care "
            "este sunt a fost al ale".split())


def _title_tokens(title):
    return {w for w in re.findall(r"[a-z0-9]+", fold(title)) if len(w) > 2 and w not in _STOP}


def cluster_items(items):
    """Grupează același subiect raportat de mai multe surse. `items` vine sortat după scor: primul din grup rămâne
    reprezentantul, restul devin `also` (sursă + link). Release-urile nu se grupează (versiuni diferite ≠ duplicat)."""
    reps, out = [], []
    for a in items:
        src = SOURCE_BY_NAME.get(a["source"], {})
        toks = _title_tokens(a["title"])
        match = None
        if not src.get("release") and len(toks) >= 4:
            for r, rt in reps:
                inter = len(toks & rt)
                if inter >= 4 and (inter / len(toks | rt) >= 0.55 or inter / min(len(toks), len(rt)) >= 0.8):
                    match = r
                    break
        if match is not None:
            match.setdefault("also", []).append({"source": a["source"], "link": a["link"], "publisher": a.get("publisher")})
            continue
        if not src.get("release"):
            reps.append((a, toks))
        out.append(a)
    return out


def fetch_and_filter():
    global SOURCES_LABEL
    cache = load_cache()
    force = os.getenv("FORCE_REFRESH", "").lower() == "true"
    http_cache = {} if force else cache.get("http_cache", {})
    if force:
        print("[*] FORCE_REFRESH activ: cache-ul HTTP este ignorat.")

    results = []
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as ex:
        futs = {ex.submit(fetch_single_feed, s, http_cache): s for s in SOURCES}
        for fut in as_completed(futs):
            try:
                results.append((futs[fut], fut.result()))
            except Exception as e:
                print(f"[!] Eroare thread feed: {e}")

    # Deduplicare deterministă: sursele cu prioritate mare câștigă; cheie = link sau titlu normalizat.
    results.sort(key=lambda r: -r[0].get("priority", 50))
    seen, deduped = set(), []
    for _src, arts in results:
        for a in arts:
            if isinstance(a.get("date"), str):
                try:
                    a["date"] = datetime.datetime.fromisoformat(a["date"])
                except ValueError:
                    pass
            a.setdefault("date_obj", a.get("date"))
            tkey = re.sub(r"\W+", "", a["title"].lower())
            if a["title"].rstrip().endswith(("...", "…")):  # titlu trunchiat (Google News): dublură dacă e prefix al unui titlu văzut
                pref = re.sub(r"\W+", "", a["title"].lower().rstrip(".… "))
                if pref and any(k[0] == "t" and k[1].startswith(pref) for k in seen if isinstance(k, tuple) and len(k) == 2):
                    continue
            key = a["link"] if a["link"] != "#" else (a["source"], tkey)
            vkey = ("v", re.sub(r"\W+", "", a["victim"].lower())) if a.get("victim") else None
            if key in seen or ("t", tkey) in seen or (vkey and vkey in seen):
                continue
            seen.add(key)
            seen.add(("t", tkey))
            if vkey:
                seen.add(vkey)
            deduped.append(a)

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    first_seen = cache.get("first_seen", {})
    bounded = []
    for a in deduped:
        k = a["link"] if a["link"] != "#" else f"{a['source']}::{a['title']}"
        if a.get("date_unknown"):  # fără dată în feed: îl ținem cât timp îl „vedem” prima oară în fereastră
            fs = first_seen.setdefault(k, now_utc.isoformat())
            if _age_hours(fs, now_utc) > lookback_for(a["source"]):
                continue
        elif not (isinstance(a.get("date"), datetime.datetime)
                  and (now_utc - a["date"]).total_seconds() / 3600 <= lookback_for(a["source"])):
            continue
        bounded.append(a)

    first_seen = {k: v for k, v in first_seen.items() if _age_hours(v, now_utc) <= LONG_WINDOW_HOURS}
    ok = sum(1 for s in SOURCES if FEED_HEALTH.get(s["name"], {}).get("ok"))
    failed = {n: h["status"] for n, h in FEED_HEALTH.items() if not h.get("ok")}
    SOURCES_LABEL = f"{ok}/{len(SOURCES)} surse active"
    print(f"[*] Surse active: {ok}/{len(SOURCES)}; eșuate: {len(failed)}")
    for n, st in sorted(failed.items()):
        print(f"    - {n}: {st}")

    valid = {u for s in SOURCES for u in candidate_urls(s)}
    cache["first_seen"] = first_seen
    cache["http_cache"] = {k: v for k, v in http_cache.items() if k in valid}
    cache["feed_health"] = {"updated": now_utc.isoformat(), "ok": ok, "total": len(SOURCES), "failed": failed}
    save_cache(cache)

    items = [a for a in bounded if classify(a, now_utc)]
    items.sort(key=lambda a: (a["risk_score"], SOURCE_BY_NAME.get(a["source"], {}).get("priority", 50),
                              a["date"] if isinstance(a.get("date"), datetime.datetime) else now_utc), reverse=True)
    items = cluster_items(items)
    # Diversitate: nicio sursă nu domină pagina (release-urile frecvente: doar ultimele 2 versiuni).
    per_source, capped = {}, []
    for a in items:
        src = SOURCE_BY_NAME.get(a["source"], {})
        cap = src.get("cap") or (MAX_PER_RELEASE_SOURCE if src.get("release") else MAX_PER_SOURCE)
        n = per_source.get(a["source"], 0)
        if n < cap:
            per_source[a["source"]] = n + 1
            capped.append(a)
    return {"items": capped, "cache": cache}


def split_by_primary(items):
    out = {"claude": [], "tools": [], "news": [], "breaches": []}
    for a in items:
        out[a["primary"]].append(a)
    return out


def counts(items):
    c = {"all": len(items), "claude": 0, "tips": 0, "tools": 0, "news": 0, "breaches": 0}
    for a in items:
        for t in a["tags"]:
            if t in c:  # „romania” este doar o etichetă auxiliară, fără filă proprie
                c[t] += 1
    return c


# ==========================================
# 1) DASHBOARD WEB
# ==========================================

TAG_LABEL = {"claude": "Claude", "tips": "Tips & Tricks", "tools": "Unelte", "news": "Noutăți",
             "breaches": "Breșe", "romania": "România"}
CLAIM_LABEL = {"claimed": "REVENDICAT", "confirmed": "CONFIRMAT"}

WEB_CSS = """
:root{color-scheme:dark light;--bg:#0b0907;--glow1:rgba(217,119,87,.22);--glow2:rgba(120,140,255,.12);--surface:rgba(255,255,255,.05);--surface-hover:rgba(255,255,255,.085);--border:rgba(255,255,255,.10);--text:#f7f3ee;--muted:#b8aea2;--claude:#e8926f;--tips:#f2c14e;--tools:#6ee7b7;--news:#7cc4ff;--breaches:#ff7b7b;--accent:#e8926f;--accent-solid:#c4562e;--on-accent:#fff;--new-bg:#6ee7b7;--new-fg:#052e1c;--shadow:0 10px 40px rgba(0,0,0,.35)}
@media (prefers-color-scheme:light){:root{--bg:#faf6f1;--glow1:rgba(217,119,87,.18);--glow2:rgba(120,140,255,.10);--surface:#fff;--surface-hover:#fff;--border:rgba(40,25,10,.12);--text:#1d1610;--muted:#5d5246;--claude:#b4441c;--tips:#92600a;--tools:#047857;--news:#0369a1;--breaches:#b91c1c;--accent:#b4441c;--accent-solid:#b4441c;--new-bg:#c7f5df;--new-fg:#054d33;--shadow:0 10px 30px rgba(60,40,20,.10)}}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-text-size-adjust:100%;font-size:clamp(17px,.35vw + 15.5px,20px);background:var(--bg);scroll-behavior:smooth}
body{font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--text);line-height:1.6;min-height:100vh;overflow-x:hidden;overflow-wrap:anywhere;padding:clamp(16px,4vw,48px)}
body::before{content:"";position:fixed;inset:-20vmax;z-index:0;pointer-events:none;background:radial-gradient(40vmax 40vmax at 12% 6%,var(--glow1),transparent 60%),radial-gradient(36vmax 36vmax at 90% 16%,var(--glow2),transparent 60%)}
a:focus-visible,button:focus-visible,input:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:12px}
.container{position:relative;z-index:1;max-width:1400px;margin:0 auto}
header{margin-bottom:clamp(24px,4vw,44px)}
.status{display:inline-flex;align-items:center;gap:10px;font-size:.85rem;font-weight:600;color:var(--muted);padding:8px 14px;border:1px solid var(--border);border-radius:999px;background:var(--surface)}
.status i{width:10px;height:10px;border-radius:50%;background:var(--tools);flex:none}
h1{font-size:clamp(2.6rem,9vw,5.2rem);line-height:1;font-weight:800;letter-spacing:-.04em;margin:18px 0 12px;background:linear-gradient(100deg,var(--text) 0%,var(--claude) 60%,var(--tips) 100%);-webkit-background-clip:text;background-clip:text;color:transparent;padding-bottom:.08em}
.last-update{font-size:clamp(1rem,1.6vw,1.2rem);color:var(--muted);font-weight:500}
.head-row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 14px}
.refresh-btn{display:inline-flex;align-items:center;gap:8px;font:inherit;font-size:.95rem;font-weight:600;min-height:48px;padding:8px 18px;border:1px solid var(--border);border-radius:999px;background:var(--surface);color:var(--text);cursor:pointer}
.refresh-btn:hover{background:var(--surface-hover);border-color:var(--accent)}
.refresh-btn:disabled{cursor:default;opacity:.85}
.refresh-btn svg{width:18px;height:18px;flex:none}
.refresh-btn.busy svg{animation:rf-spin .8s linear infinite}
@keyframes rf-spin{to{transform:rotate(360deg)}}
.stats-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:clamp(10px,1.6vw,20px);margin-bottom:clamp(20px,3vw,32px)}
.stat-card{position:relative;padding:clamp(16px,2.4vw,26px);border-radius:24px;background:var(--surface);border:1px solid var(--border);box-shadow:var(--shadow);overflow:hidden}
.stat-card::after{content:"";position:absolute;left:0;right:0;top:0;height:4px;background:var(--border)}
.stat-card.claude::after{background:var(--claude)}.stat-card.tips::after{background:var(--tips)}.stat-card.tools::after{background:var(--tools)}.stat-card.news::after{background:var(--news)}.stat-card.breaches::after{background:var(--breaches)}
.stat-label{font-size:clamp(.78rem,1.2vw,.92rem);font-weight:600;color:var(--muted)}
.stat-value{font-size:clamp(2.2rem,6vw,3.6rem);font-weight:800;line-height:1.05;letter-spacing:-.03em;margin-top:6px;font-variant-numeric:tabular-nums}
.stat-card.claude .stat-value{color:var(--claude)}.stat-card.tips .stat-value{color:var(--tips)}.stat-card.tools .stat-value{color:var(--tools)}.stat-card.news .stat-value{color:var(--news)}.stat-card.breaches .stat-value{color:var(--breaches)}
.controls{display:flex;flex-wrap:wrap;gap:14px;margin-bottom:clamp(20px,3vw,32px);align-items:center}
.search-box{flex:1 1 280px;min-width:0;min-height:56px;padding:14px 22px;font:inherit;font-size:1.05rem;color:var(--text);background:var(--surface);border:1px solid var(--border);border-radius:999px;-webkit-appearance:none;appearance:none}
.search-box::placeholder{color:var(--muted)}
.tabs{display:flex;flex-wrap:wrap;gap:8px;padding:6px;border-radius:999px;background:var(--surface);border:1px solid var(--border)}
.tab-btn{font:inherit;font-size:1rem;font-weight:600;min-height:48px;padding:8px 18px;border:0;border-radius:999px;background:transparent;color:var(--muted);cursor:pointer}
.tab-btn:hover{color:var(--text);background:var(--surface-hover)}
.tab-btn.active{background:var(--accent-solid);color:var(--on-accent)}
.count{margin-left:6px;font-weight:700;font-variant-numeric:tabular-nums;opacity:.9}
.cards-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,380px),1fr));gap:clamp(14px,2vw,24px)}
.card{position:relative;min-width:0;display:flex;flex-direction:column;gap:12px;padding:clamp(18px,2.6vw,28px);border-radius:26px;background:var(--surface);border:1px solid var(--border);box-shadow:var(--shadow);content-visibility:auto;contain-intrinsic-size:auto 240px;transition:transform .3s,background .3s,border-color .3s}
.card::before{content:"";position:absolute;left:26px;right:26px;top:0;height:3px;border-radius:0 0 6px 6px;background:var(--news)}
.card.p-claude::before{background:var(--claude)}.card.p-tools::before{background:var(--tools)}.card.p-breaches::before{background:var(--breaches)}
.card:hover{transform:translateY(-4px);background:var(--surface-hover);border-color:color-mix(in srgb,var(--accent) 45%,var(--border))}
.card-header{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;font-size:.88rem}
.source-tag{font-weight:700}.date-tag{color:var(--muted);font-weight:500}
.badge{padding:3px 10px;border-radius:999px;font-weight:700;font-size:.78rem}
.badge-new{background:var(--new-bg);color:var(--new-fg)}
.badge-tag{border:1px solid var(--border);color:var(--muted)}
.badge-tag.claude{color:var(--claude);border-color:var(--claude)}.badge-tag.tips{color:var(--tips);border-color:var(--tips)}.badge-tag.tools{color:var(--tools);border-color:var(--tools)}.badge-tag.breaches,.badge-tag.romania{color:var(--breaches);border-color:var(--breaches)}
.badge-claim{background:transparent;border:1px dashed var(--muted);color:var(--muted)}.badge-claim.confirmed{border:1px solid var(--breaches);color:var(--breaches)}
.badge-score{margin-left:auto;color:var(--muted);border:1px solid var(--border);font-variant-numeric:tabular-nums}
.card-title{font-size:clamp(1.25rem,2.2vw,1.5rem);font-weight:700;line-height:1.28;letter-spacing:-.015em}
.card-title a{color:var(--text);text-decoration:none}.card-title a:hover{text-decoration:underline;text-decoration-thickness:2px}
.card-desc{color:var(--muted);font-size:1rem;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.no-data{grid-column:1/-1;text-align:center;padding:64px 16px;font-size:1.25rem;font-weight:600;color:var(--muted)}
footer.sig{margin-top:clamp(32px,5vw,60px);padding-top:20px;border-top:1px solid var(--border);color:var(--muted);font-size:.9rem;display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px 24px}
@media (max-width:768px){.controls{display:contents}.search-box{display:block;width:100%;margin-bottom:12px}.tabs{position:sticky;top:8px;z-index:20;display:grid;grid-template-columns:repeat(6,1fr);gap:4px;width:100%;margin-bottom:18px;background:color-mix(in srgb,var(--bg) 85%,transparent);backdrop-filter:blur(16px);box-shadow:var(--shadow)}.tab-btn{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:6px 2px;font-size:.72rem;line-height:1.15;min-height:54px}.tab-btn .count{display:block;margin:2px 0 0;font-size:1rem}.stats-grid{grid-template-columns:repeat(2,1fr)}}
@media (hover:none){.card:hover{transform:none}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}html{scroll-behavior:auto}.refresh-btn.busy svg{animation:none}}
"""

WEB_JS = """
let currentTag='all';
setInterval(()=>{if(!document.getElementById('searchInput').value)location.reload();},3600000);
function refreshNow(btn){
 if(btn.disabled)return;
 if(!window.fetch||location.protocol==='file:'){location.reload();return;}
 const lbl=btn.querySelector('.rf-label'),old=lbl.textContent;
 btn.disabled=true;btn.classList.add('busy');lbl.textContent='Se reîncarcă…';
 const fail=()=>{btn.classList.remove('busy');lbl.textContent='Reîncărcare eșuată';
  setTimeout(()=>{lbl.textContent=old;btn.disabled=false;},2500);};
 const ctl=window.AbortController?new AbortController():null,tm=setTimeout(()=>{if(ctl)ctl.abort();},8000);
 fetch(location.pathname+location.search,{method:'HEAD',cache:'no-store',signal:ctl?ctl.signal:undefined})
  .then(r=>{clearTimeout(tm);if(r.ok)location.reload();else fail();},()=>{clearTimeout(tm);fail();});
}
function saveState(){const q=document.getElementById('searchInput').value,p=[];
 if(currentTag!=='all')p.push('tag='+encodeURIComponent(currentTag));if(q)p.push('q='+encodeURIComponent(q));
 history.replaceState(null,'',p.length?'#'+p.join('&'):location.pathname+location.search);}
function restoreState(){const p=new URLSearchParams(location.hash.slice(1)),t=p.get('tag');
 const b=t&&document.querySelector('.tab-btn[data-tag="'+t+'"]');if(b)setTag(t,b);
 if(p.get('q'))document.getElementById('searchInput').value=p.get('q');filterCards();}
function setTag(t,btn){currentTag=t;document.querySelectorAll('.tab-btn').forEach(b=>{b.classList.remove('active');b.setAttribute('aria-pressed','false')});
 btn.classList.add('active');btn.setAttribute('aria-pressed','true');filterCards();}
function filterCards(){const q=document.getElementById('searchInput').value.toLowerCase();let v=0;
 document.querySelectorAll('.card').forEach(c=>{const ok=c.innerText.toLowerCase().includes(q)&&(currentTag==='all'||c.dataset.tags.split(' ').includes(currentTag));
  c.style.display=ok?'flex':'none';if(ok)v++;});
 document.getElementById('noMatch').hidden=v>0||document.querySelectorAll('.card').length===0;saveState();}
restoreState();
"""


def _fmt_date(art, fmt):
    d = art.get("date")
    return d.astimezone(TZ_RO).strftime(fmt) if isinstance(d, datetime.datetime) else str(d)


def generate_cards_html(items):
    if not items:
        return '<p class="no-data">Nimic nou în intervalul analizat.</p>'
    cards = []
    for a in items[:MAX_WEB_ITEMS]:
        tag_badges = "".join(f'<span class="badge badge-tag {t}">{html.escape(TAG_LABEL[t])}</span>' for t in a["tags"])
        new = '<span class="badge badge-new">NOU</span>' if a.get("is_new") else ""
        if a.get("claim_status"):
            new += (f'<span class="badge badge-claim {a["claim_status"]}">'
                    f'{CLAIM_LABEL[a["claim_status"]]}</span>')
        also = a.get("also") or []
        also_badge = ""
        if also:
            names = ", ".join(sorted({(x.get("publisher") or x["source"]) for x in also}))
            also_badge = f'<span class="badge badge-tag" title="{html.escape("Și la: " + names)}">+{len(also)} surse</span>'
        cards.append(f"""
        <div class="card p-{a['primary']}" data-tags="{' '.join(a['tags'])}">
            <div class="card-header">
                <span class="source-tag">{html.escape(a['source'])}</span>{(' <span class="date-tag">· ' + html.escape(a['publisher']) + '</span>') if a.get('publisher') else ''}
                <span class="date-tag">{_fmt_date(a, '%d %b, %H:%M')}</span>
                {new}{tag_badges}{also_badge}
                <span class="badge badge-score">{a['risk_score']}</span>
            </div>
            <h3 class="card-title"><a href="{html.escape(a['link'])}" target="_blank" rel="noopener">{html.escape(a['title'])}</a></h3>
            <p class="card-desc">{html.escape(a['description'])}</p>
        </div>""")
    return "\n".join(cards)


def build_web_dashboard(items):
    c = counts(items)
    now_ro = datetime.datetime.now(TZ_RO).strftime("%d %b %Y, %H:%M (Ora RO)")
    tab = lambda tag, label: (f'<button class="tab-btn{" active" if tag == "all" else ""}" data-tag="{tag}" '
                              f'onclick="setTag(\'{tag}\', this)">{label} <span class="count">{c[tag]}</span></button>')
    stat = lambda cls, label, n: f'<div class="stat-card {cls}"><div class="stat-label">{label}</div><div class="stat-value">{n}</div></div>'

    page = f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Digest</title>
<meta name="color-scheme" content="dark light">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>{WEB_CSS}</style>
</head>
<body>
<div class="container">
  <header>
    <div class="head-row">
      <span class="status"><i aria-hidden="true"></i>{html.escape(SOURCES_LABEL)}</span>
      <button type="button" class="refresh-btn" onclick="refreshNow(this)" title="Reîncarcă pagina cu ultima versiune publicată"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg><span class="rf-label" aria-live="polite">Actualizează</span></button>
    </div>
    <h1>AI Digest</h1>
    <p class="last-update">Claude, Claude Code și restul lumii AI &middot; sincronizat la {now_ro}</p>
  </header>
  <div class="stats-grid">
    {stat('claude', 'Claude &amp; Claude Code', c['claude'])}
    {stat('tips', 'Tips &amp; Tricks', c['tips'])}
    {stat('tools', 'Unelte &amp; Release-uri', c['tools'])}
    {stat('news', 'Noutăți AI', c['news'])}
    {stat('breaches', 'Breșe &amp; scurgeri de date', c['breaches'])}
  </div>
  <div class="controls">
    <input type="search" id="searchInput" class="search-box" aria-label="Căutare" placeholder="Caută: claude code, mcp, hooks, agent..." oninput="filterCards()">
    <div class="tabs">
      {tab('all', 'Toate')}{tab('claude', 'Claude')}{tab('tips', 'Tips')}{tab('tools', 'Unelte')}{tab('news', 'Noutăți')}{tab('breaches', 'Breșe')}
    </div>
  </div>
  <div class="cards-grid" id="cardsGrid">
    {generate_cards_html(items)}
  </div>
  <p class="no-data" id="noMatch" hidden>Niciun rezultat pentru filtrul curent.</p>
  <footer class="sig"><span>Surse publice (blogurile laboratoarelor, release-uri GitHub, practicieni, presă tech), agregate și ierarhizate automat.</span><span>Actualizat automat la fiecare 3 ore</span></footer>
</div>
<script>{WEB_JS}</script>
</body>
</html>"""

    filename = "index.html"
    try:
        with open(filename, "w", encoding="utf-8") as f:
            f.write(page)
        return filename
    except OSError:
        fb = os.path.join(tempfile.gettempdir(), filename)
        with open(fb, "w", encoding="utf-8") as f:
            f.write(page)
        return fb


# ==========================================
# 2) EMAIL (tabele + stiluri inline, fără grid/flex/variabile CSS)
# ==========================================

EMAIL_SECTIONS = [("claude", "Claude & Claude Code", "#e8926f"),
                  ("breaches", "Breșe & scurgeri de date", "#f87171"),
                  ("tools", "Unelte & Release-uri", "#34d399"),
                  ("news", "Noutăți AI", "#60a5fa")]


def build_email_html(items):
    c = counts(items)
    parts = split_by_primary(items)
    now_ro = datetime.datetime.now(TZ_RO).strftime("%d %b %Y, %H:%M")
    top = items[0]["title"] if items else None
    pre = f"{c['all']} noutăți \u2022 {c['claude']} Claude \u2022 {c['tips']} tips" + (f" \u2014 {top}" if top else "")

    def badge(txt, bg):
        return (f'<span style="display:inline-block;white-space:nowrap;background-color:{bg};color:#fff;padding:3px 8px;'
                f'border-radius:4px;font-size:11px;font-weight:bold;margin:0 6px 4px 0;">{html.escape(txt)}</span>')

    def card(a, color):
        badges = badge(f"SCOR {a['risk_score']}", "#334155")
        if a.get("is_new"):
            badges += badge("NOU", "#10b981")
        if "tips" in a["tags"]:
            badges += badge("TIP", "#d97706")
        if a.get("claim_status"):
            badges += badge(CLAIM_LABEL[a["claim_status"]], "#b91c1c" if a["claim_status"] == "confirmed" else "#64748b")
        if a.get("romania"):
            badges += badge("ROMÂNIA", "#2563eb")
        return f"""
        <tr><td bgcolor="#1e293b" style="background-color:#1e293b;border:1px solid #334155;border-left:4px solid {color};border-radius:6px;padding:14px;">
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="table-layout:fixed;width:100%;">
            <tr><td style="font-size:12px;color:#94a3b8;padding-bottom:8px;word-break:break-word;"><strong style="color:#cbd5e1;">{html.escape(a['source'])}</strong> &bull; {_fmt_date(a, '%d %b, %H:%M')}</td></tr>
            <tr><td style="padding-bottom:8px;line-height:1.6;">{badges}</td></tr>
            <tr><td style="font-size:16px;font-weight:bold;padding-bottom:8px;line-height:1.4;word-break:break-word;"><a href="{html.escape(a['link'])}" target="_blank" style="color:#ffffff;text-decoration:none;">{html.escape(a['title'])}</a></td></tr>
            <tr><td style="font-size:14px;color:#94a3b8;line-height:1.5;word-break:break-word;">{html.escape(a['description'])}</td></tr>
          </table>
        </td></tr>
        <tr><td height="10" style="line-height:10px;font-size:10px;">&nbsp;</td></tr>"""

    def section(key, title, color):
        arts = parts[key]
        if not arts:
            return (f'<tr><td bgcolor="#1e293b" style="padding:12px 16px;background-color:#1e293b;color:#94a3b8;font-size:14px;border-radius:6px;">'
                    f'<strong>{html.escape(title)} (0):</strong> Nimic nou.</td></tr><tr><td height="12">&nbsp;</td></tr>')
        shown = arts[:MAX_EMAIL_PER_SECTION]
        more = (f'<tr><td style="font-size:13px;color:#94a3b8;padding:4px 0 12px;">+ încă {len(arts) - len(shown)} pe pagina web.</td></tr>'
                if len(arts) > len(shown) else "")
        head = (f'<tr><td style="padding-top:10px;padding-bottom:6px;"><span style="font-size:15px;font-weight:bold;color:{color};'
                f'text-transform:uppercase;">{html.escape(title)} ({len(arts)})</span></td></tr>')
        return head + "".join(card(a, color) for a in shown) + more

    tips = [a for a in items if "tips" in a["tags"]][:5]
    tips_block = ""
    if tips:
        lis = "".join(f'<li style="margin:0 0 6px;"><a href="{html.escape(a["link"])}" style="color:#fbbf24;">{html.escape(a["title"])}</a>'
                      f' <span style="color:#94a3b8;">&mdash; {html.escape(a["source"])}</span></li>' for a in tips)
        tips_block = (f'<tr><td bgcolor="#1e293b" style="background-color:#1e293b;border-left:4px solid #fbbf24;border-radius:6px;padding:14px;'
                      f'font-size:14px;color:#e2e8f0;line-height:1.5;"><strong style="color:#fbbf24;text-transform:uppercase;font-size:15px;">'
                      f'Tips &amp; Tricks ({c["tips"]})</strong><ul style="margin:8px 0 0;padding-left:18px;">{lis}</ul></td></tr>'
                      f'<tr><td height="12">&nbsp;</td></tr>')

    body = "".join(section(*s) for s in EMAIL_SECTIONS)
    return f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="dark light">
<title>AI Digest</title>
<style>
body,table,td,a{{-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%}}
body{{margin:0;padding:0;width:100%!important}}
@media only screen and (max-width:600px){{.email-container{{width:100%!important;max-width:100%!important}}.fluid-padding{{padding-left:14px!important;padding-right:14px!important}}}}
</style>
</head>
<body style="margin:0;padding:0;background-color:#0f172a;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#f8fafc;">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;line-height:1px;color:#0f172a;opacity:0;">{html.escape(pre)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#0f172a" style="background-color:#0f172a;">
<tr><td align="center" style="padding:20px 0;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" class="email-container" style="max-width:600px;width:100%;">
  <tr><td bgcolor="#1e293b" class="fluid-padding" style="padding:20px;background-color:#1e293b;border-radius:8px 8px 0 0;border-bottom:1px solid #334155;">
    <div style="font-size:20px;font-weight:bold;color:#ffffff;">AI Digest</div>
    <div style="font-size:13px;color:#94a3b8;padding-top:4px;">{now_ro} &bull; {html.escape(SOURCES_LABEL)}</div>
  </td></tr>
  <tr><td bgcolor="#1e293b" class="fluid-padding" style="background-color:#1e293b;padding:15px 20px;border-bottom:1px solid #334155;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>
      <td width="20%" align="center" style="font-size:11px;color:#94a3b8;text-transform:uppercase;">Claude<br><span style="font-size:18px;font-weight:bold;color:#e8926f;">{c['claude']}</span></td>
      <td width="20%" align="center" style="font-size:11px;color:#94a3b8;text-transform:uppercase;">Tips<br><span style="font-size:18px;font-weight:bold;color:#fbbf24;">{c['tips']}</span></td>
      <td width="20%" align="center" style="font-size:11px;color:#94a3b8;text-transform:uppercase;">Unelte<br><span style="font-size:18px;font-weight:bold;color:#34d399;">{c['tools']}</span></td>
      <td width="20%" align="center" style="font-size:11px;color:#94a3b8;text-transform:uppercase;">Noutăți<br><span style="font-size:18px;font-weight:bold;color:#60a5fa;">{c['news']}</span></td>
      <td width="20%" align="center" style="font-size:11px;color:#94a3b8;text-transform:uppercase;">Breșe<br><span style="font-size:18px;font-weight:bold;color:#f87171;">{c['breaches']}</span></td>
    </tr></table>
  </td></tr>
  <tr><td bgcolor="#0f172a" class="fluid-padding" style="padding:20px;background-color:#0f172a;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{tips_block}{body}</table>
  </td></tr>
  <tr><td bgcolor="#0f172a" align="center" style="padding:20px;text-align:center;font-size:12px;color:#64748b;background-color:#0f172a;border-top:1px solid #1e293b;">Generat automat de AI Digest v{VERSION}</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""


def build_plain_text(items):
    parts = split_by_primary(items)
    lines = [f"AI DIGEST ({SOURCES_LABEL.upper()})", "=" * 50, ""]
    for key, title, _ in EMAIL_SECTIONS:
        lines.append(f"-- {title.upper()} ({len(parts[key])}) --")
        if not parts[key]:
            lines.append("  (nimic nou)")
        for a in parts[key][:MAX_EMAIL_PER_SECTION]:
            tip = " [TIP]" if "tips" in a["tags"] else ""
            lines.append(f"  [{a['source']}]{tip} {a['title']} ({_fmt_date(a, '%d %b, %H:%M')})")
            lines.append(f"    {a['link']}")
        lines.append("")
    return "\n".join(lines)


def send_email(items):
    server, user = os.getenv("SMTP_SERVER"), os.getenv("SMTP_USER")
    pwd, to_raw = os.getenv("SMTP_PASSWORD"), os.getenv("EMAIL_TO")
    port = int(os.getenv("SMTP_PORT") or 587)
    if not all([server, user, pwd, to_raw]):
        print("[!] Variabilele SMTP nu sunt complet configurate. Email netrimis.")
        return False
    to = [x.strip() for x in to_raw.split(",") if x.strip()]
    if not to:
        return False
    msg = MIMEMultipart("alternative")
    msg["Subject"] = Header(f"AI Digest - {datetime.datetime.now(TZ_RO).strftime('%d %b %Y')}", "utf-8")
    msg["From"], msg["To"] = user, ", ".join(to)
    msg.attach(MIMEText(build_plain_text(items), "plain", "utf-8"))
    msg.attach(MIMEText(build_email_html(items), "html", "utf-8"))
    try:
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(server, port, timeout=15, context=ctx) as s:
                s.login(user, pwd)
                s.sendmail(user, to, msg.as_string())
        else:
            with smtplib.SMTP(server, port, timeout=15) as s:
                s.starttls(context=ctx)
                s.login(user, pwd)
                s.sendmail(user, to, msg.as_string())
        print("[+] Email trimis.")
        return True
    except Exception as e:
        print(f"[!] Eroare trimitere email: {e}")
        return False


def should_send_email(cache, now_ro):
    """Un singur email pe zi, la prima rulare de după 08:00 (ora RO)."""
    if os.getenv("FORCE_EMAIL", "false").lower() == "true":
        return True
    if cache.get("last_email_date") == now_ro.strftime("%Y-%m-%d"):
        return False
    return now_ro.hour >= 8


# ==========================================
# PUSH (ntfy) — doar știri noi despre Claude / Claude Code cu scor mare
# ==========================================

def _alert_id(a):
    return a["link"] if a["link"] != "#" else f"{a['source']}::{a['title']}"


def select_push_alerts(items, cache, now_utc):
    notified = cache.setdefault("notified", {})
    first_run = not notified and not cache.get("notified_seeded")
    # Push doar pentru articole Claude cu scor mare; release-urile (frecvente) și breșele nu declanșează notificări.
    cands = [a for a in items if a["primary"] == "claude" and a["risk_score"] >= NTFY_MIN_SCORE
             and not SOURCE_BY_NAME.get(a["source"], {}).get("release")]
    fresh = [a for a in cands if _alert_id(a) not in notified]
    for a in fresh:
        notified[_alert_id(a)] = now_utc.isoformat()
    for k in [k for k, v in notified.items() if _age_hours(v, now_utc) > LONG_WINDOW_HOURS]:
        del notified[k]
    cache["notified_seeded"] = True
    if first_run:
        print(f"[*] ntfy: prima rulare, {len(fresh)} articole marcate ca deja cunoscute (fără notificări).")
        return []
    return sorted(fresh, key=lambda a: a["risk_score"], reverse=True)


def send_push(alerts):
    topic = os.getenv("NTFY_TOPIC")
    if not topic or not alerts:
        return False
    server = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    sent = 0
    for a in alerts[:NTFY_MAX_PER_RUN]:
        payload = {"topic": topic, "title": a["source"][:100], "message": a["title"][:300],
                   "priority": 3, "tags": ["sparkles"]}
        if a["link"] != "#":
            payload["click"] = a["link"]
        try:
            req = urllib.request.Request(server, data=json.dumps(payload).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10):
                sent += 1
        except Exception as e:
            print(f"[!] Eroare ntfy: {type(e).__name__}: {e}")
    print(f"[+] ntfy: {sent} notificări trimise.")
    return sent > 0


# ==========================================
# EXPORT: Markdown + JSON (determinist, scriere atomică)
# ==========================================

EXPORT_DIR = "out"


def _atomic_write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _export_row(a):
    d = a.get("date")
    return {"title": a["title"], "link": a["link"], "source": a["source"], "publisher": a.get("publisher"),
            "primary": a["primary"], "tags": a["tags"], "score": a["risk_score"],
            "date": d.isoformat() if isinstance(d, datetime.datetime) else None,
            "claim_status": a.get("claim_status"), "romania": bool(a.get("romania")),
            "also": [{"source": x["source"], "publisher": x.get("publisher"), "link": x["link"]} for x in a.get("also", [])]}


def build_exports(items, generated_at=None):
    """Returnează (json_text, md_text). Ordinea e deterministă: scor desc, apoi link/titlu."""
    ordered = sorted(items, key=lambda a: (-a["risk_score"], a["link"], a["title"]))
    rows = [_export_row(a) for a in ordered]
    stamp = (generated_at or datetime.datetime.now(datetime.timezone.utc)).isoformat(timespec="seconds")
    payload = {"generated_at": stamp, "version": VERSION, "counts": counts(items), "items": rows}
    json_text = json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n"

    def line(r):
        pub = f" ({r['publisher']})" if r["publisher"] else ""
        more = f" — +{len(r['also'])} surse" if r["also"] else ""
        ro = " 🇷🇴" if r["romania"] else ""
        return f"- [{r['title']}]({r['link']}) — {r['source']}{pub}{ro}, scor {r['score']}{more}"

    md = [f"# AI Digest — {stamp}", ""]
    for key, label in (("claude", "Claude / Anthropic / Gemini"), ("tools", "Unelte"), ("news", "Noutăți")):
        sect = [r for r in rows if r["primary"] == key]
        if sect:
            md += [f"## {label} ({len(sect)})", ""] + [line(r) for r in sect[:40]] + [""]
    br = [r for r in rows if r["primary"] == "breaches"]
    md += [f"## Breșe și securitate ({len(br)})", ""]
    groups = (("Confirmate / alerte oficiale", lambda r: r["claim_status"] == "confirmed"),
              ("Revendicate de atacatori (NECONFIRMATE)", lambda r: r["claim_status"] == "claimed"),
              ("Necategorizate", lambda r: r["claim_status"] not in ("confirmed", "claimed")))
    for label, pred in groups:
        sect = [r for r in br if pred(r)]
        if sect:
            md += [f"### {label} ({len(sect)})", ""] + [line(r) for r in sect[:40]] + [""]
    return json_text, "\n".join(md) + "\n"


def build_sources_status():
    """Starea fiecărei surse din ultima rulare: ok / rezervă folosită / eroare (pentru depanare și monitorizare)."""
    rows = [{"name": n, "ok": bool(h.get("ok")), "status": h.get("status"), "fallback": h.get("fallback", 0)}
            for n, h in sorted(FEED_HEALTH.items())]
    return json.dumps({"sources": rows, "ok": sum(r["ok"] for r in rows), "total": len(rows),
                       "on_fallback": [r["name"] for r in rows if r["fallback"]],
                       "failed": [r["name"] for r in rows if not r["ok"]]}, ensure_ascii=False, indent=1) + "\n"


def write_exports(items, out_dir=EXPORT_DIR):
    _atomic_write(os.path.join(out_dir, "sources_status.json"), build_sources_status())
    j, m = build_exports(items)
    _atomic_write(os.path.join(out_dir, "digest_latest.json"), j)
    _atomic_write(os.path.join(out_dir, "digest_latest.md"), m)
    return out_dir


# ==========================================
# MAIN
# ==========================================

if __name__ == "__main__":
    print(f"[*] Rulare AI Digest v{VERSION}...")
    result = fetch_and_filter()
    items, run_cache = result["items"], result["cache"]
    path = build_web_dashboard(items)
    write_exports(items)
    c = counts(items)
    print(f"[+] Dashboard generat la {path}: {c['all']} articole (claude {c['claude']}, tips {c['tips']}, "
          f"tools {c['tools']}, news {c['news']}).")

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_ro = datetime.datetime.now(TZ_RO)
    send_push(select_push_alerts(items, run_cache, now_utc))
    if should_send_email(run_cache, now_ro):
        print("[*] Se trimite emailul zilnic...")
        if send_email(items):
            run_cache["last_email_date"] = now_ro.strftime("%Y-%m-%d")
    save_cache(run_cache)
