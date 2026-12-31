# Theme and Hugo updates

Requires Git, mise, Node.js (with the built-in test runner), and network access
to GitHub/Go modules and the Python package/browser downloads. The source of
truth for tool versions is `mise.toml`, including Hugo, Go, Python
and uv. `mise run serve` uses the pinned Hugo without changing Homebrew.

```elvish
mise run theme-check
mise run theme-update
mise run theme-verify
```

No separate virtual environment or manual pip installation is needed.
Mise provides Python and uv; the update and verification tasks use uv to run
in an isolated environment with the pinned dependencies in
`scripts/theme-verification-requirements.txt`. Python package downloads are
cached between runs. The verification script downloads and caches
Playwright's Chromium automatically if needed; it never installs system
packages on the local machine.

On systems where Playwright's bundled Chromium is unavailable, you can use
a locally installed Chromium-compatible browser by setting
`THEME_BROWSER_EXECUTABLE` to its executable path. The dependency check
fails explicitly if Chromium cannot launch. For a deliberately browserless
verification:

```elvish
mise run theme-verify --skip-browser
```

The same option works with `theme-update` and `blowfish-upgrade`. All other
verification checks still run; uv still resolves the Python dependencies.

## Upgrade inventory and report

`theme-check` fetches release metadata and Git tags, selects the highest stable
Blowfish release and highest stable Hugo release satisfying its declared
version bounds, and reports pin drift. An omitted minimum or maximum imposes
no restriction on that side; without a maximum, the latest stable Hugo
release satisfying the minimum is selected. It does not change the checkout
or configuration.
Set `GH_TOKEN` or `GITHUB_TOKEN` if GitHub API rate limits affect you.

Matching paths under `layouts/`, `assets/`, `static/`, `i18n/` and `data/`
are discovered automatically against **both** upstream refs. This catches
new collisions and removals as well as changes. Translation/data entries
are marked as merge overlays, not entire-file replacements. Specific reasons
and indirect dependencies (including section-specific layouts, hook callers,
gallery assets and Mermaid) are recorded in
[`theme-overrides.toml`](theme-overrides.toml). The registry rejects duplicate
pairs, missing local paths, unknown upstream paths, and missing reasons.
Explicit reasons supersede automatic entries.

The report groups **ADDED**, **REMOVED** and **CHANGED** upstream dependencies
above unchanged entries, records every affected local file, and writes one
diff per changed upstream path under `diffs/`. It also includes:

- `all-layouts.diff` for transitive template changes;
- `configuration.diff` for upstream configuration changes;
- `upstream-changes.txt` for the complete upstream changed-file inventory.

Read `README.txt` in the printed review directory before merging an upgrade.
If an upstream file is removed, the upgrade report flags it; reconcile or
remove any stale explicit registry entry before running verification again.
You can also inspect the current pinned inventory offline without fetching tags:

```elvish
mise exec -- python3 scripts/theme_update.py inventory
```

## Verification

`theme-update` requires clean version files and a clean theme submodule. It
checks out the release, synchronizes every Netlify Hugo pin, and runs the
same verification as `theme-verify`. It does not commit, push, deploy, or
edit templates. If installation/build fails, changes remain visible for
diagnosis; rerun `theme-verify` after fixing them.

`theme-verify` checks the registry, compatible Hugo/Netlify pins and the
actual pinned Hugo version (requiring the extended edition only before
Hugo 0.170.0), then:

1. Builds published-only and draft/future variants into separate temporary
   directories with a shared temporary Hugo resource/cache directory (no
   modifications to `public/`). The second build enables the staging-draft
   banner; published output explicitly excludes drafts and future content.
2. Runs the site/theme-focused Python fixture suite (archive, figure links,
   Leanpub cards, profile, related content, responsive images, search, series,
   social metadata, visual shortcodes and upgrade-report tests), and the
   Node.js photo-lightbox tests. The fixture tests use the pinned Hugo.
3. Checks the actual rendered outputs for search-index entries, RSS discovery,
   social image metadata, and representative pages.
4. Uses local Chromium at desktop (1363px, dark) and mobile (390px, light)
   widths for both builds, using the appearance switcher to verify the actual
   light/dark mode. It exercises the homepage and deployment banner,
   search, topic filtering, About heading hierarchy, series reading order,
   Leanpub/Scriptable cards, gallery navigation and original-image zoom,
   keyboard dismissal and focus restoration.

Browser requests are served exclusively from the local build; external
requests are blocked. No paid APIs, Netlify builds, live-site requests,
publishing or image generation are triggered by verification. A failed browser
check keeps a screenshot in the temporary output directory for local debugging.
The GitHub workflow does not upload output or screenshots containing drafts.
The separate publishing and AI tooling test suites are not part of this check.

Use **Actions > Verify Blowfish and Hugo > Run workflow** to run the same
verification on a selected branch/ref in a read-only GitHub Actions job, with
all dependencies managed by the same mise tasks (plus Chromium OS libraries
via `theme-browser-deps` on the Ubuntu runner). The workflow must be present on the default
branch before GitHub exposes its manual-run UI. It verifies the selected
pins without updating them, committing, opening a PR, or deploying.

Merge relevant upstream changes manually while preserving local behavior,
then run `theme-verify` and visually inspect `mise run serve`. A successful
build or smoke test is not proof that every layout still looks or behaves
correctly, especially in real-device Safari/Firefox. Commit the theme pointer,
version pins, and any override changes together. `blowfish-upgrade` remains
an alias for the update workflow. The old `update-hugo.elv` delegates to it.

Offline upgrade logic tests: `mise exec -- python3 -m unittest scripts/tests/test_theme_update.py`.

## JSON Resume module updates

For a local update, run `mise run jsonresume-update`; its default revision is
the renderer's `main` branch. Pass a tag or commit as an argument to select a
specific revision. Review and commit the resulting `go.mod`/`go.sum` changes.

For a review PR, open **Actions > Update JSON Resume module > Run workflow**
and choose `main` or `staging`. The selected branch is the PR's base. The
workflow must first reach the default branch (`main`) to appear in GitHub's
manual-run UI; after that, select `staging` there to test updates against it.

The workflow resolves the latest upstream `main` commit once (rather than
Go's latest tagged release), creates a unique update branch, runs the same
mise task with that commit, and builds the site with drafts included. It
commits only `go.mod` and `go.sum`, using an `auto: jsonresume:` subject, then
opens a PR with the old/new versions and upstream comparison links. An
already-current pin creates no remote branch or PR; a failed build stops
before pushing. Re-running a changed update creates a new PR, so close any
older proposal it replaces.

The workflow uses the repository's `GITHUB_TOKEN` with contents and pull-request
write permissions, matching the feature-image workflow. Repository Actions
settings must allow GitHub Actions to create pull requests. No new secret is
required. PR creation does not trigger other GitHub Actions workflows with
this token; Netlify deploy previews use the existing GitHub integration.
The module files are site-relevant to the Netlify build filter. Preview builds
still depend on the project's deploy-preview settings and are skipped if that
project enables `NETLIFY_ON_DEMAND=true` without a force-build override.

Before merging, review `/vita/` and `/vita/publications/` in the PR's Netlify
preview, including mobile layout and light/dark appearance. The workflow does
not auto-merge, refresh CV data, or request a production/draft-site build hook.
