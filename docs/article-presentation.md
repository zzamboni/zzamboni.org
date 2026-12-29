# Article presentation and social previews

## Article headers

The Blowfish background hero and scroll fade remain intact. The rules at the end
of `assets/css/custom.css` strengthen the fade overlay and metadata contrast on
single articles, and scale long titles down on small screens. Lists, home page,
article body typography, TOC, zen mode, and all article tags are unchanged.

## Social sharing

Hugo's native Open Graph and Twitter Card templates share an image resolver.
The site override in `layouts/partials/_funcs/get-page-images.html` adds support
for Blowfish's existing `featureimage` front matter (including translated
siblings), native bundle feature/cover/thumbnail resources, and photoblog
feature photos. Explicit Hugo `images` front matter takes priority.

Automatically selected local raster images must be at least 200 × 200 pixels.
WebP images are converted to JPEG for preview compatibility, and large images
are fitted within 1200 × 1200 without cropping. The original feature images
remain unchanged. SVGs, tiny thumbnails, and missing images fall back to the
branded raster image configured in `config/_default/params.toml` under
`images` (Hugo's native site-wide fallback). Blowfish's
`defaultSocialImage` is supported if no site-wide `images` is set.

Because the resolver overrides a Hugo internal partial, review it against
Hugo's embedded implementation when upgrading Hugo. The normal Hugo social
templates remain responsible for the tags and Twitter card type.

To test with the repository's pinned Hugo version:

```sh
mise exec -- python -m unittest discover -s scripts/tests -p test_social_images.py
```
