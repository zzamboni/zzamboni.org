"""Exercise the shared responsive image sizing with actual Hugo output."""
from html.parser import HTMLParser
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[2]


class Images(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.images = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            self.images.append(dict(attrs))


def png(width, height):
    """A small, dependency-free raster fixture of known dimensions."""
    def chunk(kind, data):
        return (struct.pack('>I', len(data)) + kind + data +
                struct.pack('>I', zlib.crc32(kind + data)))
    return (b'\x89PNG\r\n\x1a\n' +
            chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress((b'\x00' + b'\xff\x00\x00' * width) * height)) +
            chunk(b'IEND', b''))


@unittest.skipUnless(shutil.which('hugo'), 'Run under mise exec to provide Hugo')
class ResponsiveImageTests(unittest.TestCase):
    def test_real_candidate_dimensions(self):
        with tempfile.TemporaryDirectory(prefix='zzamboni-responsive-') as temp:
            site = Path(temp)

            def put(path, content):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, bytes):
                    target.write_bytes(content)
                else:
                    target.write_text(content)

            for template in ('layouts/shortcodes/figure.html',
                             'layouts/_default/_markup/render-image.html',
                             'layouts/partials/photo-gallery.html',
                             'layouts/partials/responsive-image.html'):
                put(template, (ROOT / template).read_text())
            put('layouts/shortcodes/photos.html', '{{ partial "photo-gallery.html" .Page }}')
            put('layouts/_default/single.html', '{{ .Content }}')
            widths = (144, 800, 1000, 1280, 1600)
            for width in widths:
                put(f'assets/image-{width}.png', png(width, 32))

            frontmatter = '+++\ntitle="Test"\nphotos=[' + ','.join(
                f'"/image-{w}.png"' for w in widths) + ']\n+++\n'
            put('content/figures.md', frontmatter + '\n\n'.join(
                '{{< figure src="image-%s.png" >}}' % w for w in widths))
            put('content/markdown.md', frontmatter + '\n\n'.join(
                f'![Example](image-{w}.png)' for w in widths))
            put('content/photos.md', frontmatter + '{{< photos >}}')
            put('assets/vector.svg', '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="10"/>')
            put('content/other.md', frontmatter +
                '{{< figure src="vector.svg" >}}\n\n![Vector](vector.svg)\n\n' +
                '{{< figure src="https://example.org/image.png" >}}\n\n' +
                '![Remote](https://example.org/image.png)')

            def build(disabled=False):
                put('hugo.toml', 'baseURL="https://example.org/"\n[params]\n'
                    f'disableImageOptimization={str(disabled).lower()}\n'
                    f'disableImageOptimizationMD={str(disabled).lower()}\n')
                result = subprocess.run(['hugo', '--source', str(site)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            def images(page):
                return Images((site / 'public' / page / 'index.html').read_text()).images

            def actual_width(url):
                data = (site / 'public' / url.lstrip('/')).read_bytes()
                self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
                return struct.unpack('>I', data[16:20])[0]

            build()
            for page in ('figures', 'markdown', 'photos'):
                self.assertEqual(len(images(page)), len(widths))
                for width, img in zip(widths, images(page)):
                    with self.subTest(page=page, width=width):
                        self.assertEqual(int(img['width']), width)
                        self.assertEqual(int(img['height']), 32)
                        self.assertEqual(img['data-zoom-src'], f'/image-{width}.png')
                        self.assertEqual(actual_width(img['data-zoom-src']), width)
                        self.assertEqual(actual_width(img['src']), min(width, 800))
                        if width <= 800:
                            self.assertNotIn('srcset', img)
                            self.assertNotIn('sizes', img)
                            self.assertEqual(img['src'], img['data-zoom-src'])
                        else:
                            candidates = []
                            for item in img['srcset'].split(','):
                                url, descriptor = item.split()
                                self.assertEqual(actual_width(url), int(descriptor[:-1]))
                                candidates.append(actual_width(url))
                            self.assertEqual(candidates, [800, min(width, 1280)])
                            self.assertIn('sizes', img)
            for img in images('other'):
                self.assertNotIn('srcset', img)
                self.assertNotIn('data-zoom-src', img)
            build(disabled=True)
            for page in ('figures', 'markdown'):
                for width, img in zip(widths, images(page)):
                    self.assertEqual(img['src'], f'/image-{width}.png')
                    self.assertNotIn('srcset', img)
