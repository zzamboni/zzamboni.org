import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch
from datetime import datetime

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
        published = {"created_at": SINCE.isoformat(), "branch": "main"}
        self.assertIsNone(scheduled.blocked([{"state": "ready"}], published))
        self.assertIsNotNone(scheduled.blocked([{"state": "building"}], published))
        self.assertIsNotNone(scheduled.blocked([{"state": "unknown"}], published))
        self.assertIsNotNone(scheduled.blocked([], {**published, "locked": True}))
        failure = {"state": "error", "title": scheduled.TITLE, "created_at": NOW.isoformat(), "branch": "main"}
        self.assertIsNone(scheduled.blocked([failure], published))
        self.assertIsNotNone(scheduled.blocked([failure, failure], published))
        self.assertIsNone(scheduled.blocked([failure, {**failure, "branch": "staging"}], published))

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

    def test_staging_identity(self):
        site = {"id": scheduled.SITE_ID, "name": "zzamboni", "custom_domain": "zzamboni.org",
                "build_settings": {"repo_branch": "main"}}
        deploy = {"id": "abc", "site_id": scheduled.SITE_ID, "state": "ready", "branch": "staging",
                  "context": "branch-deploy", "created_at": SINCE.isoformat(),
                  "links": {"permalink": "https://abc--zzamboni.netlify.app"}}
        main = {**deploy, "id": "def", "branch": "main", "context": "production"}
        failed = {**deploy, "id": "123", "state": "error", "created_at": NOW.isoformat()}
        self.assertEqual(scheduled.staging_deploy(site, [main, failed, deploy])["id"], "abc")
        with self.assertRaises(ValueError):
            scheduled.staging_deploy(site, [main, failed])
        with self.assertRaises(ValueError):
            scheduled.staging_deploy({**site, "id": "wrong"}, [deploy])

    def test_staging_sitemap(self):
        xml = f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://{scheduled.STAGING_HOST}/</loc></url></urlset>'
        self.assertEqual(scheduled.sitemap_paths(xml, (scheduled.HOST, scheduled.STAGING_HOST)), {"/"})
        with self.assertRaises(ValueError):
            scheduled.sitemap_paths(xml)

    def test_staging_apply_guard(self):
        env = {"GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "schedule"}
        with patch.dict(scheduled.os.environ, env, clear=True), patch.object(scheduled.sys, "argv", ["script", "--target", "staging", "--apply"]):
            with self.assertRaises(SystemExit):
                scheduled.main()

    def test_staging_manual_pipeline(self):
        env = {"GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch",
               "GITHUB_WORKFLOW_REF": "zzamboni/zzamboni.org/.github/workflows/test-scheduled-publication.yml@refs/heads/main",
               "NETLIFY_PUBLICATION_API_TOKEN": "token",
               "NETLIFY_STAGING_BUILD_HOOK": "https://api.netlify.com/build_hooks/test"}
        deploy = {"id": "abc", "immutable_url": "https://abc--zzamboni.netlify.app",
                  "created_at": SINCE.isoformat(), "branch": "staging"}
        xml = f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{SITE}/</loc></url></urlset>'.encode()
        data = HEADER + row("/post/due/")
        for apply, inventory, hook_branch, expected_posts in [
            (False, data, "staging", 0), (True, HEADER, "staging", 0),
            (True, data, "staging", 1), (True, data, "main", 0),
        ]:
            with self.subTest(apply=apply, hook_branch=hook_branch, due=bool(inventory != HEADER)):
                argv = ["script", "--target", "staging"] + (["--apply"] if apply else [])
                hook = {"url": env["NETLIFY_STAGING_BUILD_HOOK"], "branch": hook_branch}
                with patch.dict(scheduled.os.environ, env, clear=True), patch.object(scheduled.sys, "argv", argv), \
                        patch.object(scheduled, "datetime", wraps=datetime) as clock, \
                        patch.object(scheduled, "current_deploy", return_value=deploy), \
                        patch.object(scheduled, "inventory", return_value=inventory), \
                        patch.object(scheduled, "api", side_effect=[[hook], []]), \
                        patch.object(scheduled, "request", return_value=xml) as request:
                    clock.now.return_value = NOW
                    if apply and hook_branch == "main":
                        with self.assertRaises(ValueError):
                            scheduled.main()
                    else:
                        scheduled.main()
                    posts = [c for c in request.call_args_list if c.kwargs.get("data") is not None]
                    self.assertEqual(len(posts), expected_posts)
                    if posts:
                        self.assertIn("trigger_branch=staging", posts[0].args[0])


if __name__ == "__main__":
    unittest.main()
