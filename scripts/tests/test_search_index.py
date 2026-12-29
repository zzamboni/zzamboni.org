"""Render the site's Blowfish search index with representative content."""
from html import unescape
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("hugo"), "Run under mise exec to provide Hugo")
class SearchIndexTests(unittest.TestCase):
    def test_generic_indexes_and_display_excerpts(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)

            def put(path, text):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)

            put("hugo.toml", '''baseURL = "https://example.org/"
[taxonomies]
tag = "tags"
category = "categories"
author = "authors"
series = "series"
[outputs]
home = ["HTML", "JSON", "RSS"]
''')
            put("layouts/_default/index.json", (ROOT / "layouts/_default/index.json").read_text())
            put("layouts/_default/single.html", "{{ .Content }}")
            put("layouts/_default/list.html", "{{ .Content }}")
            put("content/_index.md", '+++\ntitle = "Homepage"\n+++\nWelcome')
            put("content/post/_index.md", '+++\ntitle = "Blog"\n+++\nBlog listing')
            put("content/tags/_index.md", '+++\ntitle = "Tags"\n+++\nAll the tags in the world')
            put("content/series/_index.md", '+++\ntitle = "Series"\n+++\nCurated reading lists')
            put("content/series/tutorial/_index.md", '+++\ntitle = "Tutorial"\n+++\nLearn step by step')
            put("content/about.md", '+++\ntitle = "About"\n+++\nA personal introduction')
            long_summary = "This is a long excerpt about programming and automation. " * 20
            put("content/post/lesson.md", '+++\ntitle = "Lesson"\n'
                'tags = ["Automation"]\nseries = ["Tutorial"]\n'
                f'summary = {json.dumps(long_summary)}\n+++\n'
                "The full article contains the unique keyword xyzzy beyond its excerpt.")
            put("content/post/hidden.md", '+++\ntitle = "Hidden"\nexcludeFromSearch = true\n+++\nHidden')
            put("content/post/draft.md", '+++\ntitle = "Draft"\ndraft = true\n+++\nDraft')
            subprocess.run(["hugo", "--source", str(site)], check=True, capture_output=True, text=True)
            public = site / "public"
            index = {entry["permalink"]: entry for entry in json.loads((public / "index.json").read_text())}
            for page in ("/", "/post/", "/tags/", "/categories/", "/authors/", "/post/hidden/", "/post/draft/"):
                self.assertNotIn(page, index)
            for page in ("/about/", "/series/", "/series/tutorial/", "/tags/automation/", "/post/lesson/"):
                self.assertIn(page, index)
            self.assertTrue((public / "tags/index.html").exists())
            self.assertIn("https://example.org/tags/", (public / "sitemap.xml").read_text())
            lesson = index["/post/lesson/"]
            excerpt = unescape(lesson["summary"])
            self.assertLessEqual(len(excerpt), 221)
            self.assertTrue(excerpt.endswith("…"))
            self.assertIn("xyzzy", lesson["content"])
            self.assertNotIn("xyzzy", excerpt)
