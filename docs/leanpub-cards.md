# Leanpub cards

The `leanpubbook` shortcode renders a native, responsive link card instead of a
third-party iframe. It uses the existing book page's title and cover image,
resizes the cover locally with Hugo, and links directly to Leanpub. Pricing
remains on Leanpub, rather than being copied into the site.

The existing Org macro and its exported shortcodes are unchanged:

```org
{{{leanpubbook(lit-config)}}}
{{{leanpubbook(lit-config,style="float:right")}}}
```

Use `layout="right"`, `layout="left"` or `layout="block"` for new calls.
The default is a centered horizontal block; the legacy `style="float:right"`
and `style="float:left"` arguments select the corresponding float.
The old iframe `height` argument is accepted but no longer needed. Floats
stack on the same side and become full-width blocks on smaller screens.

To add a publication, add an entry to `data/leanpub.yaml` keyed by the Leanpub
slug. The entry references the existing `content/book/` page and supplies a
brief description for the card. Its cover is taken from the page's
`featureimage` parameter. Unknown slugs still render a text-only link to
Leanpub. Both historical CISSP embed paths are mapped to `c/cissp-training`.

Book and ox-leanpub pages have explicit summaries copied from their existing
introductions, so card labels do not appear in listings and search snippets.

The styling lives in `assets/css/custom.css`. Run the focused template test
with `mise exec -- python -m unittest discover -s scripts/tests -p test_leanpubbook.py`.
