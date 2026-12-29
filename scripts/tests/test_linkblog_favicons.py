"""Exercise favicon caching and discovery across Hugo content roots."""
import hashlib
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

DEPENDENCIES = ("cairosvg", "coloraide", "defusedxml", "PIL", "tinycss2", "yaml")
HAS_DEPS = all(importlib.util.find_spec(name) for name in DEPENDENCIES)


@unittest.skipUnless(HAS_DEPS, "Install pillow, cairosvg, coloraide and pyyaml")
class FaviconTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "fetch_linkblog_favicons",
            Path(__file__).resolve().parents[1] / "fetch-linkblog-favicons.py",
        )
        self.favicons = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.favicons)

        old_cwd = Path.cwd()
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.addCleanup(os.chdir, old_cwd)
        os.chdir(directory)
        self.enterContext(patch.dict(os.environ, {}, clear=True))

    def put(self, name, text):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_explicit_paths_and_host_cache(self):
        book = self.put("content/book/lit-config.md",
                        '+++\nexternalURL = "https://leanpub.com/lit-config/"\n+++\nBook')
        cms = self.put("content-pagescms/link.md",
                       '+++\nexternalUrl = "https://leanpub.com/another"\n+++\nLink')
        bundle = self.put("content/post/bundle/index.md",
                          '+++\nExternalUrl = "https://example.org/post"\n+++\nPost')
        legacy = self.put("content-legacy/old.html",
                          '---\nexternalurl: https://example.net/old\n---\n<p>Legacy</p>')
        photo = self.put("content-photos/photo/index.md", '+++\ntitle = "Photo"\n+++\n')
        paths = [book, cms, bundle, legacy, photo]
        originals = [p.read_bytes() for p in paths]

        with patch.object(self.favicons, "discover_icon", return_value=b"icon") as discover:
            with patch.object(sys, "argv", ["fetch-linkblog-favicons.py", *map(str, paths)]):
                self.favicons.main()
                self.assertEqual([c.args[0] for c in discover.call_args_list], [
                    "https://leanpub.com/lit-config/", "https://example.org/post",
                    "https://example.net/old",
                ])
                self.favicons.main()  # All three hosts are already cached.
                self.assertEqual(discover.call_count, 3)

        for host in ("leanpub.com", "example.org", "example.net"):
            key = hashlib.sha256(host.encode()).hexdigest() + ".png"
            self.assertEqual((self.favicons.ICON_DIR / key).read_bytes(), b"icon")
        self.assertEqual([p.read_bytes() for p in paths], originals)

    def test_default_scans_all_content_and_refreshes_on_request(self):
        paths = [
            self.put("content/book/book.md", '+++\nexternalURL = "https://leanpub.com/book"\n+++'),
            self.put("content/post/bundle/index.md", '+++\nexternalUrl = "https://github.com/project"\n+++'),
            self.put("content-pagescms/link.md", '+++\nexternalUrl = "https://leanpub.com/link"\n+++'),
            self.put("content-legacy/old.html", '---\nexternalUrl: https://example.net/old\n---'),
            self.put("content-photos/photo/index.md", '+++\nexternalUrl = "https://example.org/photo"\n+++'),
            self.put("content/post/ordinary.md", '+++\ntitle = "Not a link"\n+++'),
        ]
        self.put("docs/unrelated.md", '+++\nexternalUrl = "https://unrelated.example/"\n+++')
        self.put("content/post/image.png", "not a content page")
        self.assertEqual(self.favicons.changed_posts(), (sorted(paths), False))

        with patch.object(self.favicons, "discover_icon", return_value=b"icon") as discover:
            with patch.object(sys, "argv", ["fetch-linkblog-favicons.py"]):
                self.favicons.main()
                self.assertCountEqual([c.args[0] for c in discover.call_args_list], [
                    "https://leanpub.com/book", "https://github.com/project",
                    "https://example.net/old", "https://example.org/photo",
                ])
                self.favicons.main()
                self.assertEqual(discover.call_count, 4)
            with patch.object(sys, "argv", ["fetch-linkblog-favicons.py", "--refresh"]):
                self.favicons.main()
                self.assertEqual(discover.call_count, 8)

    def test_ci_change_detection_across_all_content_roots(self):
        paths = [
            self.put("content/book/book.md", "Book"),
            self.put("content-pagescms/link.md", "Link"),
            self.put("content-legacy/old.html", "Legacy"),
            self.put("content-photos/photo/index.md", "Photo"),
        ]
        unrelated = self.put("content/post/unchanged.md", "Not changed")
        changed = "\0".join([*(str(p) for p in paths), "docs/unrelated.md", "content/image.png", ""])
        with patch.dict(os.environ, {"BEFORE": "before", "AFTER": "after"}):
            with patch.object(self.favicons.subprocess, "check_output", return_value=changed.encode()):
                self.assertEqual(self.favicons.changed_posts(), (paths, False))
            with patch.object(self.favicons.subprocess, "check_output",
                              return_value=(changed + "scripts/fetch-linkblog-favicons.py\0").encode()):
                self.assertEqual(self.favicons.changed_posts(), (sorted(paths + [unrelated]), True))
        with patch.dict(os.environ, {"BEFORE": "0" * 40, "AFTER": "after"}):
            self.assertEqual(self.favicons.changed_posts(), (sorted(paths + [unrelated]), False))

    def test_reject_non_content_paths(self):
        self.assertFalse(self.favicons.is_content_path(Path("docs/link.md")))
        self.assertFalse(self.favicons.is_content_path(Path("content/../docs/link.md")))
        self.assertFalse(self.favicons.is_content_path(Path("content/image.png")))
        self.assertTrue(self.favicons.is_content_path(Path("content/book/book.md").resolve()))
