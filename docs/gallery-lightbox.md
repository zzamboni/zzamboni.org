# Gallery lightbox layout and regression checks

Both the `gallery` shortcode and photoblog galleries use the shared
`assets/js/photo-lightbox.js` and `assets/css/photo-lightbox.css`. The assets
are loaded conditionally by `layouts/partials/extend-head-uncached.html`.
Keep gallery images marked `nozoom` in rendered HTML so Blowfish's regular
image zoom does not attach before GLightbox initializes.

All photo/shortcode galleries within one `.article-content` share a single
GLightbox viewer, in document order. Clicking an image opens its position in
the combined list; navigation, looping and the counter span gallery boundaries.
Closing restores focus to the image originally clicked. Gallery layout is
unchanged. Eligible standalone figures join the same viewer, without gallery
wrappers, width classes or Packery. Figures with exactly one image are eligible;
linked images, explicit `nozoom` opt-outs, inline images outside figures and
multi-image figures remain untouched. Captions and original-resolution sources
are preserved, including images inside `picture` elements. Galleries outside
an article remain independent.

`assets/js/medium-zoom.js` retains Blowfish's zoom instance as
`window.siteImageZoom`. The lightbox initializer detaches the images it takes
over from that instance before adding its own handlers. Keep the theme zoom
initializer before `photo-lightbox.js` in deferred script order. Pages with
figures load lightbox assets even without a gallery shortcode, but do not load
Packery just for standalone images. The older automatic gallery-wrapping
experiment is still stashed and is not required by this implementation.

## Responsive image sizing and gallery markup

The `figure` shortcode, Markdown image render hook and photoblog gallery
share `layouts/partials/responsive-image.html`. Images up to 800 pixels wide
use the original directly. Wider images have an 800-pixel candidate and a
second candidate up to 1280 pixels, capped at the original width. The
`srcset` descriptors always report actual pixel widths; smaller images are
never upscaled during the build. Intrinsic dimensions and the original
`data-zoom-src` remain unchanged. The theme's sizing policy and optimization
opt-outs for figures and Markdown still apply.

The `gallery` shortcode adds its default `figureClass` only to figures
without a class attribute, including figures with other attributes. It
preserves explicitly supplied classes and alternative text, and adds
`nozoom` as a class token and an empty `alt` only when needed. Source
resolution operates on the actual `src` attribute, not `data-src` or
`data-zoom-src`. If a remote gallery image cannot be fetched during a build,
its URL is retained and Hugo emits a warning for fetch errors.

Regression checks: `python -m unittest discover -s scripts/tests -p
'test_responsive_images.py'` and `test_figure_links.py` (with Hugo on PATH).

## Images linking to pages

The local `figure` shortcode accepts ox-hugo's `link` parameter as an alias
for Blowfish's `href` (`href` wins if both are present). This keeps Org attachment
paths automatic:

```org
#+ATTR_HTML: :link https://example.org/ :class nozoom
[[attachment:post-link.png]]
```

Keep linked images outside explicit galleries, which intentionally open images
in GLightbox. The `nozoom` class prevents Blowfish's regular zoom from competing
with the link. This override otherwise follows the theme's figure shortcode;
it is detected automatically by the theme-update override review.

## Captions

The shared initializer passes each image's rendered `figcaption` to GLightbox's
native bottom description panel, preserving formatting and links. Missing or
whitespace-only captions produce no panel; image alt text remains an accessible
description and is not used as a caption fallback. Photoblog galleries currently
have no per-image captions, so their appearance is unchanged.

Captioned slides move the image counter to the top to avoid covering the panel.
Tab navigation includes links in the active caption, and mobile captions display
in full rather than using GLightbox's truncated "See more" text. The native mobile
panel supports scrolling for long captions. Local CSS gives caption text explicit
contrast instead of inheriting the site's light/dark text color on a white panel.

Run `node --test scripts/tests/photo-lightbox.test.mjs` for caption mapping tests.
Browser checks should also cover formatted/link captions, captioned-to-uncaptioned
navigation, keyboard focus, counter placement and desktop/mobile readability.

## Why the scroll-lock overrides are necessary

Blowfish centers its max-width body using `m-auto`. GLightbox 3.3.1 injects
a `.gscrollbar-fixer` right margin to compensate for a hidden scrollbar.
Overriding that margin with **zero** also breaks centering: the left margin
remains automatic, moving the entire body to the right.

Measurements on the local draft article, with a 1600px viewport and an 8px
scrollbar, confirmed this on 2026-10-27 (Blowfish 3.9.0 / Hugo 0.167.0):

| Element | Closed x | Open with old override | Open with fix |
| --- | ---: | ---: | ---: |
| Body | 156 | 312 | 156 |
| Article | 284 | 440 | 284 |
| Sticky ToC | 1080 | 1236 | 1080 |

The CSS now keeps the body's right margin automatic, reserves the root
scrollbar gutter, and locks overflow only on `html`. Body overflow stays
visible: making the body a scroll container changes the sticky ToC's
scrolling ancestor. Leaving both elements unlocked avoids that problem but
allows wheel/key scrolling behind the modal, so it is not sufficient.

The scrollbar thumb disappears during the lock, but its space remains;
document rectangles and scroll position stay unchanged. `clientWidth` alone
is not a reliable layout-shift check: Chromium reports 1600 while locked
versus 1592 before, although the root bounding rectangle remains 1592 wide.
See the [CSS scrollbar-gutter specification](https://www.w3.org/TR/css-overflow-3/#scrollbar-gutter-property).
No vendored library changes or JavaScript lifecycle workarounds are needed.

## Local verification

Run `mise run serve-drafts`, then check:

- `/post/my-blogging-setup-in-2026-more-ways-to-write-reducing-friction/`
  for shortcode galleries with a sticky ToC.
- `/post/2026-09-30-eclipse-photos-fac55636/` for a multi-photo gallery
  without a ToC.
- `/post/2026-10-06-a-perfect-spiderweb-1d814727/` for single-photo controls.

At wide desktop, laptop and mobile widths, compare `getBoundingClientRect()`
for `html`, `body`, `article`, `.article-content` and `.toc`, plus `scrollY`,
before, during and after opening. Sample animation frames, not just settled
states. Check navigation/counters, wheel/PageDown background locking, touch
swipes, Tab trapping, Escape, close-button dismissal and restored focus.
Check outside-click dismissal on desktop; GLightbox deliberately disables it
on mobile. Also verify ordinary non-gallery image zoom still opens alone.

Local Chromium automation covered desktop (1600/1280px), mobile emulation
(390px), reduced motion, multi-photo and single-photo galleries. Real-device
Safari/Firefox behavior and the deployed staging site still need a manual
check. Browser emulation is not a substitute for those checks.

## Accessible screenshots and image links

For a figure with a descriptive caption, the existing figure shortcode
automatically uses the caption as alt text, whether the figure is standalone or
inside a gallery. It converts Markdown and HTML to plain text and omits the
figure number added by ox-hugo. The visible caption is unchanged, including
its formatting and links.

```org
#+caption: Compass settings with clipboard history and snippets enabled.
[[attachment:launcher-settings.png]]
```

For an uncaptioned image, supply `#+attr_html: :alt ...`. If a caption is not
an adequate description, an explicit alt takes precedence over the caption.
An explicit empty `alt=""` in the normal Hugo figure shortcode is preserved
for deliberately decorative images.

For a clickable image that goes to another page, describe the destination or
action rather than the filename:

```org
#+attr_html: :class nozoom :alt Browse my book bundle on Leanpub.
[[https://leanpub.com/b/diego][file:img/book-bundle-cover.png]]
```

Keep the exported Markdown in sync (ox-hugo exports the caption and any
explicit alt attribute to Hugo's figure shortcode). In Pages CMS and legacy
Markdown, use the normal
`![Description](image.png)` syntax; in legacy HTML use the image's `alt`
attribute. Meaningful captions remain separate from alt text. Use empty alt
text for intentionally decorative images, especially icons next to an
already-labeled link.

For lightbox links with no accessible name, the shared initializer supplies
an action label from the figure caption or a numbered "Open image" fallback.
It does not replace meaningful alt text, override explicit link names, or
invent an image description.

The December 2026 accessibility pass prioritized authored tutorial
screenshots, linked images and broken local references. Historical photo
archives, tiny decorative/ranking icons, images in externally included
configuration articles and external link availability remain separate
review tasks.
