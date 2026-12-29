"""Check the shared series entries, landing page and article navigation."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("hugo"), "Run under mise exec to provide Hugo")
class SeriesTests(unittest.TestCase):
    def test_reading_order_and_unpublished_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)

            def put(path, body):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(body)

            put("hugo.toml", '''
baseURL = "https://example.org/"
[taxonomies]
series = "series"
''')
            # Use the real series templates with minimal stand-ins for the theme.
            for path in (ROOT / "layouts/partials/series").glob("*.html"):
                put(path.relative_to(ROOT), path.read_text())
            put("layouts/series/term.html", (ROOT / "layouts/series/term.html").read_text())
            put("layouts/_default/baseof.html", '{{ block "main" . }}{{ end }}')
            put("layouts/_default/single.html", '{{ define "main" }}{{ partial "series/series_base.html" . }}{{ end }}')
            put("layouts/partials/article-link/simple.html", '<a href="{{ .RelPermalink }}">{{ .Title }}</a>')
            for partial in ("article-meta/term", "breadcrumbs", "hero/basic"):
                put(f"layouts/partials/{partial}.html", "")
            put("i18n/en.yaml", (ROOT / "i18n/en.yaml").read_text() + '''
article:
  part: Part
  part_of_series: Part of a series
  this_article: This article
''')
            # Display title differs from the taxonomy name; dates are deliberately
            # the opposite of the editorial order.
            put("content/series/guide/_index.md", '+++\ntitle = "The Guide"\n+++\n')
            posts = [
                ("first", "First lesson", 1, "2024-01-01", ""),
                ("second", "Second lesson", 2, "2025-01-01", ""),
                ("draft", "Draft lesson", 3, "2025-01-01", "draft = true"),
                ("scheduled", "Scheduled lesson", 4, "2025-01-01", "publishDate = 2027-01-01"),
                ("book", "Book announcement", 5, "2025-02-01", "series_supplement = true"),
            ]
            for slug, title, order, date, extra in posts:
                put(f"content/post/{slug}/index.md",
                    f'+++\ntitle = "{title}"\nseries = ["Guide"]\nseries_order = {order}\ndate = {date}\n{extra}\n+++\nPrivate body')

            for preview in (False, True):
                dest = site / ("preview" if preview else "public")
                flags = ["--buildDrafts", "--buildFuture"] if preview else []
                subprocess.run(["hugo", "--source", str(site), "--destination", str(dest),
                                "--clock", "2026-12-28T12:00:00-06:00", *flags],
                               check=True, capture_output=True, text=True)
                landing = (dest / "series/guide/index.html").read_text()
                nav = (dest / "post/first/index.html").read_text()
                for page in (landing, nav):
                    self.assertLess(page.index("Second lesson"), page.index("Draft lesson"))
                    self.assertLess(page.index("Draft lesson"), page.index("Scheduled lesson"))
                    self.assertLess(page.index("Scheduled lesson"), page.index("Additional resources"))
                    self.assertLess(page.index("Additional resources"), page.index("Book announcement"))
                    for slug in ("draft", "scheduled"):
                        self.assertEqual(f'href="/post/{slug}/"' in page, preview)
                        self.assertEqual((dest / f"post/{slug}/index.html").exists(), preview)
                    self.assertEqual(page.count("Upcoming"), 0 if preview else 2)
                self.assertLess(landing.index("First lesson"), landing.index("Second lesson"))
                self.assertIn("Part 1 · Start here", landing)
                self.assertNotIn("Part 5", landing)
                self.assertNotIn("Part 5", nav)
