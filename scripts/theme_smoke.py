#!/usr/bin/env python3
"""Smoke-test local Hugo output; never request the live site or external assets."""

import argparse
from html.parser import HTMLParser
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree

DOOM = "/post/my-doom-emacs-configuration-with-commentary/"
GALLERY = "/post/my-blogging-setup-in-2026-reducing-friction/"
PHOTO = "/post/2026-09-30-eclipse-photos-fac55636/"
SCRIPTABLE = "/post/building-an-ios-share-sheet-integration-for-obsidian-with-scriptable/"
SERIES = "/series/my-website-setup/"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def local_file(root, path):
    file = (root / unquote(path).lstrip("/")).resolve()
    if not file.is_relative_to(root):
        return None
    if file.is_dir():
        file /= "index.html"
    return file if file.is_file() else None


class Metadata(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.images = {}
        self.rss = []
        self.feed(file.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            key = attrs.get("property") or attrs.get("name")
            if key in ("og:image", "twitter:image"):
                self.images.setdefault(key, []).append(attrs.get("content"))
        if tag == "link" and attrs.get("type") == "application/rss+xml":
            self.rss.append(attrs.get("href"))


def check_rendered(root, base_url):
    """Check public signals in the actual rendered site, not just fixtures."""
    for path in ("/", "/about/", "/tags/", "/archive/", "/vita/", SERIES,
                 DOOM, GALLERY, PHOTO, SCRIPTABLE):
        require(local_file(root, path), f"Missing page: {path}")
    for path in ("/", "/about/", DOOM, PHOTO):
        meta = Metadata(local_file(root, path))
        for key in ("og:image", "twitter:image"):
            values = meta.images.get(key, [])
            require(len(values) == 1, f"{path}: expected exactly one {key}: {values}")
            image = urlsplit(values[0] or "")
            require(image.scheme == "https" and image.netloc, f"{path}: invalid {key}")
            if image.netloc == urlsplit(base_url).netloc:
                require(local_file(root, image.path), f"{path}: missing {key} file: {image.path}")
        require(meta.images["og:image"] == meta.images["twitter:image"],
                f"{path}: inconsistent social images")
    home = Metadata(local_file(root, "/"))
    require([urljoin(base_url, href) for href in home.rss] == [urljoin(base_url, "/post/index.xml")],
            f"Home RSS autodiscovery does not point to the Blog feed: {home.rss}")
    rss = ElementTree.parse(root / "post/index.xml")
    require(rss.findall("./channel/item"), "Blog RSS feed has no items")

    index = json.loads((root / "index.json").read_text())
    paths = {item["permalink"] for item in index}
    for path in (DOOM, PHOTO, "/tags/emacs/", SERIES):
        require(path in paths, f"Search index is missing {path}")
    for path in ("/", "/post/", "/tags/", "/categories/"):
        require(path not in paths, f"Search index contains generic index {path}")
    print(f"{root.name}: rendered metadata, RSS and search index ({len(index)} entries) passed",
          flush=True)
    return paths


def launch_browser(playwright):
    options = {"headless": True}
    if executable := os.environ.get("THEME_BROWSER_EXECUTABLE"):
        options["executable_path"] = executable
    return playwright.chromium.launch(**options)


def browser_check():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise SystemExit("Install Playwright: python3 -m pip install -r "
                         "scripts/theme-verification-requirements.txt") from exc
    with sync_playwright() as playwright:
        with launch_browser(playwright):
            pass
    print("Chromium available for browser smoke tests.", flush=True)


def route_local(root, base_url):
    """Fulfill all same-origin requests from this build and block every other origin."""
    origin = urlsplit(base_url)

    def handle(route):
        request = urlsplit(route.request.url)
        if (request.scheme, request.netloc) != (origin.scheme, origin.netloc):
            route.abort()
            return
        file = local_file(root, request.path)
        if file is None:
            route.fulfill(status=404, body="Not present in local build")
            return
        route.fulfill(path=str(file),
                      content_type=mimetypes.guess_type(file)[0] or "application/octet-stream")
    return handle


def smoke_page(page, base_url, path):
    page.goto(urljoin(base_url, path), wait_until="load")
    require(page.locator("main").count() == 1, f"{path}: missing main landmark")


def no_overflow(page, label):
    require(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),
            f"{label}: horizontal page overflow")


def check_lightbox(page, selector):
    link = page.locator(selector).first
    link.wait_for()
    link.scroll_into_view_if_needed()
    image = link.locator("img")
    image.evaluate("el => el.decode()")
    original = image.get_attribute("data-zoom-src")
    require(original, "Lightbox test image has no original source")
    original_url = urljoin(page.url, original)
    require(urljoin(page.url, link.get_attribute("href")) == original_url,
            "Gallery link does not target the original image")
    link.click()
    counter = page.locator(".photo-lightbox-counter")
    counter.wait_for()
    initial = counter.inner_text()
    active = page.locator(".gslide.current img")
    active.wait_for()
    active.evaluate("el => el.decode()")
    require(active.evaluate("el => el.src") == original_url,
            "Lightbox did not load the original image")
    require(int(initial.split(" / ")[1]) > 1, "Expected a multi-image gallery")
    page.keyboard.press("ArrowRight")
    page.wait_for_function(
        "v => document.querySelector('.photo-lightbox-counter')?.textContent !== v", arg=initial)
    page.keyboard.press("ArrowLeft")
    page.wait_for_function(
        "v => document.querySelector('.photo-lightbox-counter')?.textContent === v", arg=initial)
    page.keyboard.press("Escape")
    counter.wait_for(state="detached")
    require(link.evaluate("el => document.activeElement === el"), "Lightbox did not restore focus")


def check_browser(root, base_url, drafts):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright, launch_browser(playwright) as browser:
        for width, color in ((1363, "dark"), (390, "light")):
            with browser.new_context(viewport={"width": width, "height": 900},
                                     color_scheme=color, reduced_motion="reduce",
                                     service_workers="block") as context:
                context.route("**/*", route_local(root, base_url))
                page = context.new_page()
                page.set_default_timeout(15000)
                label = f"{root.name}, {width}px"
                try:
                    smoke_page(page, base_url, "/")
                    page.locator(".home-posts").wait_for()
                    page.locator(".home-photos").wait_for()
                    # Blowfish may use a fixed default rather than the OS
                    # color scheme. Select the desired mode via the actual UI.
                    dark = color == "dark"
                    if page.evaluate("document.documentElement.classList.contains('dark')") != dark:
                        switcher = "#appearance-switcher" if width > 768 else "#appearance-switcher-mobile"
                        page.locator(switcher).click()
                    page.wait_for_function(
                        "dark => document.documentElement.classList.contains('dark') === dark", arg=dark)
                    require(page.locator(".deployment-banner").count() == int(drafts),
                            f"{label}: incorrect deployment banner")
                    no_overflow(page, label + " home")
                    search = page.locator("#search-button" if width > 768 else "#search-button-mobile")
                    with page.expect_response(lambda response: urlsplit(response.url).path == "/index.json"):
                        search.click()
                    query = page.locator("#search-query")
                    query.press_sequentially("Hammerspoon", delay=50)
                    page.locator("#search-results a[href*='hammerspoon']").first.wait_for()
                    page.keyboard.press("Escape")
                    page.locator("#search-wrapper").wait_for(state="hidden")

                    smoke_page(page, base_url, "/tags/")
                    require(page.evaluate("document.documentElement.classList.contains('dark')") == dark,
                            f"{label}: appearance preference did not persist")
                    page.locator("[data-topic-query]").fill("emacs")
                    page.locator("[data-topic-item]:visible a[href*='emacs']").first.wait_for()
                    require(page.locator("[data-topic-item]:visible").count() <
                            page.locator("[data-topic-item]").count(), "Topic filter did not narrow results")
                    no_overflow(page, label + " tags")

                    smoke_page(page, base_url, "/about/")
                    require(page.locator("article h1").count() == 1, "About page needs one H1")
                    smoke_page(page, base_url, SERIES)
                    page.locator("#series-reading-order").wait_for()
                    no_overflow(page, label + " series")

                    smoke_page(page, base_url, DOOM)
                    page.locator(".leanpub-card").first.wait_for()
                    require(page.locator(".leanpub-card").first.evaluate(
                        "el => el.scrollWidth <= el.clientWidth + 1"), "Leanpub card overflow")
                    smoke_page(page, base_url, SCRIPTABLE)
                    page.locator(".scriptable-card").first.wait_for()
                    require(page.locator(".scriptable-card").first.evaluate(
                        "el => el.scrollWidth <= el.clientWidth + 1"), "Scriptable card overflow")

                    smoke_page(page, base_url, GALLERY)
                    check_lightbox(page, ".lightbox-gallery figure a")
                    smoke_page(page, base_url, PHOTO)
                    check_lightbox(page, ".photo-gallery figure a")
                except Exception:
                    # Keep a diagnostic only on the local machine/runner. Do not
                    # upload or publish screenshots of draft content.
                    page.screenshot(path=root.parent / f"smoke-failure-{root.name}-{width}.png")
                    raise
                print(f"{label}, {color}: browser smoke checks passed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("production", type=Path, nargs="?")
    parser.add_argument("drafts", type=Path, nargs="?")
    parser.add_argument("--base-url", default="https://theme-verify.invalid/")
    parser.add_argument("--check-browser", action="store_true")
    parser.add_argument("--skip-browser", action="store_true")
    args = parser.parse_args()
    if args.check_browser:
        browser_check()
        return
    if args.production is None or args.drafts is None:
        parser.error("Both production and drafts build directories are required")
    published = check_rendered(args.production.resolve(), args.base_url)
    drafts = check_rendered(args.drafts.resolve(), args.base_url)
    require(published <= drafts, "Draft search index is missing published entries")
    if not args.skip_browser:
        for root, is_draft in ((args.production, False), (args.drafts, True)):
            check_browser(root.resolve(), args.base_url, is_draft)
    else:
        print("Browser smoke checks skipped explicitly; rendered-content checks passed.", flush=True)


if __name__ == "__main__":
    main()
