"""Test end-to-end pe fluxul întreg fetch_and_filter, cu rețea simulată și stare temporară."""
import datetime
import json
import os
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ai_digest as d  # noqa: E402

NOW = datetime.datetime.now(datetime.timezone.utc)


def rss(*items):
    def one(t, desc="", link=None, hours=1):
        pub = (NOW - datetime.timedelta(hours=hours)).strftime("%a, %d %b %Y %H:%M:%S +0000")
        return (f"<item><title>{t}</title><link>{link or 'https://ex.com/' + t.replace(' ', '-')}</link>"
                f"<description>{desc}</description><pubDate>{pub}</pubDate></item>")
    return ("<rss><channel>" + "".join(one(*i) for i in items) + "</channel></rss>").encode()


SRC = [
    {"name": "Lab", "url": "https://lab.example/feed", "priority": 90, "hint": "claude"},
    {"name": "RO", "url": "https://ro.example/feed", "priority": 50, "filter": "ai_ro"},
    {"name": "Breach", "url": "https://br.example/feed", "priority": 80, "hint": "breaches", "status": "claimed"},
    {"name": "Blocked", "url": "https://blocked.example/feed", "priority": 60,
     "fallbacks": ["https://news.google.com/rss/search?q=site:blocked.example"]},
    {"name": "Dead", "url": "https://dead.example/feed", "priority": 40},
]
FEEDS = {
    "https://lab.example/feed": rss(("Claude Code adds subagents", "new feature for agents")),
    "https://ro.example/feed": rss(("Inteligența artificială în spitale", "un proiect nou"), ("Meci de fotbal", "ai grijă ce faci")),
    "https://br.example/feed": rss(("Acme Corp data breach exposes 2 million records", "confirmed by the company")),
    "https://news.google.com/rss/search?q=site:blocked.example": rss(("Post from blocked site - Blocked Pub", "")),
}


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.orig = (d.SOURCES, d.SOURCE_BY_NAME, d.CACHE_FILENAME, d._fetch_unlimited)
        d.SOURCES = SRC
        d.SOURCE_BY_NAME = {s["name"]: s for s in SRC}
        d.CACHE_FILENAME = os.path.join(tempfile.mkdtemp(), "cache.json")
        d.FEED_HEALTH.clear()

        def fake(url, headers, timeout):
            if url.startswith("https://blocked.example"):
                raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
            if url not in FEEDS:
                raise urllib.error.URLError("dead")
            return FEEDS[url], None, None, 200
        d._fetch_unlimited = fake

    def tearDown(self):
        d.SOURCES, d.SOURCE_BY_NAME, d.CACHE_FILENAME, d._fetch_unlimited = self.orig

    def test_full_run(self):
        res = d.fetch_and_filter()
        titles = {a["title"]: a for a in res["items"]}
        self.assertIn("Claude Code adds subagents", titles)
        self.assertEqual(titles["Claude Code adds subagents"]["primary"], "claude")
        self.assertIn("Inteligența artificială în spitale", titles)       # filtrul RO păstrează AI
        self.assertNotIn("Meci de fotbal", titles)                        # „ai grijă” nu e AI
        self.assertEqual(titles["Acme Corp data breach exposes 2 million records"]["claim_status"], "claimed")
        self.assertIn("Post from blocked site", titles)                   # rezerva Google News a salvat sursa
        self.assertEqual(titles["Post from blocked site"]["publisher"], "Blocked Pub")
        h = d.FEED_HEALTH
        self.assertTrue(h["Blocked"]["ok"] and h["Blocked"]["fallback"] == 1)
        self.assertFalse(h["Dead"]["ok"])

    def test_state_persisted_and_exports_valid(self):
        res = d.fetch_and_filter()
        self.assertTrue(os.path.exists(d.CACHE_FILENAME))
        with open(d.CACHE_FILENAME, encoding="utf-8") as f:
            state = json.load(f)
        self.assertEqual(state["feed_health"]["total"], len(SRC))
        j, m = d.build_exports(res["items"], NOW)
        self.assertEqual(json.loads(j)["counts"]["all"], len(res["items"]))
        st = json.loads(d.build_sources_status())
        self.assertEqual(st["failed"], ["Dead"])
        self.assertEqual(st["on_fallback"], ["Blocked"])
        page = d.build_web_dashboard(res["items"])
        self.assertTrue(os.path.exists(page))


class HostLimitTest(unittest.TestCase):
    def test_same_semaphore_per_host_and_limits(self):
        h1, s1 = d._host_sem("https://github.com/a/releases.atom")
        h2, s2 = d._host_sem("https://github.com/b/releases.atom")
        self.assertIs(s1, s2)
        self.assertEqual(h1, "github.com")
        self.assertIsNot(d._host_sem("https://other.example/x")[1], s1)


class DashboardRefreshButtonTest(unittest.TestCase):
    def test_manual_refresh_button_in_page(self):
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)                     # build_web_dashboard scrie index.html în directorul curent
            try:
                with open(d.build_web_dashboard([]), encoding="utf-8") as f:
                    page = f.read()
            finally:
                os.chdir(cwd)
        self.assertEqual(page.count('class="refresh-btn"'), 1)
        self.assertIn('onclick="refreshNow(this)"', page)
        self.assertIn("function refreshNow(", page)


if __name__ == "__main__":
    unittest.main()
