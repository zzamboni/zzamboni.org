"""Exercise the Hugo/Blowfish social-image resolver with representative content."""
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]


class SocialMeta(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            attrs = dict(attrs)
            name = attrs.get("property") or attrs.get("name")
            if name:
                self.tags.setdefault(name, []).append(attrs.get("content"))


@unittest.skipUnless(shutil.which("hugo"), "Run under mise exec to provide Hugo")
class SocialImageTests(unittest.TestCase):
    def test_image_priority_and_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)

            def put(path, content):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content)

            def copy(source, path):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / source, target)

            put("hugo.toml", '''baseURL = "https://example.org/"
[params]
images = ["branding/default.png"]
''')
            for partial in ("_funcs/get-page-images.html", "functions/feature-image.html"):
                source = ROOT / "layouts/partials" / partial
                if not source.exists():
                    source = ROOT / "themes/blowfish/layouts/partials" / partial
                put(f"layouts/partials/{partial}", source.read_text())
            put("layouts/_default/single.html",
                '{{ template "_internal/opengraph.html" . }}'
                '{{ template "_internal/twitter_cards.html" . }}')
            copy("assets/branding/favicon-source-2048.png", "assets/branding/default.png")
            copy("assets/branding/favicon-source-2048.png", "assets/img/cover.png")
            copy("assets/branding/favicon-source-2048.png", "content/bundle/featured.png")
            copy("static/img/photos/2026-10-06-a-perfect-spiderweb-1d814727/feature.jpg",
                 "assets/img/photos/test/feature.jpg")
            copy("static/favicon-32x32.png", "assets/img/tiny.png")
            webp = next((ROOT / "assets/img/generated").glob("*.webp"))
            copy(webp.relative_to(ROOT), "assets/img/cover.webp")
            put("assets/img/logo.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="800"/>')
            pages = {
                "explicit": 'images = ["https://example.net/explicit.jpg"]\nfeatureimage = "img/cover.webp"',
                "feature": 'featureimage = "img/cover.webp"',
                "bundle/index": '',
                "svg": 'featureimage = "img/logo.svg"',
                "tiny": 'featureimage = "img/tiny.png"',
                "photo": 'photos = ["/img/photos/test/other.jpg", "/img/photos/test/feature.jpg"]',
                "missing": 'featureimage = "img/missing.png"',
                "fallback": '',
            }
            for path, params in pages.items():
                put(f"content/{path}.md", f'+++\ntitle = "Test"\n{params}\n+++\nBody')
            result = subprocess.run(["hugo", "--source", str(site)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            public = site / "public"
            for name, expected in {
                "explicit": "https://example.net/explicit.jpg",
                "feature": "/img/cover",
                "bundle": "/bundle/featured",
                "svg": "/branding/default.png",
                "tiny": "/branding/default.png",
                "photo": "/img/photos/test/feature",
                "missing": "/branding/default.png",
                "fallback": "/branding/default.png",
            }.items():
                with self.subTest(page=name):
                    tags = SocialMeta((public / name / "index.html").read_text()).tags
                    image = tags["og:image"]
                    self.assertEqual(len(image), 1)
                    self.assertEqual(tags["twitter:image"], image)
                    self.assertEqual(tags["twitter:card"], ["summary_large_image"])
                    self.assertIn(expected, image[0])
                    if name != "explicit":
                        self.assertTrue((public / urlparse(image[0]).path.lstrip("/")).is_file())
                    if name == "feature":
                        self.assertTrue(image[0].endswith(".jpg"), image)
