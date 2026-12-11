"""Detect newly eligible Hugo posts; production requires enabled main; staging requires manual dispatch."""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from xml.etree import ElementTree as ET

HOST = "zzamboni.org"
STAGING_HOST = "staging--zzamboni.netlify.app"
SITE_ID = "e5ae9eeb-01ec-4b37-90ad-2f4b3877a7d6"
API = "https://api.netlify.com/api/v1"
TITLE = "Scheduled article publication"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def instant(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp must include a timezone")
    return result


def post_path(url, hosts=(HOST,)):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in hosts:
        raise ValueError("Unexpected canonical URL host")
    return unquote(parts.path).rstrip("/") or "/"


def sitemap_paths(xml, hosts=(HOST,)):
    root = ET.fromstring(xml)
    if root.tag != NS + "urlset":
        raise ValueError("Expected a sitemap urlset")
    paths = {post_path(loc.text, hosts) for loc in root.findall(f"{NS}url/{NS}loc")}
    if "/" not in paths:
        raise ValueError("Sitemap does not contain the site homepage")
    return paths


def due_posts(inventory, sitemap, since, now):
    reader = csv.DictReader(io.StringIO(inventory))
    if not {"kind", "section", "draft", "publishDate", "permalink"} <= set(reader.fieldnames or []):
        raise ValueError("Unexpected Hugo inventory columns")
    result = set()
    for row in reader:
        if row["kind"] != "page" or row["section"] != "post" or row["draft"].lower() != "false":
            continue
        if since <= instant(row["publishDate"]) <= now:
            path = post_path(row["permalink"])
            if path not in sitemap:
                result.add(path)
    return sorted(result)


def inventory(now):
    env = {key: value for key, value in os.environ.items()
           if key not in {"NETLIFY_PUBLICATION_API_TOKEN", "NETLIFY_STAGING_BUILD_HOOK",
                          "NETLIFY_PRODUCTION_BUILD_HOOK"}}
    env["HUGO_BASEURL"] = f"https://{HOST}/"
    return subprocess.run(
        ["hugo", "list", "published", "--environment", "production",
         "--clock", now.isoformat()],
        env=env,
        check=True, capture_output=True, text=True, timeout=180,
    ).stdout


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, token=None, data=None):
    headers = {"Cache-Control": "no-cache", "User-Agent": "zzamboni-scheduled-publication"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if data is not None:
        headers["Content-Type"] = "application/json"
    try:
        with build_opener(NoRedirect()).open(Request(url, data=data, headers=headers), timeout=30) as response:
            body = response.read(8_000_001)
            if len(body) > 8_000_000:
                raise ValueError("Response too large")
            return body
    except Exception as exc:
        # Do not log URLs or response bodies: a build-hook URL is a secret.
        raise RuntimeError(f"HTTP request failed ({type(exc).__name__})") from None


def api(path, token):
    return json.loads(request(API + path, token))


def validate_site(site):
    if site.get("custom_domain") != HOST or site.get("build_settings", {}).get("repo_branch") != "main":
        raise ValueError("Netlify site is not the expected production project")
    if site.get("name") != "zzamboni":
        raise ValueError("Unexpected Netlify project name")


def validate_deploy(site, deploy, branch, context):
    if deploy.get("state") != "ready" or deploy.get("branch") != branch or deploy.get("context") != context:
        raise ValueError("Unexpected published deploy")
    # deploy_ssl_url may be a mutable branch alias; the ID-based permalink is not.
    if not re.fullmatch(r"[a-f0-9]+", deploy["id"]) or site["name"] != "zzamboni":
        raise ValueError("Unexpected deploy identity")
    immutable_url = f'https://{deploy["id"]}--{site["name"]}.netlify.app'
    permalink = (deploy.get("links") or {}).get("permalink")
    if permalink and permalink.rstrip("/") != immutable_url:
        raise ValueError("Unexpected immutable deploy URL")
    return {**deploy, "immutable_url": immutable_url}


def published_deploy(site):
    validate_site(site)
    return validate_deploy(site, site["published_deploy"], "main", "production")


def staging_deploy(site, deploys):
    validate_site(site)
    if site.get("id") != SITE_ID:
        raise ValueError("Unexpected staging project ID")
    ready = [d for d in deploys if d.get("branch") == "staging"
             and d.get("context") == "branch-deploy" and d.get("state") == "ready"]
    if not ready:
        raise ValueError("No successful staging branch deploy found")
    latest = max(ready, key=lambda d: instant(d["created_at"]))
    if latest.get("site_id") != SITE_ID:
        raise ValueError("Unexpected staging deploy site ID")
    return validate_deploy(site, latest, "staging", "branch-deploy")


def current_deploy(endpoint, token, target):
    site = api(endpoint, token)
    if target == "staging":
        return staging_deploy(site, api(endpoint + "/deploys?branch=staging&state=ready&per_page=100", token))
    return published_deploy(site)


def blocked(deploys, published):
    if published.get("locked"):
        return "Production publishing is locked"
    terminal = {"ready", "error", "skipped", "canceled", "cancelled", "rejected"}
    # Be conservative about unknown states, including in-progress previews.
    if any(d.get("state") not in terminal for d in deploys):
        return "A Netlify deployment is in progress or has an unknown state"
    failures = [d for d in deploys if d.get("title") == TITLE and d.get("state") == "error"
                and d.get("branch") == published.get("branch")
                and instant(d["created_at"]) >= instant(published["created_at"])]
    if len(failures) >= 2:
        return "Two scheduled builds failed since the published deploy; investigate before retrying"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("production", "staging"), default="production")
    parser.add_argument("--apply", action="store_true", help="Allow a build for the selected target (default: dry run)")
    parser.add_argument("--since", help="Simulated deploy creation timestamp (dry run only)")
    parser.add_argument("--clock", help="Simulated current timestamp (dry run only)")
    parser.add_argument("--sitemap", type=Path, help="Local sitemap fixture (requires --since)")
    args = parser.parse_args()
    if args.apply:
        if args.since or args.clock or args.sitemap:
            parser.error("Apply cannot use simulated inputs")
        if args.target == "staging":
            if (os.getenv("GITHUB_EVENT_NAME") != "workflow_dispatch"
                    or os.getenv("GITHUB_REF") != "refs/heads/main"
                    or os.getenv("GITHUB_WORKFLOW_REF") !=
                    "zzamboni/zzamboni.org/.github/workflows/test-scheduled-publication.yml@refs/heads/main"):
                parser.error("Staging apply requires the manual staging test workflow on main")
        elif (os.getenv("GITHUB_REF") != "refs/heads/main"
              or os.getenv("SCHEDULED_PUBLICATION_ENABLED") != "true"):
            parser.error("Production apply requires enabled main")
    branch = "staging" if args.target == "staging" else "main"
    hosts = (HOST, STAGING_HOST) if args.target == "staging" else (HOST,)
    if bool(args.since) != bool(args.sitemap):
        parser.error("--since and --sitemap must be supplied together")
    print(f"Target: {args.target} ({branch})")
    now = instant(args.clock) if args.clock else datetime.now(timezone.utc)
    if args.since:
        since = instant(args.since)
        paths = sitemap_paths(args.sitemap.read_bytes(), hosts)
    else:
        site_id = SITE_ID if args.target == "staging" else os.environ["NETLIFY_PRODUCTION_SITE_ID"]
        token = os.environ["NETLIFY_PUBLICATION_API_TOKEN"]
        if not token or not re.fullmatch(r"[a-fA-F0-9-]{36}", site_id):
            raise ValueError("Missing or invalid Netlify credentials")
        endpoint = f"/sites/{site_id}"
        published = current_deploy(endpoint, token, args.target)
        since = instant(published["created_at"])
        paths = sitemap_paths(request(published["immutable_url"] + "/sitemap.xml"), hosts)
        if args.target == "staging":
            # A staging branch is not the site's published_deploy. Verify the
            # latest successful branch deploy against the live branch alias.
            alias_paths = sitemap_paths(request(f"https://{STAGING_HOST}/sitemap.xml"), hosts)
            if paths != alias_paths:
                raise ValueError("Staging alias and latest ready deploy disagree; retry later")
        print(f"Baseline deploy: {published['id']}")
        print(f"Baseline created: {since.isoformat()}")
    if since > now:
        raise ValueError("Published deploy is newer than the check clock")
    due = due_posts(inventory(now), paths, since, now)
    print(f"Publication window: {since.isoformat()} to {now.isoformat()}")
    print(f"Due and missing: {len(due)}")
    for path in due:
        print(path)
    if not due or not args.apply:
        print("No build requested (dry run or nothing due)")
        return
    # Check the hook belongs to this exact project and selected branch.
    hook_key = "NETLIFY_STAGING_BUILD_HOOK" if args.target == "staging" else "NETLIFY_PRODUCTION_BUILD_HOOK"
    hook = os.environ[hook_key]
    if not re.fullmatch(r"https://api\.netlify\.com/build_hooks/[a-zA-Z0-9_-]+", hook):
        raise ValueError("Invalid build hook")
    hooks = api(endpoint + "/build_hooks", token)
    if not any(h.get("url") == hook and h.get("branch") == branch for h in hooks):
        raise ValueError("Hook does not belong to the selected project and branch")
    # Recheck after the inventory to avoid a stale decision. No automatic POST retries.
    latest = current_deploy(endpoint, token, args.target)
    if latest["id"] != published["id"]:
        print("Deployment changed during the check; defer to next run")
        return
    reason = blocked(api(endpoint + "/deploys?per_page=100", token), latest)
    if reason:
        print(reason)
        return
    request(hook + "?" + urlencode({"trigger_branch": branch, "trigger_title": TITLE}), data=b"{}")
    print("Netlify accepted one build request; publication is not yet confirmed")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Publication check failed: {exc}", file=sys.stderr)
        sys.exit(1)
