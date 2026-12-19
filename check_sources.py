#!/usr/bin/env python3
"""
Verificare periodică a surselor: răspund? sunt XML valid? sunt proaspete (după tipul sursei)?

  python check_sources.py            # raport în consolă; cod de ieșire 1 dacă există surse defecte
  python check_sources.py --json out.json

Praguri „învechit” diferențiate:
  release / changelog (release=True)      > 60 zile
  surse zilnice (fără „long”)               > 7 zile
  bloguri / newslettere (long=True)         > 120 zile
  suprascriere per sursă: "max_age_days"
Tipuri de eroare: HTTP (cod), RETEA (timeout/DNS), NU_E_XML (HTML/blocat pe User-Agent – nu neapărat moartă),
XML_INVALID, GOL (0 intrări), INVECHIT.
"""
import datetime
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

from ai_digest import ET, SOURCES, VERSION, _fetch, is_safe_url

TIMEOUT = 20
UA = f"Mozilla/5.0 (compatible; AIDigest/{VERSION} source-check)"


def _date(txt):
    txt = (txt or "").strip()
    try:
        return parsedate_to_datetime(txt)
    except Exception:
        pass
    try:
        d = datetime.datetime.fromisoformat(txt.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def max_age_days(src):
    if src.get("max_age_days"):
        return src["max_age_days"]
    if src.get("release"):
        return 60
    return 120 if src.get("long") else 7


def check(src, attempts=3):
    """Verifică principalul și, la nevoie, rezervele. DEGRADAT = principalul pică, dar o rezervă funcționează."""
    res = _check_url(src, attempts)
    if res["status"] in ("OK", "INVECHIT", "URL_NESIGUR") or not src.get("fallbacks"):
        return res
    for i, fb in enumerate(src["fallbacks"], 1):
        r2 = _check_url({**src, "url": fb}, attempts)
        if r2["status"] in ("OK", "INVECHIT"):
            return {**res, "status": "DEGRADAT", "detail": f"principal: {res['status']} {res['detail']}; rezerva #{i} OK ({r2['detail']})"}
    return res


def _check_url(src, attempts=3):
    """Unele servere sunt intermitente (răspuns trunchiat / gzip): declarăm problemă doar dacă persistă."""
    r = None
    for _ in range(attempts):
        r = _check_once(src)
        if r["status"] in ("OK", "INVECHIT", "URL_NESIGUR"):
            break
    return r


def _check_once(src):
    r = {"name": src["name"], "url": src["url"], "status": "OK", "detail": ""}
    if not is_safe_url(src["url"]):
        return {**r, "status": "URL_NESIGUR"}
    try:
        # Aceeași funcție de descărcare ca în aplicație: verificăm exact ce vede aplicația.
        body, _etag, _lm, _st = _fetch(src["url"], {"User-Agent": UA, "Accept": "application/atom+xml, application/rss+xml, application/xml, */*"}, TIMEOUT)
    except urllib.error.HTTPError as e:
        return {**r, "status": "HTTP", "detail": str(e.code)}
    except Exception as e:
        return {**r, "status": "RETEA", "detail": type(e).__name__}
    try:
        root = ET.fromstring(body)
    except Exception:
        head = body.lstrip()[:200].lower()
        return {**r, "status": "NU_E_XML" if b"<html" in head or b"<!doctype html" in head else "XML_INVALID"}
    items = [e for e in root.iter() if e.tag.split("}")[-1] in ("item", "entry")]
    if not items:
        return {**r, "status": "GOL"}
    dates = []
    for e in items:
        for c in e:
            if c.tag.split("}")[-1] in ("pubDate", "published", "updated", "date"):
                d = _date(c.text)
                if d:
                    dates.append(d)
                    break
    r["detail"] = f"{len(items)} intrări"
    if dates:
        age = (datetime.datetime.now(datetime.timezone.utc) - max(dates)).total_seconds() / 86400
        r["age_days"] = round(age, 1)
        r["detail"] += f", ultima acum {age:.1f} zile"
        if age > max_age_days(src):
            r["status"] = "INVECHIT"
    else:
        r["detail"] += ", fără date în feed"
    return r


def main():
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(check, SOURCES))
    degraded = [r for r in res if r["status"] == "DEGRADAT"]
    bad = [r for r in res if r["status"] not in ("OK", "DEGRADAT")]
    print(f"Surse verificate: {len(res)} | OK: {len(res) - len(bad) - len(degraded)} | pe rezervă: {len(degraded)} | probleme: {len(bad)}")
    for r in degraded:
        print(f"  [DEGRADAT] {r['name']}: {r['detail']}")
    for r in sorted(bad, key=lambda r: r["status"]):
        print(f"  [{r['status']}] {r['name']} {r['detail']}\n      {r['url']}")
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
