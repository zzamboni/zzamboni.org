# Leanpub cards

The `leanpubbook` shortcode renders a native, responsive link card instead of a
third-party iframe. It uses the existing book page's title, summary and cover image,
resizes the cover locally with Hugo, and links directly to Leanpub. Pricing
remains on Leanpub, rather than being copied into the site.

Use the Org macro as follows:

```org
{{{leanpubbook(lit-config)}}}
{{{leanpubbook(lit-config,layout="right")}}}
```

Use `layout="right"`, `layout="left"` or `layout="block"` for new calls.
The default is a centered horizontal block; the legacy `style="float:right"`
and `style="float:left"` arguments select the corresponding float.
The old iframe `height` argument is accepted but no longer needed. Floats
stack on the same side and become full-width blocks on smaller screens.
Floating cards preview up to five lines of the summary; block layouts show
the entire summary.

To add a publication, create its book page in the Org file under **Books section**
with an `:export_file_name:` matching the Leanpub slug, an explicit description
block (`#+begin_description`, exported as `summary`) and a `featureimage`
parameter. For example, `leanpubbook(learning-hammerspoon)` resolves
`content/book/learning-hammerspoon.md` automatically. No separate data file
or Leanpub-specific front matter is needed.

For a course, use `leanpubbook(c/cissp-training)`; the `c/` prefix selects the
Leanpub course URL, and the local page is `content/book/cissp-training.md`.
Both historical CISSP embed paths are still supported. Unknown slugs render
a text-only link to Leanpub; pages without explicit summaries omit the blurb.

The previous `/book/cfengine/` and `/book/hammerspoon/` URLs are retained as
aliases in the renamed book pages and emitted as Netlify redirects.

Book and ox-leanpub pages have explicit summaries copied from their existing
introductions, so card labels do not appear in listings and search snippets.

The styling lives in `assets/css/custom.css`. Run the focused template test
with `mise exec -- python -m unittest discover -s scripts/tests -p test_leanpubbook.py`.
