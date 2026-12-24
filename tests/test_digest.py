import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ai_digest as d  # noqa: E402
from ai_sources import SOURCES  # noqa: E402

NOW = datetime.datetime(2026, 12, 19, 12, 0, tzinfo=datetime.timezone.utc)
# fetch_single_feed compară cu ceasul real: o dată fixă ar face testele să pice după câteva zile.
RECENT = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)).strftime("%a, %d %b %Y %H:%M:%S GMT").encode()


def art(source, title, desc="", hours_ago=1):
    dt = NOW - datetime.timedelta(hours=hours_ago)
    return {"source": source, "title": title, "link": "https://example.com/" + title.replace(" ", "-"),
            "description": desc, "date": dt, "date_obj": dt, "date_unknown": False}


class SourcesTest(unittest.TestCase):
    def test_unique_names_and_urls(self):
        names = [s["name"] for s in SOURCES]
        urls = [s["url"] for s in SOURCES]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(urls), len(set(urls)))

    def test_all_urls_safe_and_priorities_valid(self):
        for s in SOURCES:
            self.assertTrue(d.is_safe_url(s["url"]), s["name"])
            self.assertTrue(0 <= s["priority"] <= 100, s["name"])


class ClassifyTest(unittest.TestCase):
    def test_claude_code_is_claude(self):
        a = art("Latent Space", "Claude Code gets subagents")
        self.assertTrue(d.classify(a, NOW))
        self.assertEqual(a["primary"], "claude")

    def test_tips_tag_from_title(self):
        a = art("DEV - Claude Code", "10 tips for Claude Code hooks")
        d.classify(a, NOW)
        self.assertIn("tips", a["tags"])
        self.assertEqual(a["primary"], "claude")

    def test_generic_source_filtered_without_ai(self):
        a = art("Hacker News (prima pagină)", "iPhone case review", "A new case for the phone")
        self.assertFalse(d.classify(a, NOW))

    def test_version_only_post_dropped(self):
        self.assertFalse(d.classify(art("Simon Willison", "datasette-foo 0.1a1"), NOW))

    def test_official_beats_community_post(self):
        official = art("Anthropic News", "Introducing Claude Opus 5.5")
        community = art("DEV - Claude Code", "Tips for Claude Code workflow")
        d.classify(official, NOW)
        d.classify(community, NOW)
        self.assertGreater(official["risk_score"], community["risk_score"])


class BreachTest(unittest.TestCase):
    def test_breach_source_goes_to_breaches(self):
        a = art("DataBreaches.net", "Acme Corp confirms data breach affecting customers")
        self.assertTrue(d.classify(a, NOW))
        self.assertEqual(a["primary"], "breaches")
        self.assertEqual(a["claim_status"], "confirmed")

    def test_ransomware_live_is_claimed_and_romania_boosted(self):
        src = "Ransomware.live - victime revendicate"
        ro = art(src, "Firma SRL — revendicat de Akira (RO)")
        ro["country"] = "RO"
        us = art(src, "Acme LLC — revendicat de Akira (US)")
        us["country"] = "US"
        d.classify(ro, NOW)
        d.classify(us, NOW)
        self.assertEqual(ro["claim_status"], "claimed")
        self.assertTrue(ro["romania"])
        self.assertGreater(ro["risk_score"], us["risk_score"])

    def test_hibp_is_confirmed(self):
        a = art("Have I Been Pwned - breșe noi", "Fnatic - 269,727 breached accounts")
        d.classify(a, NOW)
        self.assertEqual(a["claim_status"], "confirmed")

    def test_breach_filter_drops_unrelated_the_record(self):
        self.assertFalse(d.classify(art("The Record - breșe", "Italy passes social media bill"), NOW))
        self.assertTrue(d.classify(art("The Record - breșe", "Agency hacked, data stolen"), NOW))

    def test_ai_article_with_breach_in_title_gets_extra_tag(self):
        a = art("TechCrunch - AI", "AI startup confirms data breach after leaked keys")
        d.classify(a, NOW)
        self.assertIn("breaches", a["tags"])
        self.assertNotEqual(a["primary"], "breaches")

    def test_counts_ignore_auxiliary_tags(self):
        a = art("Ransomware.live - victime revendicate", "X — revendicat de Y (RO)")
        a["country"] = "RO"
        d.classify(a, NOW)
        c = d.counts([a])
        self.assertEqual(c["breaches"], 1)
        self.assertNotIn("romania", c)

    def test_ransomware_title_html_escaped_in_page(self):
        a = art("Ransomware.live - victime revendicate", "<b>x</b> — revendicat de Y")
        d.classify(a, NOW)
        self.assertNotIn("<b>x</b>", d.generate_cards_html([a]))


class RomanianAndGnewsTest(unittest.TestCase):
    def test_combined_sources_unique_and_safe(self):
        names = [x["name"] for x in d.SOURCES]
        urls = [x["url"] for x in d.SOURCES]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(urls), len(set(urls)))
        for x in d.SOURCES:
            self.assertTrue(d.is_safe_url(x["url"]), x["name"])

    def test_ro_ai_filter_keeps_ai_and_drops_you_have(self):
        keep = art("Digi24 - Sci-Tech", "Inteligența artificială schimbă piața muncii din România")
        self.assertTrue(d.classify(keep, NOW))
        keep2 = art("Digi24 - Sci-Tech", "Ministerul lansează o platformă bazată pe AI")
        self.assertTrue(d.classify(keep2, NOW))
        drop = art("Digi24 - Sci-Tech", "Ai grijă ce faci în vacanță", "ai nevoie de asigurare")
        self.assertFalse(d.classify(drop, NOW))

    def test_ro_breach_filter_and_romania_flag(self):
        a = art("Atacuri cibernetice în România (Google News)", "Atac cibernetic asupra unui spital din România")
        self.assertTrue(d.classify(a, NOW))
        self.assertEqual(a["primary"], "breaches")
        self.assertTrue(a["romania"])
        b = art("Atacuri cibernetice în România (Google News)", "Meci de fotbal diseară")
        self.assertFalse(d.classify(b, NOW))

    def test_gnews_title_is_cleaned_and_deduped_by_title(self):
        xml = (b"<rss><channel><item><title>Un atac mare - Hotnews</title><link>https://news.google.com/rss/articles/x</link>"
               b"<pubDate>" + RECENT + b"</pubDate></item></channel></rss>")
        src = {"name": "G", "url": "https://news.google.com/rss/search?q=x", "priority": 40, "gnews": True}
        orig = d._fetch
        d._fetch = lambda *a, **k: (xml, None, None, 200)
        try:
            arts = d.fetch_single_feed(src, {})
        finally:
            d._fetch = orig
        self.assertEqual(arts[0]["title"], "Un atac mare")
        self.assertEqual(arts[0]["publisher"], "Hotnews")

    def test_gzip_body_is_decompressed(self):
        import gzip
        raw = b"<rss><channel></channel></rss>"
        self.assertEqual(d._maybe_gunzip(gzip.compress(raw), None), raw)
        self.assertEqual(d._maybe_gunzip(raw, None), raw)


class ClusterAndExportTest(unittest.TestCase):
    def _a(self, src, title, score, hours=1):
        a = art(src, title, hours_ago=hours)
        d.classify(a, NOW)
        a["risk_score"] = score
        return a

    def test_same_incident_from_two_sources_is_clustered(self):
        a = self._a("BleepingComputer", "Quest Diagnostics breach exposes health data of 2.45 million patients", 90)
        b = self._a("The Record - breșe", "Quest Diagnostics data breach exposes health data of 2.45 million", 70)
        out = d.cluster_items([a, b])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["also"][0]["source"], "The Record - breșe")

    def test_different_topics_and_releases_not_clustered(self):
        a = self._a("BleepingComputer", "Quest Diagnostics breach exposes health data of patients", 90)
        b = self._a("BleepingComputer", "Booking.com warns of third-party breach exposing ID verification data", 80)
        self.assertEqual(len(d.cluster_items([a, b])), 2)
        r1 = self._a("Claude Code - Release-uri", "Claude Code v2.1.350 fixes hooks permission prompt bug", 90)
        r2 = self._a("Claude Code - Release-uri", "Claude Code v2.1.351 fixes hooks permission prompt bug", 80)
        r1["link"] += "1"
        self.assertEqual(len(d.cluster_items([r1, r2])), 2)

    def test_export_deterministic_and_splits_claimed_from_confirmed(self):
        x = self._a("Ransomware.live - victime revendicate", "Acme Corp", 60)
        x["title"] = "Acme — revendicat de Lockbit"
        x["victim"] = "Acme"
        d.classify(x, NOW)
        y = self._a("Have I Been Pwned - breșe noi", "Foo breach affects 1 million accounts", 80)
        stamp = NOW
        j1, m1 = d.build_exports([x, y], stamp)
        j2, m2 = d.build_exports([y, x], stamp)
        self.assertEqual((j1, m1), (j2, m2))
        self.assertLess(m1.index("Confirmate"), m1.index("NECONFIRMATE"))
        import json as _j
        self.assertEqual(_j.loads(j1)["counts"]["breaches"], 2)

    def test_atomic_write(self):
        import tempfile as _t
        with _t.TemporaryDirectory() as td:
            j, m = d.build_exports([], NOW)
            d._atomic_write(os.path.join(td, "o", "x.json"), j)
            self.assertTrue(os.path.exists(os.path.join(td, "o", "x.json")))
            self.assertEqual([f for f in os.listdir(os.path.join(td, "o")) if f.endswith(".tmp")], [])


class FallbackTest(unittest.TestCase):
    XML = (b"<rss><channel><item><title>Hello world post</title><link>https://example.com/p</link>"
           b"<pubDate>" + RECENT + b"</pubDate></item></channel></rss>")

    def _run(self, src, responses):
        calls = []

        def fake(url, headers, timeout):
            calls.append(url)
            r = responses[url]
            if isinstance(r, Exception):
                raise r
            return r, None, None, 200
        orig = d._fetch
        d._fetch = fake
        d.FEED_HEALTH.clear()
        try:
            arts = d.fetch_single_feed(src, {})
        finally:
            d._fetch = orig
        return arts, calls

    def test_fallback_used_when_primary_blocked(self):
        import urllib.error
        src = {"name": "S", "url": "https://a.example/feed", "priority": 50, "fallbacks": ["https://b.example/feed"]}
        arts, calls = self._run(src, {"https://a.example/feed": urllib.error.HTTPError("u", 403, "Forbidden", {}, None),
                                       "https://b.example/feed": self.XML})
        self.assertEqual(len(arts), 1)
        self.assertEqual(calls[0], "https://a.example/feed")
        self.assertTrue(d.FEED_HEALTH["S"]["ok"])
        self.assertEqual(d.FEED_HEALTH["S"]["fallback"], 1)

    def test_google_news_fallback_cleans_title(self):
        gn = "https://news.google.com/rss/search?q=site:x.com"
        xml = self.XML.replace(b"Hello world post", b"Hello world post - Publisher X")
        src = {"name": "S2", "url": "https://a.example/feed", "priority": 50, "fallbacks": [gn]}
        import urllib.error
        arts, _ = self._run(src, {"https://a.example/feed": urllib.error.URLError("x"), gn: xml})
        self.assertEqual(arts[0]["title"], "Hello world post")
        self.assertEqual(arts[0]["publisher"], "Publisher X")

    def test_all_fail_returns_cache_not_crash(self):
        import urllib.error
        src = {"name": "S3", "url": "https://a.example/feed", "priority": 50, "fallbacks": ["https://b.example/feed"]}
        arts, calls = self._run(src, {"https://a.example/feed": urllib.error.URLError("x"),
                                       "https://b.example/feed": urllib.error.URLError("y")})
        self.assertEqual(arts, [])
        self.assertEqual(len(calls) >= 2, True)
        self.assertFalse(d.FEED_HEALTH["S3"]["ok"])

    def test_configured_fallbacks_are_safe_and_unique(self):
        seen = {s["url"] for s in d.SOURCES}
        for s in d.SOURCES:
            for u in s.get("fallbacks", []):
                self.assertTrue(d.is_safe_url(u), s["name"])
                self.assertNotIn(u, seen - {s["url"]}, s["name"])


class HelpersTest(unittest.TestCase):
    def test_ssrf_blocked(self):
        for u in ("http://localhost/x", "http://127.0.0.1/", "http://192.168.1.1/", "file:///etc/passwd", "#"):
            self.assertFalse(d.is_safe_url(u), u)

    def test_normalize_strips_tracking(self):
        self.assertEqual(d.normalize_url("https://Example.com/a/?utm_source=x&id=2"), "https://example.com/a?id=2")

    def test_parse_dates(self):
        for s in ("Fri, 18 Dec 2026 19:10:24 +0000", "2026-12-18T19:10:24Z", "2026-12-17T09:36:00-05:00",
                  "Thu, 17 Dec 2026 00:30:37 GMT", "2026-12-19T06:07:31.29696+00:00"):
            self.assertIsNotNone(d.parse_pub_date(s), s)
        self.assertIsNone(d.parse_pub_date("nu e o dată"))

    def test_atom_link_prefers_alternate(self):
        import xml.etree.ElementTree as ET
        e = ET.fromstring('<entry xmlns="http://www.w3.org/2005/Atom"><link rel="self" href="https://x/self"/>'
                          '<link rel="alternate" href="https://x/page"/></entry>')
        self.assertEqual(d._entry_link(e), "https://x/page")


class RenderTest(unittest.TestCase):
    def test_html_escapes_and_renders(self):
        a = art("Anthropic News", "<script>alert(1)</script> Claude", "desc & more")
        d.classify(a, NOW)
        page = d.build_email_html([a])
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("Claude", d.build_plain_text([a]))


if __name__ == "__main__":
    unittest.main()
