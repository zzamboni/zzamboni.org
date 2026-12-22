+++
title = "Bringing my JSON Resume CV home to Hugo"
author = ["Diego Zamboni"]
summary = "How I brought my JSON Resume CV and publications list into Hugo, and extracted the renderer into a reusable Hugo module."
date = 2026-12-21T23:45:00+01:00
publishDate = 2027-01-12T15:00:00+01:00
tags = ["cv", "jsonresume", "hugo", "blowfish", "blogging"]
draft = false
creator = "Emacs (Org mode + ox-hugo)"
featureimage = "img/generated/2026-10-18-bringing-json-resume-cv-home-to-hugo.webp"
series = ["My website setup"]
series_order = 11
+++

Last year I wrote about [moving my CV from Org and LaTeX to JSON Resume]({{< relref "2026-02-10-porting-cv-to-jsonresume" >}}), and later about [extracting the build system into `resume-toolkit`]({{< relref "2026-03-27-from-personal-cv-pipeline-to-reusable-toolkit" >}}). That solved a problem I had wrestled with for years: keeping the content separate from how it is presented, while producing good-looking HTML and PDF versions of both my CV and publications.

There was one rough edge left: The CV on [my website]({{< relref "vita" >}}) was still a separate, pre-rendered HTML page using the [Eventide](https://github.com/zzamboni/jsonresume-theme-eventide) theme. It looked good, but it did not quite belong to the rest of the site, which uses [Hugo](https://gohugo.io/) and the [Blowfish](https://blowfish.page/) theme. I matched the colors and styling as much as I could within the Eventide theme, but nonetheless it had its own navigation and styling. I wanted the CV to feel like part of the website without losing the independence I had worked so hard to create.

{{< tip >}}
If you just want to render a JSON Resume file in your Hugo website, head over to [`hugo-jsonresume`](https://github.com/zzamboni/hugo-jsonresume) for detailed installation and use instructions. Read on if you want to hear a bit more about the backstory.
{{< /tip >}}


## One source, several presentations {#one-source-several-presentations}

My CV data still lives in [`zzamboni/vita`](https://github.com/zzamboni/vita) in JSON Resume format, along with the input BibTeX files and images used in my CV. [`resume-toolkit`](https://github.com/zzamboni/resume-toolkit) still generates the standalone HTML and the PDF documents, and Eventide is still useful independently of my website.

The new Hugo integration is simply another consumer of the JSON Resume data. The distinction matters: I can change my website theme without changing the source of my CV, and I can use the same source to produce documents that have nothing to do with Hugo.

The flow now looks like this:

{{< mermaid >}}
flowchart TD
  source["<a href='https://github.com/zzamboni/vita'>zzamboni/vita</a>:\nJSON Resume,\nBibTeX and\nimages"]
  toolkit["<a href='https://github.com/zzamboni/resume-toolkit'>resume-toolkit</a>"]
  downloads["PDF and BibTeX\ndownloads"]
  publications["Normalized\npublications\nJSON"]
  hugo["Hugo / Blowfish\nwith\n<a href='https://github.com/zzamboni/hugo-jsonresume'>hugo-\njsonresume</a>"]
  pages["<a href='/vita/'>/vita/</a> and\n<a href='/vita/publications/'>/publications/</a>"]

source --> toolkit
source -->|JSON Resume\nand images| hugo
toolkit --> downloads
toolkit --> publications
publications --> hugo
hugo --> pages
downloads -->|Static files linked\nfrom the pages| pages
{{< /mermaid >}}


## Letting Hugo do the rendering {#letting-hugo-do-the-rendering}

The  [`hugo-jsonresume`](https://github.com/zzamboni/hugo-jsonresume) Hugo module adds a new native `jsonresume` page type with two specialized layouts: `cv` and `publications`. They use the site's Blowfish layout, header, footer and table of contents, effectively rendering the JSON Resume data within the Blowfish framework. Small Hugo templates render the sections and entries, and scoped CSS handles the details that are specific to a CV.

The presentation code is deliberately separated from the public URL: the module's `jsonresume` type and the `cv` or `publications` layout are specified in the frontmatter of the corresponding pages, while the data snapshots live under `data/jsonresume/`.

The benefits are obvious in the visual presentation and the navigation! The same navigation and overall look that surround my posts now surround the CV as well.


## Extracting a standalone Hugo module {#extracting-a-standalone-hugo-module}

I did the initial development within my website repository, but once the integration worked, I extracted it into [`hugo-jsonresume`](https://github.com/zzamboni/hugo-jsonresume) so other sites can use it without copying templates and CSS from mine.

It is a Hugo Module with two integrations: `blowfish`, the default I use here, and `generic` for integration into other Hugo themes. The generic renderer inherits the host's typography and colors and can also be embedded through shortcodes. Neither integration installs a theme, depends on Eventide, or runs `resume-toolkit` during a Hugo build. The host owns the content pages, JSON data, images, and downloadable files; the module only supplies the rendering.

The table of contents is configurable at both page and module level. In the Blowfish integration it also respects the theme's article setting; for compatibility, the CV falls back to Eventide's `meta.themeOptions.showTableOfContents` (specified within the JSON Resume file) when no higher-priority setting is present. The [module documentation](https://github.com/zzamboni/hugo-jsonresume#table-of-contents) has the exact precedence, including how the publications page differs.

For a site already using Blowfish and [initialized for Hugo Modules](https://gohugo.io/hugo-modules/use-modules/#import), installation can be done easily by adding an import to `config/_default/module.toml`:

```toml
[[imports]]
  path = "github.com/zzamboni/hugo-jsonresume"
```

The module will be downloaded and installed the next time Hugo runs. This will create or update the `go.mod` and `go.sum` files to reflect the specific version being used.

See the [Hugo documentation on modules](https://gohugo.io/hugo-modules/use-modules/) for more details.


## Rendering CV / publications in your Hugo site {#rendering-cv-publications-in-your-hugo-site}

A page such as `content/vita/_index.md` (you can put it anywhere in your site) selects the renderer through its front matter:

```toml
+++
title = "Curriculum Vitae"
type = "jsonresume"
layout = "cv"
+++
```

Similarly, a publications page can be generated by using the `publications` layout. By default the module expects the publications page to be a subpage of the main CV page (e.g. `content/vita/publications.md`), although this can be configured.

```toml
+++
title = "Publications"
type = "jsonresume"
layout = "publications"
+++
```

The default inputs are `data/jsonresume/resume.json` and, optionally, `data/jsonresume/publications.json`. The latter is normalized JSON produced by `resume-toolkit`, not raw BibTeX. The [README](https://github.com/zzamboni/hugo-jsonresume#content-and-data) documents the publications child page and configuration options.

There is also an `exampleSite/` using the fictional resume from Eventide's sample editor. A separate `exampleGeneric/` demonstrates the generic integration without a theme. You can see the examples live at <https://zzamboni.github.io/hugo-jsonresume/>, or locally from the module repository root, install Blowfish and start the example:

```elvish
git clone --depth 1 --branch v3.8.0 https://github.com/nunocoracao/blowfish.git exampleSite/themes/blowfish
hugo server --source exampleSite
```

The CV appears at `http://localhost:1313/cv/`.


## Integrating the bibliography {#integrating-the-bibliography}

The CV itself was relatively straightforward because JSON Resume is already structured data. Publications were more complicated. Their source is BibTeX, including LaTeX commands and braces that should not appear literally on a web page. I also wanted to keep the established grouping of books, papers, presentations, patents, and other work.

Instead of trying to get Hugo to parse BibTeX, I added a JSON export to `resume-toolkit`'s existing publications pipeline so the HTML and JSON outputs share the same normalization, selection, ordering, and section titles. That output includes data such as properly formatted titles and the links for the PDF and aggregated BibTeX downloads.

There is a useful boundary here: **resume-toolkit knows about BibTeX; Hugo knows about HTML pages**.


## Fine tuning {#fine-tuning}

As usual, most of the remaining work was in the details: proper linking to PDF and BibTeX files, visual fine tuning for alignment, etc.

I also wanted certain navigation links to appear in the standalone Eventide version but not inside Hugo, where the site's navigation already provides them. A small, renderer-independent `role` field on the link, combined with Hugo's `excludeLinkRoles` setting, solved that without forcing website-specific behavior into the toolkit.


## Where things stand {#where-things-stand}

I'm very happy with the result not just because it looks more integrated, but because the underlying pieces remain separately useful: `resume-toolkit` produces the documents and normalized data, Eventide provides the standalone HTML presentation, and `hugo-jsonresume` brings the same data into Hugo.

The next improvement is to make data synchronization less manual. At the moment, updating the website involves generating the files from `zzamboni/vita` and copying the relevant JSON, PDFs, BibTeX, and images to the Hugo repository. I plan to turn that into a manually triggered GitHub workflow that proposes a pull request rather than deploying automatically.

I'm most happy about the clean architecture: **one source of truth, multiple outputs**.
