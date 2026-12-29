# Linkblog favicons

Simple article lists show a compact site icon beside entries with
`externalUrl`. Ordinary posts retain their feature images. Missing icons use
Blowfish's globe icon.

The **Fetch linkblog favicons** workflow runs when Pages CMS posts change on
`main` or `staging`. Changes to its script/workflow also refresh existing
Pages CMS links. It discovers HTML icon and Apple touch icon links, resolves
relative URLs and redirects, and falls back to `/favicon.ico`. Unavailable or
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

For local use (after installing `pillow`, `cairosvg` and `coloraide`):

```
python scripts/fetch-linkblog-favicons.py content-pagescms/my-link.md
python scripts/fetch-linkblog-favicons.py content/book/lit-config.md
python scripts/fetch-linkblog-favicons.py --refresh
```

Explicit paths can point to Markdown or HTML pages in any of the site's content
directories (`content/`, `content-pagescms/`, `content-legacy/`, or
`content-photos/`), including nested page bundles. Both `externalUrl` and
`externalURL` work, regardless of case. Install `pyyaml` as well when
processing legacy pages with YAML frontmatter.

Without paths, local runs continue to check all Pages CMS posts. Existing
icons are reused unless `--refresh` is specified.

The workflow also supports **Run workflow**: select a branch, optionally supply
a Pages CMS post path, and optionally enable refresh. GitHub exposes manual
dispatch only after this workflow exists on the default branch.
