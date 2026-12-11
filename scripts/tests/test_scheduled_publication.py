import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("scheduled", Path(__file__).resolve().parents[1] / "scheduled-publication.py")
scheduled = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scheduled)

HEADER = "kind,section,draft,publishDate,permalink\n"
SITE = "https://zzamboni.org"
SINCE = scheduled.instant("2026-12-10T08:00:00Z")
NOW = scheduled.instant("2026-12-11T08:00:00Z")


def row(path, date="2026-12-11T09:00:00+01:00", draft="false", kind="page", section="post"):
    return f"{kind},{section},{draft},{date},{SITE}{path}\n"


class PublicationTests(unittest.TestCase):
    def test_eligibility(self):
        data = HEADER + row("/post/due/") + row("/post/also/") + row("/post/old/", "2026-12-09T09:00:00Z")
        data += row("/post/future/", "2026-12-11T08:00:01Z") + row("/post/draft/", draft="true")
        data += row("/post/live/") + row("/about/", section="") + row("/post/", kind="section")
        self.assertEqual(scheduled.due_posts(data, {"/post/live"}, SINCE, NOW), ["/post/also", "/post/due"])

    def test_boundary_and_timezone(self):
        data = HEADER + row("/post/a/", "2026-12-10T09:00:00+01:00")
        self.assertEqual(scheduled.due_posts(data, set(), SINCE, NOW), ["/post/a"])
        self.assertEqual(scheduled.due_posts(data, set(), SINCE, scheduled.instant("2026-12-10T07:59:59Z")), [])

    def test_sitemap(self):
        xml = f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{SITE}/</loc></url><url><loc>{SITE}/post/hello%20world/</loc></url></urlset>'
        self.assertEqual(scheduled.sitemap_paths(xml), {"/", "/post/hello world"})
        for bad in ("<html/>", xml.replace(SITE, "https://wrong.example"), xml.replace(f"{SITE}/</loc>", f"{SITE}/bad</loc>")):
            with self.assertRaises(ValueError):
                scheduled.sitemap_paths(bad)

    def test_invalid_inventory(self):
        with self.assertRaises(ValueError):
            scheduled.due_posts("unexpected\n", set(), SINCE, NOW)
        with self.assertRaises(ValueError):
            scheduled.due_posts(HEADER + row("/post/a/", "2026-12-11T09:00:00"), set(), SINCE, NOW)

    def test_deploy_guards(self):
        published = {"created_at": SINCE.isoformat()}
        self.assertIsNone(scheduled.blocked([{"state": "ready"}], published))
        self.assertIsNotNone(scheduled.blocked([{"state": "building"}], published))
        self.assertIsNotNone(scheduled.blocked([{"state": "unknown"}], published))
        self.assertIsNotNone(scheduled.blocked([], {**published, "locked": True}))
        failure = {"state": "error", "title": scheduled.TITLE, "created_at": NOW.isoformat()}
        self.assertIsNone(scheduled.blocked([failure], published))
        self.assertIsNotNone(scheduled.blocked([failure, failure], published))

    def test_production_identity(self):
        deploy = {"id": "abc", "state": "ready", "branch": "main", "context": "production",
                  "deploy_ssl_url": "https://main--zzamboni.netlify.app",
                  "links": {"permalink": "https://abc--zzamboni.netlify.app"}}
        site = {"name": "zzamboni", "custom_domain": "zzamboni.org", "build_settings": {"repo_branch": "main"}, "published_deploy": deploy}
        self.assertEqual(scheduled.published_deploy(site), {**deploy, "immutable_url": "https://abc--zzamboni.netlify.app"})
        with self.assertRaises(ValueError):
            scheduled.published_deploy({**site, "custom_domain": "draft.example"})
        with self.assertRaises(ValueError):
            scheduled.published_deploy({**site, "published_deploy": {**deploy, "links": {"permalink": "https://evil.example"}}})


if __name__ == "__main__":
    unittest.main()
