# Search and RSS discovery

The site uses Blowfish's built-in Fuse search and search modal. Its small
`layouts/_default/index.json` override removes the home page, Blog section
index, and generic taxonomy indexes (Tags, Authors and Categories) from the
client-side search results. Individual tag and series pages, the curated
Series directory, articles, books, and other informational pages remain
searchable. The pages themselves and the sitemap are unchanged.

The search index limits displayed summaries to approximately 220 characters
at word boundaries (with an ellipsis when truncated). It still indexes the
full plain-text article content, and respects Blowfish's `excludeFromSearch`
front matter parameter. Note that using that parameter also excludes the
page from Blowfish's sitemap; the search-only filter avoids this side effect.

The homepage advertises `/post/index.xml` as its RSS autodiscovery URL,
matching its visible Subscribe link. This is implemented in the existing
`layouts/partials/head.html` override. The original site-wide feed at
`/index.xml`, individual section feeds and tag feeds are unchanged.

For local checks, run `mise run serve` and search for Hammerspoon or Emacs:
the generic Tags directory should not appear, but the individual tag and
series pages should. Search for an older long-summary article, such as
"Airmail tip", to check the excerpt. The search regression test runs with
`mise exec -- python3 -m unittest discover -s scripts/tests -p test_search_index.py`.
