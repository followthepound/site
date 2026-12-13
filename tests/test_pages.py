import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / 'src/lib/pages.json').read_text())


def fragment_ids():
    ids = {}
    for page in CONFIG['pages']:
        body = (ROOT / 'src/fragments' / f"{page['slug']}.html").read_text(encoding='utf-8')
        for i in re.findall(r'\sid="([^"]+)"', body):
            ids.setdefault(i, set()).add(page['slug'])
    return ids


class PagesTest(unittest.TestCase):
    """The Astro build (src/) does the same checks; these run without Node."""

    def test_every_page_has_a_fragment_menu_and_scripts(self):
        for page in CONFIG['pages']:
            self.assertTrue((ROOT / 'src/fragments' / f"{page['slug']}.html").exists(), page['slug'])
            if page['slug'] != 'index':
                self.assertIn(page['group'], CONFIG['menus'], page['slug'])
            for name in page['scripts'] + CONFIG['common_scripts']:
                if name != 'page-map.js':
                    self.assertTrue((ROOT / 'assets/js' / name).exists(), name)

    def test_ids_are_unique_across_pages(self):
        for i, pages in fragment_ids().items():
            self.assertEqual(len(pages), 1, f'id "{i}" is on {sorted(pages)}')

    def test_old_section_links_have_a_page(self):
        ids = fragment_ids()
        for section in ['procurement', 'representatives-pay', 'nhs-trusts', 'scotland-gp', 'council-spending-wales',
                        'grants', 'civil-service-pay', 'regional-spending', 'project-detail-2025', 'nista', 'calculator', 'data-sources']:
            self.assertIn(section, ids)


if __name__ == '__main__':
    unittest.main()
