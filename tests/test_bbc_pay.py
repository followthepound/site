import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bbc_pay_parse as bp  # noqa: E402
import import_bbc_pay as ib  # noqa: E402


def page(rows, height=10.6):
    """A pdftotext -bbox page from [(y, [(x, 'text'), ...]), ...]; each word is 5pt wide per character."""
    out = ['<page width="595" height="842">']
    for y, cells in rows:
        for x, t in cells:
            for w in t.split(' '):
                out.append(f'<word xMin="{x:.2f}" yMin="{y:.2f}" xMax="{x + 5 * len(w):.2f}" yMax="{y + height:.2f}">{w}</word>')
                x += 5 * len(w) + 2
    out.append('</page>')
    return '\n'.join(out)


ON_AIR = page([
    (40, [(28, 'Pay disclosures')]),
    (60, [(28, 'Report from the BBC Remuneration Committee of people paid more than £178,000 from licence fee revenue')]),
    (90, [(28, 'Principal programme'), (143, 'Name'), (233, 'Programme commitments'), (458, 'Pay')]),
    (110, [(28, 'News and Current Affairs')]),
    (125, [(28, 'Today'), (143, 'Justin Webb'), (233, 'c. 140 presentation days; Americast'), (458, '£375,000 - £379,999')]),
    (138, [(143, 'Nick Robinson'), (233, 'c. 140 days; Political Thinking; The Today'), (458, '£330,000 - £334,999')]),
    (148, [(233, 'Podcast')]),
    (161, [(28, 'BBC News Channel'), (143, 'Steven Lai'), (233, 'c. 220 presentation days (Singapore)'), (458, '£178,000 - £184,999')]),
    (171, [(28, '(International) *'), (458, 'SGD 310,000 - 314,999')]),
    (184, [(28, 'Radio')]),
    (198, [(28, 'BBC Radio 2'), (143, 'Jo Whiley'), (233, 'c. 180 Radio 2 shows'), (458, '£250,000 - £254,999')]),
    (208, [(233, 'Various other engagements across public service.')]),
    (221, [(143, 'Lee Mack'), (233, 'c. 10 shows')]),
    (240, [(28, 'These individuals are based outside the UK and are paid a local salary, converted into GBP.')]),
])
OFF_AIR = page([
    (40, [(28, 'Off-air')]),
    (60, [(28, 'Pay'), (165, 'Name'), (285, 'Role')]),
    (75, [(28, 'Director-General')]),
    (88, [(28, '£555,000 - £559,999'), (165, 'Tim Davie'), (285, 'Director-General')]),
    (101, [(28, 'Executive Committee')]),
    (114, [(28, '£405,000 - £409,999'), (165, 'Storm Fagan'), (285, 'Chief Technology and Product Officer')]),
    (127, [(165, 'Kerris Bright'), (285, 'Chief Customer Officer')]),
    (140, [(28, '£295,000 - £299,999'), (165, 'Andy Ryan'), (285, 'Director, Technology Support and Operations /Interim Chief Technology')]),
    (150, [(285, 'Officer')]),
    (163, [(28, 'Corporate Functions continued')]),
    (176, [(165, 'Danielle Mulder'), (285, 'Director of Sustainability')]),
    (189, [(28, 'Technology Group and Product Group')]),
    (202, [(28, '£300,000 - £304,999'), (165, 'Jack Whyte'), (285, 'Director, Product Engineering and Data')]),
])
BOARD = page([(60, [(28, 'Name'), (165, 'Role'), (285, 'Pay')]), (75, [(28, 'Someone Else'), (165, 'Non-executive'), (285, '£40,000 - £44,999')])])
EXPENSES = page([
    (40, [(28, 'FULL'), (340, 'DATE'), (450, 'REIMBURSEMENT'), (540, 'PUBLICATION')]),
    (48, [(82, 'GROUPING'), (120, 'SUB TYPE'), (245, 'REASON'), (410, 'AMOUNT')]),
    (56, [(28, 'NAME'), (340, 'INCURRED'), (455, 'AMOUNT'), (545, 'NOTES')]),
    (70, [(28, 'Adam Smyth'), (82, 'Flights'), (120, 'Transaction Fee'), (245, 'BHD/EXT/BHD'), (340, '03/06/2025'), (415, '6.25'), (470, '0.00')]),
    (80, [(120, 'Hospitality for Business')]),
    (85, [(28, 'Adam Smyth'), (82, 'External'), (245, 'Meeting producer'), (340, '01/04/2025'), (415, '110.00'), (470, '0.00'), (540, '2 attendees')]),
    (90, [(82, 'hospitality'), (120, 'Contacts'), (245, 'a new series')]),
])


class PayTables(unittest.TestCase):
    def setUp(self):
        self.on, self.off, self.issues = bp.parse_pay(BOARD + ON_AIR + OFF_AIR)

    def test_on_air_rows(self):
        names = [r['name'] for r in self.on]
        self.assertEqual(names, ['Justin Webb', 'Nick Robinson', 'Steven Lai', 'Jo Whiley', 'Lee Mack'])
        webb = self.on[0]
        self.assertEqual((webb['section'], webb['programme'], webb['band']), ('News and Current Affairs', 'Today', (375000, 379999)))
        self.assertEqual(self.on[1]['programme'], 'Today')  # blank programme cell: same as the row above
        self.assertEqual(self.on[1]['commitments'], 'c. 140 days; Political Thinking; The Today Podcast')

    def test_local_currency_and_wrapped_programme(self):
        lai = self.on[2]
        self.assertEqual(lai['programme'], 'BBC News Channel (International) *')
        self.assertEqual(lai['band'], (178000, 184999))
        self.assertIn('SGD 310,000', lai['local'])

    def test_sections_and_separate_items(self):
        whiley = self.on[3]
        self.assertEqual(whiley['section'], 'Radio')
        self.assertEqual(whiley['commitments'], 'c. 180 Radio 2 shows; Various other engagements across public service.')

    def test_row_without_band_is_reported_and_prose_is_skipped(self):
        self.assertIsNone(self.on[4]['band'])
        self.assertEqual(self.on[4]['commitments'], 'c. 10 shows')
        self.assertEqual(self.issues, ['on-air: no pay band printed for Lee Mack', 'off-air: no pay band printed for Danielle Mulder'])

    def test_off_air_band_carries_down_and_roles_wrap(self):
        by = {r['name']: r for r in self.off}
        self.assertEqual(list(by), ['Tim Davie', 'Storm Fagan', 'Kerris Bright', 'Andy Ryan', 'Danielle Mulder', 'Jack Whyte'])
        self.assertEqual(by['Jack Whyte']['group'], 'Technology Group and Product Group')
        self.assertEqual(by['Kerris Bright']['band'], (405000, 409999))
        self.assertEqual(by['Kerris Bright']['group'], 'Executive Committee')
        self.assertTrue(by['Andy Ryan']['role'].endswith('Interim Chief Technology Officer'))
        self.assertEqual(by['Danielle Mulder']['group'], 'Corporate Functions')
        self.assertIsNone(by['Danielle Mulder']['band'])  # a new group never inherits the band above

    def test_board_table_before_the_disclosures_is_ignored(self):
        self.assertNotIn('Someone Else', [r['name'] for r in self.on + self.off])

    def test_threshold(self):
        self.assertEqual(bp.threshold(ON_AIR), 178000)

    def test_is_name(self):
        self.assertTrue(bp.is_name('Rhodri Talfan Davies'))
        self.assertTrue(bp.is_name("Paddy O'Connell"))
        self.assertFalse(bp.is_name('individuals are based outside the'))
        self.assertFalse(bp.is_name('TELEVISION'))


class Expenses(unittest.TestCase):
    def test_rows_with_wrapped_cells(self):
        rows, issues = bp.parse_expenses(EXPENSES)
        self.assertEqual(issues, [])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], dict(name='Adam Smyth', grouping='Flights', subtype='Transaction Fee', reason='BHD/EXT/BHD',
                                       date='2025-06-03', amount=6.25, notes=''))
        r = rows[1]
        self.assertEqual((r['grouping'], r['subtype'], r['amount']), ('External hospitality', 'Hospitality for Business Contacts', 110.0))
        self.assertEqual(r['reason'], 'Meeting producer a new series')
        self.assertEqual(r['notes'], '2 attendees')

    def test_wrapped_reason_under_amount(self):
        doc = page([
            (40, [(28, 'Full Name'), (100, 'Grouping'), (160, 'Sub-Type'), (220, 'Date Incurred'), (300, 'Reason'), (420, 'Amount £')]),
            (60, [(28, 'Alan Bainbridge'), (100, 'Rail'), (160, 'RAIL'), (220, '14/01/2025'), (300, 'CHESTERFIELD - BIRMINGHAM'), (430, '31.9')]),
            (70, [(420, 'STNS')]),
        ])
        rows, issues = bp.parse_expenses(doc)
        self.assertEqual(issues, [])
        self.assertEqual((rows[0]['reason'], rows[0]['amount']), ('CHESTERFIELD - BIRMINGHAM STNS', 31.9))

    def test_expense_links(self):
        html = ('<a href="/aboutthebbc/documents/expense-report-q1-2025-26.pdf">x</a>'
                '<a href="/aboutthebbc/documents/g-and-h-q1-2025-26.pdf">x</a>'
                '<a href="/aboutthebbc/documents/central-bookings-q4-2024-25.pdf">x</a>')
        self.assertEqual(ib.expense_links(html, 'https://www.bbc.co.uk/aboutthebbc/reports/expenses-disclosures'), [
            ('expenses', '2025-26 Q1', 'https://www.bbc.co.uk/aboutthebbc/documents/expense-report-q1-2025-26.pdf'),
            ('central bookings', '2024-25 Q4', 'https://www.bbc.co.uk/aboutthebbc/documents/central-bookings-q4-2024-25.pdf')])


if __name__ == '__main__':
    unittest.main()
