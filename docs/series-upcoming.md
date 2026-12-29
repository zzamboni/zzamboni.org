# Series reading order and upcoming articles

Series landing pages under `/series/<name>/` display the suggested reading
order using Blowfish's existing `series_order` front matter, with Part 1 marked
“Start here”. They keep the theme's term header and article summaries. The
complete reading path is shown on one page rather than paginated by date.

Set `series_supplement = true` on an article to place it under **Additional
resources** rather than in the numbered reading path. For Org-authored
articles, use `:series_supplement true` in the existing
`export_hugo_custom_front_matter+` property alongside the series and order.
Published articles without a positive order also appear as resources.

The landing page and Blowfish's article series navigation share the
`series/entries.html` helper. It includes unpublished parts as plain text
with an “Upcoming” label. Published parts retain their links and the current
article retains its usual label in article navigation.

The metadata helper reads only TOML front matter from Markdown under
`content/post/`, recursively, once per build through `partialCached`. It
includes drafts and future-dated articles with a series and part number.
There is no separate list to maintain; the relevant metadata is `title`,
`series`, `series_order`, `series_supplement`, `draft`, and
`publishDate` (or `date`). Only titles and part numbers are exposed; bodies
and summaries are not used. Do not assign series metadata to an unpublished
article whose working title should remain private.

Entries already present in Hugo's series collection take precedence, so
a preview build with drafts and future content enabled keeps working links.
Publishing an article automatically replaces its Upcoming row with a link.
Part numbers should be unique within a series.

## Local review

Run `mise run serve` for production behavior and `mise run serve-drafts` for
draft previews. Check the Learning Hammerspoon landing page: Getting Started
comes first, the two Lua installments are in order, and the book announcement
is under Additional resources. Check that the My website setup landing page
and article navigation show the same ordered parts; any unpublished parts
should be unlinked Upcoming rows. In a preview build those entries should
link to the articles. Check that those pages are absent from production page
output, search, RSS, and sitemap. Check both desktop and mobile widths and
light/dark appearance.
