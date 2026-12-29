# Linkblog favicons

Simple article lists show a compact site icon beside entries with
`externalUrl`. Ordinary posts retain their feature images. Missing icons use
Blowfish's globe icon.

The **Enrich Pages CMS posts** workflow runs when Pages CMS posts change on
`main` or `staging`. On an ordinary push, the favicon step checks changed
content files across all site content directories. Changes to its script/workflow
refresh icons across the entire site; ordinary non-CMS content changes alone
do not trigger this workflow. The favicon step discovers HTML icon and Apple
touch icon links, resolves relative URLs and redirects, and falls back to
`/favicon.ico`. Unavailable or
unsupported icons produce log messages and leave the globe fallback in place.

Icons are converted from raster/ICO/SVG to small PNGs and cached under
`assets/img/linkblog-favicons/<sha256-of-lowercase-host>.png`. All posts linking
to the same host share the icon, including legacy or Org-authored posts. No
post frontmatter or Org source is modified. The template uses Hugo resources
and fingerprints the published image; browsers do not contact the linked site.
SVG conversion disables external resource loading and resolves default CSS
variables and modern color functions to raster-compatible sRGB colors.

Future generated icon commits use `auto: favicon: <hostname(s)>` and contain
only icon assets. They do not retrigger the workflow.

For local use (after installing `pillow`, `cairosvg`, `coloraide` and `pyyaml`):

```
python scripts/fetch-linkblog-favicons.py
python scripts/fetch-linkblog-favicons.py content-pagescms/my-link.md
python scripts/fetch-linkblog-favicons.py content/book/lit-config.md
python scripts/fetch-linkblog-favicons.py --refresh
```

Explicit paths can point to Markdown or HTML pages in any of the site's content
directories (`content/`, `content-pagescms/`, `content-legacy/`, or
`content-photos/`), including nested page bundles. Both `externalUrl` and
`externalURL` work, regardless of case. Legacy pages use YAML frontmatter,
so the full scan requires `pyyaml`.

Without paths, local runs recursively scan all four content directories and
fetch icons only for pages with an external URL. Each distinct host is checked
at most once per run. Existing icons are reused unless `--refresh` is specified,
which refetches all linked hosts (or only hosts from explicitly supplied paths).

The workflow also supports **Run workflow**: select a branch, optionally supply
a Pages CMS post path, and optionally enable refresh. GitHub exposes manual
dispatch only after this workflow exists on the default branch.
