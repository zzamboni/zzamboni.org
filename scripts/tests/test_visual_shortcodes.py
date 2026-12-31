"""Render the site-local topic directory and reusable card shortcodes."""

from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Elements(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.elements = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def attrs(self, tag, cls=None):
        return [
            attrs for name, attrs in self.elements
            if name == tag and (cls is None or cls in attrs.get("class", "").split())
        ]


@unittest.skipUnless(shutil.which("hugo"), "Run under mise exec to provide Hugo")
class VisualShortcodeTests(unittest.TestCase):
    def test_directory_and_action_cards(self):
        with tempfile.TemporaryDirectory(prefix="zzamboni-visual-shortcodes-") as tmp:
            site = Path(tmp)

            def put(path, text):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)

            def copy(path, source=None):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / (source or path), target)

            put("hugo.toml", 'baseURL = "https://example.org/"\n'
                '[markup.goldmark.renderer]\nunsafe = true\n'
                '[params.taxonomy]\nshowTermCount = true\n')
            put("layouts/_default/single.html", "{{ .Content }}")
            put("layouts/_default/list.html", "{{ .Content }}")
            put("layouts/partials/icon.html", '<span data-test-icon="{{ . }}"></span>')
            copy("layouts/partials/term-link/text.html",
                 "themes/blowfish/layouts/partials/term-link/text.html")
            # Newer Blowfish versions format taxonomy counts through this
            # helper; older releases print the count directly.
            helper = "layouts/partials/functions/format-number.html"
            upstream_helper = f"themes/blowfish/{helper}"
            if (ROOT / upstream_helper).is_file():
                copy(helper, upstream_helper)
            for name in ("column", "feature", "feature-grid", "shortcut", "scriptable", "tagcloud"):
                copy(f"layouts/shortcodes/{name}.html")
            for name in ("action-card", "image-source"):
                copy(f"layouts/partials/shortcodes/{name}.html")
            copy("i18n/en.yaml")
            copy("assets/img/scriptable-app-icon.jpg")
            svg = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"/>'
            put("assets/img/logo.svg", svg)
            put("static/static-only.svg", svg)
            put("content/cards/bundle.svg", svg)
            put("content/tags/_index.md", '+++\ntitle = "Tags"\n+++\n{{< tagcloud >}}')
            put("content/cards/index.md", """+++
title = "Cards"
tags = ["emacs", "orgmode", "photos", "zznippets", "linky"]
+++
{{< feature-grid columns="2" >}}
{{< shortcut title="Install" url="https://www.icloud.com/shortcuts/123" image="bundle.svg" />}}
{{< scriptable title="Widget" title2="Example" url="https://example.org/pinned/v1/widget.scriptable?x=1" image="/img/logo.svg" />}}
{{< /feature-grid >}}

{{< feature-grid columns="4" >}}
{{< column >}}Plain column{{< /column >}}
{{< feature title="Static" image="/static-only.svg" url="https://example.org/" >}}Feature body{{< /feature >}}
{{< feature title="Remote" image="https://example.org/picture.svg" />}}
{{< scriptable title="Repository" url="https://example.org/project" />}}
{{< /feature-grid >}}
""")
            put("content/other.md", '+++\ntitle = "Other"\ntags = ["photos", "zznippets"]\n+++\nMore posts.')
            result = subprocess.run(["hugo", "--source", str(site)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            tags = (site / "public/tags/index.html").read_text()
            tree = Elements(tags)
            directory = tree.attrs("details", "topic-index__all")
            self.assertEqual(len(directory), 1)
            self.assertIn("open", directory[0])  # No-JS fallback.
            self.assertIn("hidden", tree.attrs("div", "topic-index__filter")[0])
            entries = [a["data-topic-name"].split()[0] for a in tree.attrs("li")
                       if "data-topic-item" in a]
            self.assertEqual(entries, ["emacs", "linky", "orgmode", "photos", "zznippets"])
            popular = tags.split('class="topic-index__popular"', 1)[1].split("</section>", 1)[0]
            for term in ("photos", "zznippets", "linky"):
                self.assertNotIn(f'/tags/{term}/', popular)
                self.assertIn(f'href="/tags/{term}/"', tags)
            for term in ("emacs", "orgmode"):
                self.assertIn(f'/tags/{term}/', popular)
            self.assertIn("5 tags", tags)
            self.assertIn('data-topic-alphabet', tags)

            cards = (site / "public/cards/index.html").read_text()
            tree = Elements(cards)
            self.assertEqual(len(tree.attrs("div", "feature-grid--2")), 1)
            self.assertEqual(len(tree.attrs("div", "feature-grid--4")), 1)
            links = [a["href"] for a in tree.attrs("a", "shortcut-card")]
            self.assertEqual(links, [
                "https://www.icloud.com/shortcuts/123",
                "https://example.org/pinned/v1/widget.scriptable?x=1",
                "https://example.org/project",
            ])
            image_sources = [a["src"] for a in tree.attrs("img")]
            for src in ("/cards/bundle.svg", "/img/logo.svg", "/img/scriptable-app-icon.jpg",
                        "/static-only.svg", "https://example.org/picture.svg"):
                self.assertIn(src, image_sources)
            self.assertEqual(len(tree.attrs("img", "scriptable-card__badge")), 1)
            for label in ("Get Shortcut", "Download Scriptable script", "View Scriptable script",
                          "Plain column", "Feature body", "Example"):
                self.assertIn(label, cards)
