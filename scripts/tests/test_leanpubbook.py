"""Exercise the native Leanpub shortcode against the existing book metadata."""
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]


class CardHTML(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.cards = []
        self.links = []
        self.images = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        if 'leanpub-card' in classes:
            self.cards.append(classes)
        if tag == 'a':
            self.links.append(attrs)
        if tag == 'img':
            self.images.append(attrs)
        if tag == 'iframe':
            raise AssertionError('Native cards must not embed iframes')


@unittest.skipUnless(shutil.which('hugo'), 'Run under mise exec to provide Hugo')
class LeanpubBookTests(unittest.TestCase):
    def test_cards_and_legacy_arguments(self):
        with tempfile.TemporaryDirectory(prefix='zzamboni-leanpub-') as folder:
            site = Path(folder)

            def put(path, text):
                target = site / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)

            for path in ['layouts/shortcodes/leanpubbook.html', 'i18n/en.yaml']:
                put(path, (ROOT / path).read_text())
            put('hugo.toml', 'baseURL="https://example.org/"\n')
            put('layouts/_default/single.html',
                '<div id="summary">{{ .Summary | plainify }}</div>{{ .Content }}')

            books = ['learning-cfengine', 'learning-hammerspoon', 'lit-config',
                     'emacs-org-leanpub', 'utilerias-unix', 'c/cissp-training']
            metadata = {}
            cases = []
            for slug in books:
                page = Path(slug).name
                path = f'content/book/{page}.md'
                frontmatter = (ROOT / path).read_text().split('+++', 2)[1]
                params = tomllib.loads(frontmatter)
                metadata[slug] = params
                # Render a book's own shortcode too: metadata lookup must
                # never recursively invoke the page's generated summary.
                put(path, f'+++{frontmatter}+++\n{{{{< leanpubbook book="{slug}" >}}}}')
                cover = params['featureimage']
                target = site / 'assets' / cover
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / 'assets' / cover, target)
                title = params['title'].removeprefix('Course: ')
                cases.append((slug, 'style="float:right" height="360"', slug, title,
                              'right', True))

            # A new publication needs only its matching book filename and
            # front matter, with no registration in a separate data file.
            put('content/book/future-book.md', '+++\ntitle="Future book"\n'
                'summary="A newly added publication."\n+++\n'
                '{{< leanpubbook book="future-book" >}}')
            metadata['future-book'] = {'summary': 'A newly added publication.'}
            # A self-referencing book without an explicit summary must not
            # recurse through .Summary or generate a blurb from its own card.
            put('content/book/no-summary.md', '+++\ntitle="No summary"\n+++\n'
                '{{< leanpubbook book="no-summary" >}}\n\nArticle text.')

            cases += [
                ('c/leanpub/cissp-training', 'style="float:right" height=250',
                 'c/cissp-training', 'CISSP Training', 'right', True),
                ('courses/leanpub/cissp-training', 'style="float:right" height="400"',
                 'c/cissp-training', 'CISSP Training', 'right', True),
                ('lit-config', '', 'lit-config', 'Literate Config', 'block', True),
                ('lit-config', 'style="float: left"', 'lit-config', 'Literate Config',
                 'left', True),
                ('lit-config', 'style="float:right" layout="block"', 'lit-config',
                 'Literate Config', 'block', True),
                ('future-book', '', 'future-book', 'Future book', 'block', False),
                ('no-summary', '', 'no-summary', 'No summary', 'block', False),
                ('new-book', '', 'new-book', 'New book', 'block', False),
            ]
            for i, (slug, args, *_) in enumerate(cases):
                put(f'content/case-{i}.md', '+++\ntitle="Test"\n+++\n'
                    f'{{{{< leanpubbook book="{slug}" {args} >}}}}')
            put('content/multiple.md', '+++\ntitle="Multiple"\n+++\n'
                '{{< leanpubbook book="lit-config" style="float:right" >}}\n'
                '{{< leanpubbook book="learning-hammerspoon" style="float:right" >}}\n\n'
                'Article text.')
            subprocess.run(['hugo', '--source', str(site)], check=True,
                           capture_output=True, text=True)

            for i, (_, _, destination, title, layout, has_cover) in enumerate(cases):
                with self.subTest(destination=destination, layout=layout):
                    html = (site / f'public/case-{i}/index.html').read_text()
                    card = CardHTML(html)
                    self.assertEqual(len(card.cards), 1)
                    self.assertIn(f'leanpub-card--{layout}', card.cards[0])
                    self.assertEqual(card.links[0]['href'], f'https://leanpub.com/{destination}')
                    self.assertIn(f'>{title}<', html)
                    self.assertIn('View on Leanpub', html)
                    description = re.search(r'class="leanpub-card__description">(.*?)</span>', html)
                    expected = metadata.get(destination, {}).get('summary')
                    if expected:
                        self.assertIsNotNone(description)
                        self.assertEqual(unescape(description[1]), expected)
                    else:
                        self.assertIsNone(description)
                    self.assertNotRegex(html, r'(?i)style=.*float:')
                    self.assertEqual(len(card.images), int(has_cover))
                    if has_cover:
                        image = card.images[0]
                        self.assertIn('nozoom', image['class'].split())
                        self.assertEqual(image['alt'], '')
                        self.assertEqual(image['loading'], 'lazy')
                        self.assertLessEqual(int(image['width']), 240)
                        self.assertLessEqual(int(image['height']), 320)
                        self.assertTrue((site / 'public' / image['src'].lstrip('/')).is_file())
                    if destination.startswith('c/'):
                        self.assertRegex(html, re.compile(r'class="leanpub-card__kind">Course<'))

            for slug in books:
                page = Path(slug).name
                html = (site / f'public/book/{page}/index.html').read_text()
                summary = re.search(r'<div id="summary">(.*?)</div>', html, re.S)[1]
                self.assertTrue(summary.strip())
                self.assertNotIn('View on Leanpub', summary)

            for old, slug in [('cfengine', 'learning-cfengine'),
                              ('hammerspoon', 'learning-hammerspoon')]:
                self.assertIn(f'/book/{old}/', metadata[slug]['aliases'])

            multiple = CardHTML((site / 'public/multiple/index.html').read_text())
            self.assertEqual(len(multiple.cards), 2)
            self.assertTrue(all('leanpub-card--right' in card for card in multiple.cards))
