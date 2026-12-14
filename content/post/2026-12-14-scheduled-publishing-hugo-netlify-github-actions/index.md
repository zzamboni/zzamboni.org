+++
title = "Reliable scheduled publishing with Hugo, Netlify and GitHub Actions"
author = ["Diego Zamboni"]
summary = "How I schedule articles for publication on my Hugo site, and why I ended up using a Netlify function to trigger GitHub Actions."
date = 2026-12-14T14:25:00+01:00
publishDate = 2026-12-14T16:00:00+01:00
tags = ["blogging", "hugo", "netlify", "github", "automation", "howto"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-12-14-scheduled-publishing-hugo-netlify-github-actions.webp"
series = ["My website setup"]
series_order = 16
+++

I normally publish articles as soon as I finish writing them. But with the holidays coming up, I thought it would be nice to finish a few articles ahead of time and have them published while I am on vacation. Hugo already supports future-dated posts, so how difficult could it be? (Famous last words!)


## A publication date is not a publishing schedule {#a-publication-date-is-not-a-publishing-schedule}

In my Org file I can mark a finished article as `DONE` and schedule it for a future date. After exporting with ox-hugo and pushing to GitHub, Hugo will exclude the article from production until its publication date. The catch is that the site is static: nothing happens when that time arrives unless Netlify builds it again.

A simple solution would be to rebuild the site periodically, but that would quickly exhaust my monthly allowance of Netlify build minutes. Instead, with some help from ChatGPT, I put together a [Python script](https://github.com/zzamboni/zzamboni.org/blob/main/scripts/scheduled-publication.py) that runs in [GitHub Actions](https://github.com/zzamboni/zzamboni.org/blob/main/.github/workflows/scheduled-publication.yml). Here's what it does:

-   Gets the timestamp and immutable sitemap of the currently published Netlify production deployment.
-   Uses `hugo list published` on a checkout of my git repo to find articles whose publication dates fall between that deployment's creation time and now, and which are missing from its sitemap.
-   Requests a production build through a Netlify build hook only if there is something new to publish, after checking that there is no deployment in progress.

Thanks to this structure, several articles becoming due at the same time require only one build, and once they appear in the deployed sitemap, subsequent checks do nothing.


## Scheduling an article in Org mode {#scheduling-an-article-in-org-mode}

While testing scheduled publication for this very article, I discovered a little wrinkle in my authoring workflow. I initially tried setting `EXPORT_DATE` to a future date, but when I mark an article as `DONE`, Org automatically adds a `CLOSED` timestamp with the current time. [ox-hugo](https://ox-hugo.scripter.co/doc/dates/) gives that timestamp precedence over `EXPORT_DATE` when generating Hugo's `date` field, so the article would be published immediately!

It turns out there is a much nicer way to do this: use Org's native `SCHEDULED` timestamp (`C-c C-s`, or `M-x org-schedule`). I can keep the `CLOSED` timestamp as a record of when I finished writing, and schedule publication separately. For example, the planning line of a `DONE` article might look like this (note: you need to first schedule the article before closing it to get both timestamps, otherwise you only get `SCHEDULED`)):

```org
CLOSED: [2026-12-14 Mon 10:59] SCHEDULED: <2026-12-21 Mon 09:00>
```

ox-hugo exports the two timestamps into separate fields:

```toml
date = 2026-12-14T10:59:00+01:00
publishDate = 2026-12-21T09:00:00+01:00
draft = false
```

Hugo respects `publishDate` when deciding whether an article is ready to publish, and my publication detector already uses that field.

This led to another wrinkle: Blowfish displays the article's `date`, which in this case is the date I finished writing it rather than the date it will be published. Fortunately, I don't have to modify any of the theme's templates. Hugo allows [configuring the precedence of front matter dates](https://gohugo.io/configuration/front-matter/), so I added the following to `config/_default/hugo.toml`:

```toml
[frontmatter]
  # Use publishDate as the date if available, otherwise fall back to the default.
  date = ["publishDate", ":default"]
```

Now Hugo uses the publication date as the article's date when one is explicitly provided. This also makes chronological ordering consistent with publication. In my tests, the resulting precedence is `SCHEDULED`, then `CLOSED`, then `EXPORT_DATE`.

My workflow is now quite simple: mark an article `DONE` to publish immediately, or give it a future `SCHEDULED` timestamp to publish later. I still use `EXPORT_DATE` for ordering drafts or assigning dates explicitly when there is no completion or publication timestamp. I can check scheduled articles with `hugo list future` before pushing.

{{< tip >}}
Saving a draft article with no `EXPORT_DATE` field causes its date to be rendered as "1 January 0001", which is less than ideal.  I added some code to my Doom Emacs config file to automatically add this timestamp if needed when saving my blog file. Feel free to reuse it from my Doom Config.
{{< /tip >}}


## The unreliable clock {#the-unreliable-clock}

I initially configured the workflow to run once an hour using GitHub Actions' `schedule` trigger. Everything worked in staging, and manually triggering the workflow in production published my first scheduled article. Unfortunately, the automatic executions were few and far between. In one case, I could see only one scheduled execution over many hours.

To rule out a problem with my code, I added a separate heartbeat workflow which did nothing but run `date -u` every five minutes. That did not run on schedule either. [GitHub's documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) mentions that scheduled events can be delayed or dropped under high load. Whatever the precise cause in my case, I needed a more dependable clock!

It turns out Netlify has [scheduled functions](https://docs.netlify.com/build/functions/scheduled-functions/). I added a small [JavaScript function](https://github.com/zzamboni/zzamboni.org/blob/main/netlify/functions/publication-scheduler.mjs) to the my website repository, which calls GitHub's workflow dispatch API every fifteen minutes. The schedule is defined right in the function:

```javascript
export const config = {
  schedule: "7,22,37,52 * * * *",
};
```

The function uses a dedicated fine-grained GitHub token with Actions read/write permission for my website repository, stored in Netlify's environment secrets.

And it works! Since I switched, the scheduled publication checker workflow has triggered every 15 minutes as expected!

{{< figure src="github-scheduled-publications-checker-runs.png" caption="<span class=\"figure-number\">Figure 1: </span>Regular executions of the Scheduled Publications Checker workflow in GitHub." >}}


## How much does it cost? {#how-much-does-it-cost}

After the first night, my Netlify function usage graph looked rather different! But at 96 invocations per day (24 x 4), this amounts to fewer than 3,000 invocations even in a 31-day month, well within the 125,000 monthly invocations included in my plan. The standard GitHub-hosted runners are free for my public repository, and checking does not use any Netlify build minutes.

{{< figure src="netlify-serverless-executions-graph.png" caption="<span class=\"figure-number\">Figure 2: </span>Netlify's serverless executions graph after overnight testing." >}}

So far, the new scheduler has been dispatching the workflow regularly at the expected times. This article will be the first operational test of the scheduler, so if you see it published, it means everything is working as expected.

{{< note title="Update" icon="star" >}}
It worked! The GitHub workflow output confirms it:

{{< figure src="first-article-publication-check.png" caption="<span class=\"figure-number\">Figure 3: </span>Scheduled publication output when new articles are available for publication." >}}
{{< /note >}}

If you want to adapt this to your own site, the [build documentation in my repository](https://github.com/zzamboni/zzamboni.org/blob/main/docs/netlify-builds.md#scheduled-article-publication) has the details, including the required secrets, configuration switches and tests.

Now I just need to get back to finishing those articles I want to schedule 😆
