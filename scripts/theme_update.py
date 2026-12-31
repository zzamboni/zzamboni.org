#!/usr/bin/env python3
"""Reviewable Blowfish/Hugo updates. Requires Python 3.11+, git, and mise."""

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import tomllib
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "themes/blowfish"
MISE = ROOT / "mise.toml"
NETLIFY = ROOT / "netlify.toml"
REGISTRY = ROOT / "scripts/theme-overrides.toml"
# i18n and data use Hugo's overlay/merge behavior rather than replacing an
# entire template. Static assets (including branding) are shadowed.
OVERLAY_ROOTS = ("layouts", "assets", "static", "i18n", "data")
VERIFY_BASE_URL = "https://theme-verify.invalid/"

# Deliberately limited to theme/site behavior. Other tests exercise publishing
# services (some need separate SDKs or npm dependencies).
THEME_TESTS = (
    "archive", "figure_links", "leanpubbook", "profile", "related_content",
    "responsive_images", "search_index", "series", "social_images",
    "theme_update", "visual_shortcodes",
)


def run(*args, cwd=ROOT, env=None):
    return subprocess.check_output(args, cwd=cwd, env=env, text=True).strip()


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"v?\d+\.\d+\.\d+", value):
        raise ValueError(f"Not a stable version: {value}")
    return tuple(map(int, value.removeprefix("v").split(".")))


def get_json(url):
    headers = {"User-Agent": "zzamboni-theme-updater"}
    if token := os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def releases(repo):
    page = 1
    while True:
        batch = get_json(f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}")
        if not batch:
            return
        for release in batch:
            tag = release["tag_name"]
            if not release["draft"] and not release["prerelease"] and re.fullmatch(r"v?\d+\.\d+\.\d+", tag):
                yield tag
        page += 1


def bounds(ref="HEAD"):
    config = tomllib.loads(run("git", "show", f"{ref}:config.toml", cwd=THEME))
    limits = config.get("module", {}).get("hugoVersion", {})
    low = version(limits["min"]) if "min" in limits else None
    high = version(limits["max"]) if "max" in limits else None
    if low is not None and high is not None and low > high:
        raise ValueError("Theme's minimum Hugo version exceeds its maximum")
    return low, high


def supports_hugo(value, low, high):
    """Missing bounds impose no restriction; declared bounds are inclusive."""
    candidate = version(value)
    return (low is None or low <= candidate) and (high is None or candidate <= high)


def pin():
    return tomllib.loads(MISE.read_text())["tools"]["hugo-extended"]


def synced_texts(hugo):
    mise, count = re.subn(r'(?m)^hugo-extended\s*=\s*"[^"]+"', f'hugo-extended = "{hugo}"', MISE.read_text())
    if count != 1:
        raise ValueError("Expected exactly one hugo-extended pin in mise.toml")
    netlify, count = re.subn(r'(?m)^(\s*HUGO_VERSION\s*=\s*)"[^"]+"', rf'\g<1>"{hugo}"', NETLIFY.read_text())
    if not count:
        raise ValueError("No Netlify Hugo pins found")
    return mise, netlify


def checked(*args, env=None):
    """Stream verification output, including errors from failed builds/tests."""
    print(f"Running: {subprocess.list2cmdline(args)}", flush=True)
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def verify(skip_browser=False):
    hugo = pin()
    low, high = bounds()
    if not supports_hugo(hugo, low, high):
        raise ValueError("mise Hugo pin is outside the checked-out theme's supported range")
    _, expected = synced_texts(hugo)
    if expected != NETLIFY.read_text():
        raise ValueError("Netlify Hugo pins differ from mise.toml")
    inventory("HEAD", "HEAD")

    # Use all repository pins (including Go) and run fixture tests on the
    # same Hugo binary, rather than whatever happens to be on PATH.
    checked("mise", "install")
    actual = run("mise", "exec", "--", "hugo", "version")
    # From 0.170.0, the standard edition includes the extended features
    # this site needs and Hugo no longer prints the +extended marker.
    match = re.match(rf"^hugo\s+v{re.escape(hugo)}(?P<suffix>[-+]\S+)?(?:\s|$)", actual)
    if not match or (version(hugo) < (0, 170, 0)
                     and "extended" not in (match.group("suffix") or "").split("+")[1:]):
        raise ValueError(f"Unexpected Hugo binary: {actual}")
    print(actual, flush=True)
    # Fail early, rather than silently skipping tests for missing dependencies.
    checked("node", "--version")
    if not skip_browser:
        # The Python dependency is supplied by the mise/uv task. Playwright
        # reuses its cached Chromium, downloading it only when needed.
        # Do not install OS packages on the user's machine.
        if not os.environ.get("THEME_BROWSER_EXECUTABLE"):
            checked(sys.executable, "-m", "playwright", "install", "chromium")
        checked(sys.executable, "scripts/theme_smoke.py", "--check-browser")
    else:
        print("Browser smoke tests explicitly skipped (--skip-browser).", flush=True)

    output = Path(tempfile.mkdtemp(prefix="zzamboni-theme-build-"))
    print(f"Verification output: {output}", flush=True)
    # Each build has a clean destination. Share only the temporary Hugo
    # resource/cache directories, not the user's generated resource tree.
    env = dict(os.environ, HUGO_RESOURCEDIR=str(output / "resources"),
               HUGO_ENV="production", HUGO_PARAMS_SHOWBUILDTIMESTAMP="true")
    env.pop("HUGO_PARAMS_DEPLOYMENTBANNER", None)
    for name, flags in (
        ("production", ("--buildDrafts=false", "--buildFuture=false", "--buildExpired=false")),
        ("drafts", ("--buildDrafts", "--buildFuture", "--buildExpired=false")),
    ):
        build_env = dict(env)
        if name == "drafts":
            build_env["HUGO_PARAMS_DEPLOYMENTBANNER"] = "staging-draft"
        checked("mise", "exec", "--", "hugo", "--gc", "--minify",
                "--environment", "production", "--baseURL", VERIFY_BASE_URL,
                "--destination", str(output / name), "--cacheDir", str(output / "cache"),
                *flags, env=build_env)

    checked("mise", "exec", "--", sys.executable, "-m", "unittest", "-v",
            *(f"scripts/tests/test_{name}.py" for name in THEME_TESTS))
    checked("node", "--test", "scripts/tests/photo-lightbox.test.mjs")
    # Rendered-content checks run even when a browser is explicitly skipped.
    checked(sys.executable, "scripts/theme_smoke.py", str(output / "production"),
            str(output / "drafts"), "--base-url", VERIFY_BASE_URL,
            *(("--skip-browser",) if skip_browser else ()))
    print(f"Verification passed. Production: {output / 'production'}; drafts: {output / 'drafts'}",
          flush=True)


def tree_paths(ref):
    return set(run("git", "ls-tree", "-r", "--name-only", ref, cwd=THEME).splitlines())


def registry_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected a relative file path in {REGISTRY.name}")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != value or path == PurePosixPath("."):
        raise ValueError(f"Invalid registry path: {value!r}")
    return value


def inventory(old, new):
    """Find matches at either ref, including additions and deletions."""
    old_paths, new_paths = tree_paths(old), tree_paths(new)
    upstream = old_paths | new_paths
    entries = {}
    for path in sorted(upstream):
        if path.split("/", 1)[0] in OVERLAY_ROOTS and (ROOT / path).is_file():
            kind = "Merge overlay" if path.startswith(("i18n/", "data/")) else "Same-path site override"
            entries[(path, path)] = kind

    registry = tomllib.loads(REGISTRY.read_text()).get("overrides")
    if not isinstance(registry, list):
        raise ValueError(f"Missing [[overrides]] list in {REGISTRY.name}")
    explicit = set()
    for entry in registry:
        if not isinstance(entry, dict) or set(entry) != {"local", "upstream", "reason"}:
            raise ValueError(f"Invalid override entry in {REGISTRY.name}: {entry!r}")
        local, dependency = registry_path(entry["local"]), registry_path(entry["upstream"])
        reason = entry["reason"]
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"Missing reason for {local} <- {dependency}")
        key = (local, dependency)
        if key in explicit:
            raise ValueError(f"Duplicate registry entry: {local} <- {dependency}")
        explicit.add(key)
        if not (ROOT / local).is_file():
            raise ValueError(f"Missing local registry file: {local}")
        if dependency not in upstream:
            raise ValueError(f"Upstream registry path not found at either ref: {dependency}")
        # Explicit reasons replace automatic generic reasons, without duplicates.
        entries[key] = reason
    return entries, old_paths, new_paths


def report(old, new):
    entries, old_paths, new_paths = inventory(old, new)
    directory = Path(tempfile.mkdtemp(prefix="zzamboni-theme-review-"))
    changes = {}
    statuses = {}
    for upstream in sorted({upstream for _, upstream in entries}):
        diff = run("git", "diff", "--no-renames", old, new, "--", upstream, cwd=THEME)
        if upstream not in old_paths:
            status = "ADDED"
        elif upstream not in new_paths:
            status = "REMOVED"
        elif diff:
            status = "CHANGED"
        else:
            status = "unchanged"
        statuses[upstream] = status
        if diff:
            # Preserve paths in separate files, with no flattened-name collisions.
            path = directory / "diffs" / f"{upstream}.diff"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(diff + "\n")
            changes[upstream] = path.relative_to(directory)

    changed = sum(status != "unchanged" for status in statuses.values())
    notes = [
        f"Theme update: {old} -> {new}",
        f"{len(entries)} local/upstream relationships; {len(statuses)} unique upstream files; "
        f"{changed} upstream files need review.",
        "ADDED = new upstream collision/dependency; REMOVED = upstream path deleted or moved;",
        "CHANGED = upstream file changed. Unchanged does not certify visual compatibility.",
        "",
    ]
    for phase in (True, False):
        notes.append("REVIEW REQUIRED" if phase else "UNCHANGED")
        for (local, upstream), reason in sorted(entries.items()):
            status = statuses[upstream]
            if (status != "unchanged") != phase:
                continue
            detail = f"; diff: {changes[upstream]}" if upstream in changes else ""
            notes.append(f"{status}: {local} <- {upstream} ({reason}){detail}")
        notes.append("")
    # Preserve the complete layout diff and an inventory of every other
    # upstream change to help identify transitive dependencies and new config.
    (directory / "all-layouts.diff").write_text(
        run("git", "diff", old, new, "--", "layouts", cwd=THEME) + "\n")
    (directory / "upstream-changes.txt").write_text(
        run("git", "diff", "--name-status", "--no-renames", old, new, cwd=THEME) + "\n")
    (directory / "configuration.diff").write_text(
        run("git", "diff", old, new, "--", "config.toml", "config", cwd=THEME) + "\n")
    (directory / "README.txt").write_text("\n".join(notes) + "\n")
    print("\n".join(notes))
    print(f"Review files: {directory}")
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "update", "verify", "inventory"])
    parser.add_argument("--skip-browser", action="store_true",
                        help="Explicitly omit browser smoke tests (verify/update only)")
    args = parser.parse_args()
    if args.skip_browser and args.action not in ("verify", "update"):
        parser.error("--skip-browser is only supported for verify/update")
    if args.action == "inventory":
        report("HEAD", "HEAD")
        return
    if args.action == "verify":
        verify(args.skip_browser)
        return
    if run("git", "status", "--porcelain", cwd=THEME):
        raise ValueError("Theme has local changes; commit or stash them first")
    latest = max(releases("nunocoracao/blowfish"), key=version)
    # Fetch tags explicitly; never follow unreleased main for an update.
    run("git", "fetch", "origin", "--tags", cwd=THEME)
    old = run("git", "rev-parse", "HEAD", cwd=THEME)
    low, high = bounds(latest)
    compatible = [tag for tag in releases("gohugoio/hugo") if supports_hugo(tag, low, high)]
    if not compatible:
        raise ValueError(f"No stable Hugo release in range {low}..{high}")
    hugo = max(compatible, key=version).removeprefix("v")
    print(f"Blowfish: {run('git', 'describe', '--tags', '--always', cwd=THEME)} -> {latest}")
    print(f"Hugo: {pin()} -> {hugo}")
    mise, netlify = synced_texts(hugo)
    print(f"Netlify pins: {'in sync' if netlify == NETLIFY.read_text() else 'need synchronization'}")
    report(old, latest)
    if args.action == "check":
        return
    dirty = run("git", "status", "--porcelain", "--", "mise.toml", "netlify.toml", "themes/blowfish")
    if dirty:
        raise ValueError("Commit or stash changes to version files/submodule before updating:\n" + dirty)
    run("git", "switch", "--detach", latest, cwd=THEME)
    MISE.write_text(mise)
    NETLIFY.write_text(netlify)
    print("Updated pins. Changes remain uncommitted; review template diffs even if the build passes.", flush=True)
    verify(args.skip_browser)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Theme workflow failed: {exc}\nAny applied changes remain available for review.")
