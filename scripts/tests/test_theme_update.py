import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("theme_update", Path(__file__).parents[1] / "theme_update.py")
workflow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workflow)


class VersionTests(unittest.TestCase):
    def test_numeric_versions_and_prereleases(self):
        self.assertGreater(workflow.version("v0.166.0"), workflow.version("0.99.0"))
        with self.assertRaises(ValueError):
            workflow.version("v0.167.0-rc1")

    def test_release_pagination_filters_unstable(self):
        with patch.object(workflow, "get_json", side_effect=[[
            dict(tag_name="v1.0.0", draft=False, prerelease=False),
            dict(tag_name="v2.0.0", draft=False, prerelease=True),
            dict(tag_name="v3.0.0", draft=True, prerelease=False),
        ], [dict(tag_name="v0.9.0", draft=False, prerelease=False)], []]):
            self.assertEqual(list(workflow.releases("example/repo")), ["v1.0.0", "v0.9.0"])

    def test_optional_hugo_bounds(self):
        for config, expected, accepted in (
            ('min = "0.169.0"\nmax = "0.170.0"', ((0, 169, 0), (0, 170, 0)), [False, True, True, False]),
            ('min = "0.169.0"', ((0, 169, 0), None), [False, True, True, True]),
            ('max = "0.170.0"', (None, (0, 170, 0)), [True, True, True, False]),
            ('', (None, None), [True, True, True, True]),
        ):
            with self.subTest(config=config):
                with patch.object(workflow, "run", return_value="[module.hugoVersion]\n" + config):
                    limits = workflow.bounds("v3.17.0")
                self.assertEqual(limits, expected)
                self.assertEqual([
                    workflow.supports_hugo(tag, *limits)
                    for tag in ("v0.168.0", "v0.169.0", "v0.170.0", "v0.174.0")
                ], accepted)
        with patch.object(workflow, "run", return_value="[module]"):
            self.assertEqual(workflow.bounds(), (None, None))

    def test_invalid_hugo_bounds_fail(self):
        for config in ('min = "0.170.0"\nmax = "0.169.0"', 'min = "invalid"', 'max = 1'):
            with self.subTest(config=config), \
                    patch.object(workflow, "run", return_value="[module.hugoVersion]\n" + config):
                with self.assertRaises(ValueError):
                    workflow.bounds()

    def test_check_selects_latest_stable_hugo_without_maximum(self):
        config = '[module]\n[module.hugoVersion]\nmin = "0.169.0"\n'
        git_outputs = ["", "", "old-sha", config, "v3.16.0"]
        with patch.object(workflow.sys, "argv", ["theme_update.py", "check"]), \
                patch.object(workflow, "releases", side_effect=[
                    ["v3.16.0", "v3.17.0"],
                    ["v0.174.0", "v0.169.0", "v0.168.0"],
                ]), \
                patch.object(workflow, "run", side_effect=git_outputs) as git, \
                patch.object(workflow, "synced_texts", return_value=("", workflow.NETLIFY.read_text())) as sync, \
                patch.object(workflow, "report") as report, \
                patch("builtins.print"):
            workflow.main()
        sync.assert_called_once_with("0.174.0")
        report.assert_called_once_with("old-sha", "v3.17.0")
        self.assertIn("v3.17.0:config.toml", git.call_args_list[3].args)
        self.assertFalse(any("switch" in call.args for call in git.call_args_list))

    def test_sync_preserves_other_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            mise, netlify = Path(directory) / "mise.toml", Path(directory) / "netlify.toml"
            mise.write_text('[tools]\nhugo-extended = "0.164.0"\n# keep\n')
            netlify.write_text('[build.environment]\nHUGO_VERSION = "0.164.0"\nTZ = "CET"\n[context.production.environment]\n  HUGO_VERSION = "0.165.0"\n')
            with patch.object(workflow, "MISE", mise), patch.object(workflow, "NETLIFY", netlify):
                m, n = workflow.synced_texts("0.166.0")
            self.assertIn("# keep", m)
            self.assertIn('TZ = "CET"', n)
            self.assertEqual(n.count('"0.166.0"'), 2)
            self.assertIn("0.164.0", mise.read_text())


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.theme = self.root / "theme"
        self.theme.mkdir()
        self.registry = self.root / "registry.toml"
        self.registry.write_text('overrides = []\n')
        self.patch = patch.multiple(workflow, ROOT=self.root, THEME=self.theme,
                                    REGISTRY=self.registry)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("config", "commit.gpgsign", "false")
        hooks = self.root / "empty-hooks"
        hooks.mkdir()
        self.git("config", "core.hooksPath", str(hooks))
        for file, value in {
            "layouts/figure.html": "old",
            "assets/js/mermaid.js": "old",
            "assets/css/removed.css": "old",
            "static/favicon.ico": "old",
            "i18n/en.yaml": "old",
            "README.md": "old",
        }.items():
            self.put(self.theme, file, value)
            self.put(self.root, file, "site")
        self.old = self.commit("old")
        self.put(self.theme, "layouts/figure.html", "new")
        self.put(self.theme, "assets/js/mermaid.js", "new")
        (self.theme / "assets/css/removed.css").unlink()
        self.put(self.theme, "layouts/new.html", "new")
        self.put(self.root, "layouts/new.html", "site")
        self.new = self.commit("new")

    def put(self, root, path, data):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(data)

    def git(self, *args):
        return workflow.run("git", *args, cwd=self.theme)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def register(self, local, upstream, reason="specific reason"):
        with self.registry.open("a") as config:
            config.write(f'\n[[overrides]]\nlocal="{local}"\nupstream="{upstream}"\nreason="{reason}"\n')

    def test_matches_at_both_refs_and_specific_reason(self):
        self.registry.write_text("")
        self.register("assets/js/mermaid.js", "assets/js/mermaid.js")
        self.register("layouts/new.html", "README.md")
        entries, old, new = workflow.inventory(self.old, self.new)
        self.assertEqual(entries[("assets/js/mermaid.js", "assets/js/mermaid.js")], "specific reason")
        self.assertEqual(entries[("i18n/en.yaml", "i18n/en.yaml")], "Merge overlay")
        self.assertIn(("static/favicon.ico", "static/favicon.ico"), entries)
        self.assertIn(("assets/css/removed.css", "assets/css/removed.css"), entries)
        self.assertIn(("layouts/new.html", "layouts/new.html"), entries)
        self.assertIn(("layouts/new.html", "README.md"), entries)
        self.assertNotIn(("README.md", "README.md"), entries)
        self.assertNotIn("layouts/new.html", old)
        self.assertNotIn("assets/css/removed.css", new)

    def test_report_prioritizes_changes_and_keeps_diffs(self):
        import shutil
        with patch("builtins.print"):
            output = workflow.report(self.old, self.new)
        self.addCleanup(shutil.rmtree, output)
        text = (output / "README.txt").read_text()
        self.assertIn("4 upstream files need review", text)
        self.assertIn("CHANGED: assets/js/mermaid.js <- assets/js/mermaid.js", text)
        self.assertIn("ADDED: layouts/new.html", text)
        self.assertIn("REMOVED: assets/css/removed.css", text)
        self.assertLess(text.index("REVIEW REQUIRED"), text.index("UNCHANGED"))
        self.assertIn("+new", (output / "diffs/assets/js/mermaid.js.diff").read_text())
        self.assertIn("D\tassets/css/removed.css", (output / "upstream-changes.txt").read_text())
        self.assertTrue((output / "all-layouts.diff").is_file())
        self.assertTrue((output / "configuration.diff").is_file())

    def test_invalid_registry_entries_fail(self):
        for local, upstream, reason, error in (
            ("missing.html", "layouts/figure.html", "reason", "Missing local"),
            ("layouts/figure.html", "missing.html", "reason", "Upstream registry path"),
            ("../escape.html", "layouts/figure.html", "reason", "Invalid registry path"),
            ("layouts/figure.html", "layouts/figure.html", "", "Missing reason"),
        ):
            with self.subTest(local=local, upstream=upstream, reason=reason):
                self.registry.write_text("")
                self.register(local, upstream, reason)
                with self.assertRaisesRegex(ValueError, error):
                    workflow.inventory(self.old, self.new)

    def test_duplicates_fail_but_removed_dependencies_are_reportable(self):
        self.registry.write_text("")
        self.register("assets/css/removed.css", "assets/css/removed.css")
        workflow.inventory(self.old, self.new)
        with self.assertRaisesRegex(ValueError, "Upstream registry path"):
            workflow.inventory(self.new, self.new)
        self.register("assets/css/removed.css", "assets/css/removed.css")
        with self.assertRaisesRegex(ValueError, "Duplicate registry entry"):
            workflow.inventory(self.old, self.new)


class VerificationTests(unittest.TestCase):
    def verification_calls(self, skip_browser=False, executable=None,
                           limits=((0, 166, 0), (0, 168, 0)),
                           hugo="0.167.0", actual="hugo v0.167.0+extended"):
        import os
        with tempfile.TemporaryDirectory() as temp, \
                patch.multiple(workflow, pin=lambda: hugo,
                               bounds=lambda: limits,
                               synced_texts=lambda _: ("", workflow.NETLIFY.read_text())), \
                patch.object(workflow, "inventory"), \
                patch.object(workflow, "run", return_value=actual), \
                patch.object(workflow, "checked") as checked, \
                patch.object(workflow.tempfile, "mkdtemp", return_value=temp), \
                patch.dict(os.environ, {"HUGO_PARAMS_DEPLOYMENTBANNER": "local"}), \
                patch("builtins.print"):
            os.environ.pop("THEME_BROWSER_EXECUTABLE", None)
            if executable:
                os.environ["THEME_BROWSER_EXECUTABLE"] = executable
            workflow.verify(skip_browser=skip_browser)
        return checked.call_args_list

    def test_verify_runs_both_builds_and_tests_even_without_browser(self):
        calls = self.verification_calls(skip_browser=True)
        builds = [call for call in calls if "--destination" in call.args]
        self.assertEqual(len(builds), 2)
        self.assertIn("--buildDrafts=false", builds[0].args)
        self.assertIn("--buildFuture=false", builds[0].args)
        self.assertNotIn("HUGO_PARAMS_DEPLOYMENTBANNER", builds[0].kwargs["env"])
        self.assertIn("--buildDrafts", builds[1].args)
        self.assertIn("--buildFuture", builds[1].args)
        self.assertEqual(builds[1].kwargs["env"]["HUGO_PARAMS_DEPLOYMENTBANNER"], "staging-draft")
        calls = [c.args for c in calls]
        self.assertTrue(any("unittest" in c and "scripts/tests/test_series.py" in c for c in calls))
        self.assertTrue(any("scripts/tests/photo-lightbox.test.mjs" in c for c in calls))
        self.assertIn("--skip-browser", calls[-1])
        self.assertFalse(any("--check-browser" in c for c in calls))
        self.assertFalse(any("playwright" in c for c in calls))

    def test_verify_honors_optional_hugo_bounds(self):
        self.assertTrue(self.verification_calls(skip_browser=True, limits=((0, 166, 0), None)))
        with self.assertRaisesRegex(ValueError, "outside the checked-out theme's supported range"):
            self.verification_calls(skip_browser=True, limits=((0, 168, 0), None))
        with self.assertRaisesRegex(ValueError, "outside the checked-out theme's supported range"):
            self.verification_calls(skip_browser=True, limits=(None, (0, 166, 0)))

    def test_verify_accepts_unified_hugo_edition(self):
        for hugo, actual in (
            ("0.170.0", "hugo v0.170.0 linux/amd64"),
            ("0.174.0", "hugo v0.174.0-7904a68235e16ed6068e90008330565738e6699e linux/amd64 BuildDate=2026-12-31T15:11:57Z VendorInfo=gohugoio"),
        ):
            with self.subTest(hugo=hugo):
                self.assertTrue(self.verification_calls(
                    skip_browser=True, limits=((0, 169, 0), None),
                    hugo=hugo, actual=actual))

    def test_verify_rejects_wrong_binary_or_older_standard_edition(self):
        for hugo, actual in (
            ("0.167.0", "hugo v0.167.0-abc linux/amd64"),
            ("0.174.0", "hugo v0.173.2-abc linux/amd64"),
            ("0.174.0", "hugo v0.174.01-abc linux/amd64"),
        ):
            with self.subTest(hugo=hugo), \
                    self.assertRaisesRegex(ValueError, "Unexpected Hugo binary"):
                self.verification_calls(skip_browser=True, limits=(None, None),
                                        hugo=hugo, actual=actual)

    def test_verify_installs_chromium_before_browser_check(self):
        calls = [c.args for c in self.verification_calls()]
        install = (workflow.sys.executable, "-m", "playwright", "install", "chromium")
        check = (workflow.sys.executable, "scripts/theme_smoke.py", "--check-browser")
        self.assertLess(calls.index(install), calls.index(check))

    def test_verify_respects_existing_browser_executable(self):
        calls = [c.args for c in self.verification_calls(executable="/custom/chromium")]
        self.assertFalse(any("playwright" in c for c in calls))
        self.assertIn((workflow.sys.executable, "scripts/theme_smoke.py", "--check-browser"), calls)
