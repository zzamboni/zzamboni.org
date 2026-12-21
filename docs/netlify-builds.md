# Netlify build filtering

## Hugo resource caching

`netlify.toml` enables `netlify-plugin-hugo-cache-resources` for all deploy
contexts, including production, drafts, and staging. The package is pinned in
`package.json` under `dependencies` because `NODE_ENV=production` skips
devDependencies during Netlify installation. It persists Hugo's generated
`resources/` directory; it does not change browser or CDN caching.

After this configuration reaches the deployed branch, remove the redundant
UI installation from the draft project (and any other project where it was
enabled manually). File configuration takes precedence while both exist.
Verify the next build loads the plugin from `netlify.toml` and restores/saves
resources. A project's first cache-populating build may not be faster; do not
clear its cache when checking subsequent builds.

The draft-site benchmark measured median Hugo time falling from 12.9s to 3.9s
and median total processing from 39.3s to 31.4s across three runs per phase.
These were unchanged-content builds; new images still require processing.

## Build filtering

`netlify.toml` runs `node ./scripts/netlify-ignore.mjs` before dependency
installation. It uses Node's standard library, Git, and a checked-in vendored TOML parser under `scripts/vendor/`; it does not require an npm install to run the ignore check.

By default, the script skips a build only when every changed path is one of:

- Root `README.md`, `AGENTS.md`, or `.pages.yml`.
- Files under `docs/`, `scripts/`, or `.github/workflows/`.
- `.org` authoring files under `content-org/` (Hugo builds their exports).

Images under `content-org/`, exported content, all publishing directories,
functions, dependencies, theme pointers, site configuration,
and unknown paths continue to build. Keep this list aligned with template
dependencies: if Hugo starts reading a currently excluded file, remove the
exclusion. Do not skip all bot commits; generated summaries/images affect output.

Workflow definitions do not affect the Netlify build directly. Content or assets
committed by those workflows still trigger builds normally.

`scripts/` currently contains authoring, maintenance, and test tooling, not
site-build or function-runtime dependencies. Its generated content and assets
still trigger builds. The ignore script itself runs from the checked-out commit,
so changes to its policy take effect without publishing a new site deploy.
Revisit this exclusion if the build command or deployed functions start using
other scripts from this directory.

Comparisons span `CACHED_COMMIT_REF` to `COMMIT_REF`, not just the last commit.
Renames check both paths. Missing refs/history, Git errors, and identical refs
build conservatively. This is particularly relevant to shallow checkouts.
The check does not fetch history or change the repository.

Set `NETLIFY_FORCE_BUILD=true` in the Netlify build environment to bypass the
filter. Netlify build hooks bypass ignore checks independently. Exit 0 means
skip and exit 1 means build; an exit 1 in a local test is not a script failure.

Run `node --test scripts/tests/netlify-ignore.test.mjs` to test the policy.
No live build settings are changed by adding this file. The policy takes effect
when the configuration reaches each deployed branch; verify the printed
`[netlify-ignore]` decision in the next build log.

## On-demand draft builds

### Draft-only content filtering

On main and staging, builds that exclude drafts also skip changes limited to
ordinary `content-pagescms/*.md`, `content/post/*.md`, and
`content/post/<slug>/index.md` posts that are explicitly drafts. This includes
both standalone and page-bundle Markdown exports from Org mode. The ignore
script parses TOML front matter at both comparison commits: adding, editing,
renaming, or deleting drafts can skip; publishing or unpublishing always builds.
Top-level `index.md`, all `_index.md` section pages, and other nested Markdown
resources are not eligible. Other content formats, bundle images, shared assets,
and mixed published-content changes still build. Org source changes retain their
existing non-site classification; the exported Markdown determines whether a
draft-only content change can skip.

For eligible posts, compare `CACHED_COMMIT_REF` (before) with `COMMIT_REF`
(after). These decisions apply when drafts are excluded and no force-build or
on-demand override applies:

| Before | After | Decision |
| --- | --- | --- |
| Absent | Draft | Skip |
| Draft | Draft | Skip |
| Draft | Absent | Skip |
| Draft | Published | Build |
| Published | Draft | Build to remove the published page |
| Published | Absent | Build to remove the published page |
| Absent | Published | Build |
| Published | Published | Build |
| Unknown or invalid | Any state (or vice versa) | Build conservatively |

Skip only if every changed path is draft-only or already classified as non-site.
Renames are checked as a deletion plus an addition, so renaming a published post
still builds.

Malformed front matter, missing draft flags, conflicting case variants, missing
Git history, and unsupported configuration all build conservatively. A vendored
`smol-toml` parser (with license under `scripts/vendor/`) avoids depending on npm
installation during the ignore check. The filter checks tracked TOML configuration
for draft-enabling settings and honors `BUILD_DRAFTS` and `HUGO_BUILDDRAFTS`;
custom `HUGO_CONFIG`/`HUGO_CONFIGDIR` overrides disable the optimization.

This assumes the build command continues to use the repository's standard Hugo
configuration and does not add other draft-enabling flags. Templates must not read
excluded post source files directly. The current template audit found no such
dependency; revisit this policy if introducing one. Force-build and on-demand
overrides retain their existing precedence, and build hooks still bypass filtering.

Run `node --test scripts/tests/netlify-ignore.test.mjs` for transition and parser
regressions. After rollout, check `[netlify-ignore]` logs for a draft-only push,
then publish/unpublish a test post and verify those changes trigger builds.

### On-demand project setup

Set `NETLIFY_ON_DEMAND=true` only on the draft project's build environment,
alongside its existing `BUILD_DRAFTS=true`. This skips all builds that run the
ignore check, even with missing Git history or site changes. Production is
unaffected when the variable is unset. Only the exact value `true` enables it.

Leave Netlify builds Active and create a build hook targeting `main` on the
draft project. Invoke that hook to refresh drafts; Netlify build hooks bypass
the ignore check. Do not use Stopped builds, which also disables hooks.
Ordinary UI-triggered builds are not the supported bypass for this policy.

`NETLIFY_FORCE_BUILD=true` takes precedence over on-demand mode. Unset it after
use to restore on-demand behavior. Keep hook URLs private and outside Git.
This feature becomes effective once the script change reaches the branch the
draft project builds; setting the environment variable alone is insufficient.

### Trigger from Pages CMS or GitHub

The repository-level **Build draft site** action in Pages CMS dispatches
`.github/workflows/build-draft-site.yml` on `main`. It always rebuilds the latest
saved content on `main`, including all drafts, regardless of the branch open in
the CMS. Save edits first; unsaved edits and staging-only changes are not included.

One-time setup:

1. On the **draft** Netlify project, create or reuse a build hook targeting `main`.
2. In GitHub repository Settings > Secrets and variables > Actions, add the
   repository secret `NETLIFY_DRAFT_BUILD_HOOK` with that hook's URL. Do not use
   a production-project hook or commit the URL.
3. Promote the workflow and CMS configuration to `main` before using the button.
   Keep the draft project's builds Active and `NETLIFY_ON_DEMAND=true`.

Alternatively, open GitHub Actions > Build draft site > Run workflow, select
`main`, and leave `payload` blank. Other workflow branches are rejected.
The CMS payload is accepted for compatibility but does not control the hook or
target branch. The workflow needs no checkout or GitHub token permissions.

A successful action means Netlify accepted the request, not that deployment
finished. The run summary links to deployment status and the draft site. Avoid
repeated clicks while a build is running; cancelling the GitHub run cannot cancel
a request already sent to Netlify. No automatic POST retries are made.

See the [Pages CMS actions documentation](https://pagescms.org/docs/configuration/actions/).

## On-demand staging builds

The staging branch deployment of the zzamboni Netlify project uses `NETLIFY_ON_DEMAND=true` in its build
environment. Like the draft project, ordinary Git-triggered builds are skipped
by `scripts/netlify-ignore.mjs`. Keep Netlify builds **Active**, not stopped,
so the build hook can bypass the ignore check. Do not set
`NETLIFY_FORCE_BUILD=true` persistently, since it takes precedence.

Create a Netlify build hook on the **zzamboni** project targeting the
`staging` branch, and store its URL in the GitHub Actions repository secret
`NETLIFY_STAGING_BUILD_HOOK`. Do not commit the hook URL. This is distinct
from the draft site's hook and secret.

The repository-level **Build staging site** Pages CMS action dispatches
`.github/workflows/build-staging-site.yml` on **main** for reliable workflow
discovery, even if the CMS is currently viewing another branch. The workflow
checks that its own GitHub ref is main, then POSTs to the staging Netlify hook,
which builds the latest committed **staging** branch. It does not build main,
unsaved CMS changes, or unpushed local changes.

Alternatively, use GitHub Actions > Build staging site > Run workflow,
select **main**, and leave the optional payload blank. The payload is ignored;
it cannot override the target branch. No checkout or GitHub token permissions
are required. The workflow does not retry POST requests to avoid accidentally
triggering multiple paid builds.

A successful GitHub Actions run means Netlify accepted the build request,
**not** that the deployment completed. Check the staging Netlify deploy log
and the live staging URL after the run. Avoid repeated triggers while a
build is in progress. Cancelling the workflow does not cancel a build already
requested. Production continues to build automatically under its existing
ignore rules; draft builds remain independently on-demand.

To verify the configuration, push a staging-only change and confirm the
ordinary Netlify build is skipped; then trigger **Build staging site** from
Pages CMS or GitHub Actions and confirm the staging deployment updates.
This verification intentionally consumes one staging build.

## Scheduled article publication

Finished posts can be exported with a future date. In Org, change the heading
to DONE and set EXPORT_DATE (an Org timestamp is recommended), export with
ox-hugo, and inspect the resulting Markdown: draft must not be true and the
effective Hugo publication date must be in the future. Hugo's default date-to-publishDate fallback applies when no explicit publication
date is present. Check with `hugo list future`.
Production still excludes drafts and future content. Draft builds and
`mise run serve-drafts` include both. Draft site refreshes remain on demand.

The Scheduled article publication workflow has a native GitHub cron fallback
at minutes 17 and 47 of each hour (UTC; Hugo interprets zoneless front matter
in Europe/Zurich). It can also be dispatched manually or by the Netlify
scheduler described below. Manual dispatch defaults to dry-run mode. The detector uses `hugo list published` in production
configuration, compares regular post pages with effective publication dates
between the currently published production deploy's creation time and now,
and checks their absence from that deploy's immutable sitemap. This avoids
triggering builds for historical posts deliberately missing from the sitemap.
It covers Org exports and the mounted post sources. It does not attempt to
repair arbitrary missing content dated before the current deployment.

If due posts are found, live mode checks the production identity and hook's
site/branch, checks again that the published deploy has not changed, and
defers when a deploy is running or production is locked. All due posts share
one build-hook request. No POST retries; an unsuccessful scheduled build can
be retried on the next check, with a circuit breaker after two failed builds
with the scheduled trigger title since the last published deploy. Investigate
and run a normal production build to reset the window. The deploy list check
covers the latest 100 deploys; external deploys can still race the hook in the
small interval after checking. API, unexpected sitemap or inventory errors
fail closed. Hook acceptance is not confirmation of publication.

### One-time activation (after promoting to main)

1. In the production Netlify project (zzamboni, https://zzamboni.org), create
   a build hook targeting main. Do not reuse the draft or staging hook.
2. Add GitHub Actions repository secret NETLIFY_PRODUCTION_BUILD_HOOK with its
   URL, and NETLIFY_PUBLICATION_API_TOKEN with a Netlify token able to read
   the production project's metadata, deploys and build hooks. Use the
   least-privileged token available; rotate or revoke when no longer needed.
3. Add Actions repository variable NETLIFY_PRODUCTION_SITE_ID with
   e5ae9eeb-01ec-4b37-90ad-2f4b3877a7d6 (production project ID).
4. With SCHEDULED_PUBLICATION_ENABLED unset, manually run the workflow on
   main with dry_run checked. Inspect the result and verify the immutable
   sitemap is accessible. Scheduled jobs are skipped until enabled.
5. Set Actions repository variable SCHEDULED_PUBLICATION_ENABLED to true.
   Unset or change it to disable automatic requests. Manual runs default to
   dry run; the staging launcher can never request a production build. GitHub only
   discovers scheduled/manual workflows from the default branch.

Staging/main pushes touching the detector run the fixture checks without any
Netlify credentials or deployments. For local validation, run
`python3 -m unittest discover -s scripts/tests -p test_scheduled_publication.py -v`
and `bash scripts/tests/check-scheduled-publication.sh` with the pinned tools
installed. The latter tests the actual site's inventory and a tiny simulated
site across a Zurich publication boundary. It never calls Netlify. Verify
the first real scheduled publication against the production deploy log, the
article URL and the subsequent no-op check. Normal pushes and draft/staging
on-demand hooks remain unchanged.

### Testing on staging before activation

Pull staging, install the pinned tools with mise, and run the two commands
above. No Netlify credentials are needed for the simulated integration test;
it constructs its own temporary content and sitemap, without changing the
checkout. The expected results are zero due articles before publication and
one due article afterwards. The final test deliberately rejects an apply
request with simulated inputs (an argument error here is expected).

For a real content preview, use a temporary test article on staging with a
future date and draft = false. Run hugo list future, and use normal local
serve versus serve-drafts to check exclusion/inclusion. To test the actual
staging Netlify deployment, use its existing on-demand build hook once
before and once after the chosen publication time; remove the test article
before promoting staging. This is optional and consumes staging build minutes.
### Manual end-to-end staging test

Open Actions > **Test scheduled publication on staging** > Run workflow.
Select **main** (the launcher lives there for discovery and explicitly checks
out staging). It uses the same detector as production with --target staging.
It never receives the production hook or enables the production scheduler.

The staging URL is a branch deploy of the production Netlify project, not
a separate project. The detector uses the latest ready staging branch deploy,
not the site's main published_deploy; it verifies its immutable sitemap
against the branch alias. The API token must be set as the repository secret
NETLIFY_PUBLICATION_API_TOKEN. The existing NETLIFY_STAGING_BUILD_HOOK secret
is reused and verified against the project's hooks and the staging branch.
No site ID variable is needed for this test.

With dry_run checked (default), the workflow reports due posts without any
build. Uncheck dry_run to allow one staging hook request if posts are due.
Set the test article to a fresh future date, manually deploy staging before
that date, run the dry-run before and after the date, then run with dry_run
unchecked after the date. After the resulting deploy completes, run again
and confirm zero due posts. Do not promote the temporary test article.
The production scheduler remains disabled until separately enabled.

### Independent Netlify scheduler

The scheduled function `netlify/functions/publication-scheduler.mjs` dispatches
the existing GitHub workflow at minutes 7, 22, 37 and 52 of every hour (UTC).
This bypasses GitHub's unreliable cron event delivery, not the runner or the
existing publication detector. No direct Netlify build request is made by
this function. No new dependencies are required.

Activation in the **zzamboni** Netlify project (not draft-zzamboni):

1. Create a fine-grained GitHub personal access token restricted to
   zzamboni/zzamboni.org, with repository Actions read/write permission
   and an appropriate expiration. Content write access is not required.
   Actions write is repository-wide, not limited to a single workflow.
2. In Netlify environment variables, add PUBLICATION_GITHUB_TOKEN (secret)
   with the token, PUBLICATION_CRON_ENABLED=true, and
   PUBLICATION_CRON_DRY_RUN=true. Scope all three to Functions and the
   Production deploy context only. Do not put credentials in Git.
3. Deploy the new code and variables together where practical. Environment
   variable changes require a new deploy. Confirm the function has a
   Scheduled badge and a next execution time on the Functions page.
4. On the published production deployment, use Run now. The function log
   should show an accepted dispatch and, on API version 2026-03-10,
   the returned workflow run URL. Check that GitHub's corresponding
   workflow_dispatch run succeeds without requesting a build. The
   scheduler cannot dispatch from branch deploys, previews, unpublished
   deploys or the separate draft project, even if manually invoked.
5. Confirm at least one automatic invocation in the function logs. Then
   set PUBLICATION_CRON_DRY_RUN=false and redeploy to enable publication.
   The existing GitHub SCHEDULED_PUBLICATION_ENABLED=true remains required.
6. Once Netlify scheduling is reliable, set GitHub Actions repository
   variable SCHEDULED_PUBLICATION_GITHUB_CRON_ENABLED=false to skip native
   cron checks. Unset it or set true to restore the fallback. Native cron
   events may still appear as skipped runs; manual and external dispatch
   remain available. Disable the separate diagnostic heartbeat workflow
   when no longer needed.

The function logs invocation and skip/dispatch outcomes without logging
tokens or response bodies. There is a 15-second request timeout and no
automatic POST retry. An accepted request does not establish workflow
success or publication. Both trigger paths share GitHub workflow concurrency
and the existing Netlify deploy safeguards. During overlap there may be
extra checks, so disable the fallback once the new scheduler is verified.

Disable PUBLICATION_CRON_ENABLED and redeploy to stop Netlify dispatches.
For an immediate stop to publication from either scheduler, set the GitHub
SCHEDULED_PUBLICATION_ENABLED variable to false (in-flight jobs may still
complete). Revoke the dedicated GitHub token if necessary.

Local no-network tests: `node --test scripts/tests/publication-scheduler.test.mjs`.
The publication validation workflow also runs these tests on relevant pushes.

References: [Netlify Scheduled Functions](https://docs.netlify.com/build/functions/scheduled-functions/)
and [GitHub workflow dispatch API](https://docs.github.com/en/rest/actions/workflows?apiVersion=2026-03-10#create-a-workflow-dispatch-event).

## Scheduled posts on iPhone

Non-draft Netlify builds run `scripts/scheduled_feed.py` before rendering.
It uses Hugo's future inventory and writes an unlinked, **public**
`/scheduled.json` containing the generation time and each upcoming non-draft
post's title, UTC publication time and URL path. No article bodies are included.
The feed is a build snapshot. A passed deadline does not confirm publication.
Keep builds for schedule edits, cancellations and other site changes even
when no new post is due. The scheduled detector already skips unnecessary
hook requests.

Copy [Scheduled Posts.js](../scripts/scriptable/Scheduled%20Posts.js) into a
new Scriptable script named **Scheduled Posts**. Run it once to see the full
list and cache it on the phone. Add a medium or large Scriptable widget,
edit it and select that script. Tap a title for its draft preview (requires
a recent on-demand draft build), or the widget background for the full list.
Publication times use Zürich time and show local time when different.
The widget requests refreshes every 15 minutes, subject to iOS scheduling.
An offline copy can miss schedule changes. The timestamp shows the feed build
in device time. No token is needed.
