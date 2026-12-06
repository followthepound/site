import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PagesTest(unittest.TestCase):
    def test_pages_are_built_from_fragments(self):
        r = subprocess.run([sys.executable, str(ROOT / 'scripts/build_pages.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_old_section_links_have_a_page(self):
        page_map = (ROOT / 'assets/js/page-map.js').read_text()
        for section in ['procurement', 'representatives-pay', 'nhs-trusts', 'scotland-gp', 'council-spending-wales',
                        'grants', 'civil-service-pay', 'regional-spending', 'project-detail-2025', 'nista', 'calculator', 'data-sources']:
            self.assertIn(f'"{section}":', page_map)


if __name__ == '__main__':
    unittest.main()
