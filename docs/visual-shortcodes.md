# Layout and action cards in Org mode

Use these blocks/macros in `content-org/zzamboni.org`, then export with ox-hugo
as usual. No additional metadata registry is required.

## Responsive columns and feature cards

`feature-grid` accepts `:columns 2`, `:columns 3` (the default), or
`:columns 4`. This is the maximum number of columns; the grid wraps according
to the actual article width, balances incomplete rows, and centers standalone
action tiles. `column` is an undecorated wrapper for arbitrary content.

```org
#+attr_shortcode: :columns 2
#+begin_feature-grid
#+begin_column
*Option A*

Explanation of the first option.
#+end_column
#+begin_column
*Option B*

Explanation of the second option.
#+end_column
#+end_feature-grid
```

`feature` preserves the Blowfish feature card with an optional image in place
of its icon. The paired block can include descriptive text; the existing
`feature(icon,title,url,label,image)` macro creates a card without a body.

```org
#+attr_shortcode: :columns 2
#+begin_feature-grid
#+attr_shortcode: :title Emacs :image img/emacs-logo.svg :url https://www.gnu.org/software/emacs/
#+begin_feature
An extensible text editor.
#+end_feature
#+attr_shortcode: :title Elvish :image img/elvish-logo.svg :url https://elv.sh/
#+begin_feature
An expressive programming language and shell.
#+end_feature
#+end_feature-grid
```

## iOS Shortcut and Scriptable cards

The existing macros are unchanged:

- `shortcut(icon,title,iCloud-shortcut-ID,image)`
- `scriptable(icon,title,url,image,title2)`

Omit either the icon or the image (an image takes precedence). The entire card
links to the supplied destination; the card automatically adapts to the site's
light/dark theme. A Scriptable card displays the app badge. URLs ending in
`.scriptable` (including pinned release links) have a download action label;
other Scriptable URLs have a view label. The optional second title is still
supported.

All three card types share artwork resolution: page-bundle resources first,
then global Hugo assets, with a static/site-relative or remote URL fallback.
Images are decorative in the cards, as the adjacent title identifies the link.

## Tags page

The existing `tagcloud` shortcode now renders an automatically generated
topic directory using Hugo taxonomy terms and Blowfish's own term-link
partial. The ten most-used topical tags appear first; format tags
(`zznippets`, `linky`, and `photos`) remain in the complete A–Z directory but
not in the popular list. Counts and destinations come directly from Hugo.

All tags remain available with JavaScript disabled. On narrow screens the
directory is initially collapsed when JavaScript is enabled; entering a
case-insensitive query opens it and filters the entire directory. The filter
also ignores accents, spaces, hyphens and underscores. Escape clears it.
The alphabet links jump directly to a letter when not filtering.
