import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import import_council_allowances as ca  # noqa: E402

LAYOUT = """                      Councillors Allowances and Expenses Payments 2024-25.xlsx



                                                    Special                Mileage, Travel,
                                              Responsibility                   Expenses &
Last Name, First Name        Basic Pay Only      Allowance           Total    Subsistence           Total
ALLAWAY MARTIN CAROLE          £12,075.00       £20,958.96     £33,033.96            £0.00    £33,033.96
BABBAGE MATT                   £12,075.00        £7,140.00     £19,215.00            £0.00    £19,215.00
BAKER PAUL                     £12,075.00            £0.00     £12,075.00            £0.00    £12,075.00
FIFIELD STEPHAN                £12,075.00       £20,958.96     £33,033.96         £407.25     £33,441.21
"""


class CouncilAllowanceTests(unittest.TestCase):
    def test_column_totals_check(self):
        grid = [["Member", "Basic Allowance", "Special Responsibility Allowance", "Travel"],
                ["AHMED A", "18,876.00", "0.00", "10.00"], ["ALDEN D", "18,876.00", "5,658.00", "0.00"],
                ["Grand Total", "37,752.00", "5,658.00", "10.00"]]
        s = ca.summarise(ca.read_grid(grid))
        self.assertEqual(s["column_check"], {"rows_checked": 2, "mismatches": []})
        grid[2][2], grid[2][3] = "0.00", "5,658.00"  # a value read into the wrong column
        s = ca.summarise(ca.read_grid(grid))
        self.assertEqual(len(s["column_check"]["mismatches"]), 2)

    def test_second_table_merged(self):
        grid = [["COUNCILLOR", "Basic", "Special", "TOTAL"], ["", "Allowance", "Responsibility Allowance", ""],
                ["ADAMS M", "£17,466.96", "£1,783.74", "£19,250.70"], ["CARR S", "£17,466.96", "£872.04", "£18,339.00"],
                ["COUNCILLOR", "Travel", "Subsistence", "TOTAL"], ["", "Expenses", "Expenses", ""],
                ["ADAMS M", "", "", ""], ["CARR S", "£72.90", "", "£72.90"]]
        s = ca.summarise(ca.read_grid(grid))
        carr = next(c for c in s["councillors"] if c["name"] == "CARR S")
        self.assertEqual(len(s["councillors"]), 2)
        self.assertEqual(carr["amounts"]["Travel Expenses"], 72.9)
        self.assertEqual(carr["total"], 18411.9)
        self.assertEqual(s["total_check"]["mismatches"], [])

    def test_blocks_layout(self):
        grid = [["header", "", "Member", "Description", "Allowances", "Other", "Total"]]
        for i in range(6):
            n = f"Person{i}, A"
            grid += [["INSERTED HEADER", "", n, "", "", "", ""],
                     ["INSERTED DETAIL", "", "", "Members Basic Allowance", "13908", "0", "13908"],
                     ["INSERTED DETAIL", "", "", "Members Special Responsibility Allowance", "100", "0", "100"],
                     ["INSERTED FOOTER", "", "Total " + n, "", "14008", "0", "14008" if i else "14009"]]
        s = ca.summarise(ca.best_parse([grid]))
        self.assertEqual(len(s["councillors"]), 6)
        self.assertEqual(s["totals_by_category"]["basic"], 6 * 13908)
        self.assertEqual(len(s["total_check"]["mismatches"]), 0)
        grid[4][-1] = "15000"
        self.assertEqual(len(ca.summarise(ca.best_parse([grid]))["total_check"]["mismatches"]), 1)

    def test_deduction_and_subtotal(self):
        grid = [["Councillor", "Basic Allowance", "SRA", "Deduction", "Total"],
                ["Alexander M", "14,609.40", "13,333.71", "325.62", "27,617.49"], ["Allen J", "14,609.40", "", "", "14,609.40"]]
        s = ca.summarise(ca.read_grid(grid))
        self.assertEqual(s["total_check"]["mismatches"], [])
        self.assertEqual(s["councillors"][0]["total"], 27617.49)
        grid = [["Councillor", "Basic", "SRA", "Total", "Mileage"],
                ["Drake-Davis", "18404.68", "18552.00", "36956.68", "78.69"], ["Beeson", "18404.68", "0.00", "18404.68", ""]]
        s = ca.summarise(ca.read_grid(grid))
        self.assertEqual(s["total_check"]["mismatches"], [])
        self.assertEqual(s["councillors"][0]["total"], 37035.37)

    def test_centred_column_split_in_two(self):
        # '£0.00' and '£5,846.88' centred in the same column end at different x: one column, not two
        rows = [("Dennett Paul", "£75,044.04", 120, ("£5,846.88", 230)), ("Asumu Hilaria", "£12,789.96", 120, ("£0.00", 220)),
                ("Barnes Michele", "£12,789.96", 120, ("£12,379.68", 232)), ("Brabiner Maria", "£12,789.96", 120, ("£0.00", 220))]
        words = [(10, 10, 60, 18, "Name"), (80, 10, 120, 18, "Basic"), (190, 10, 240, 18, "Special")]
        for k, (name, basic, bx, (sra, sx)) in enumerate(rows):
            y = 30 + 12 * k
            words += [(10, y, 60, y + 8, name), (bx - 45, y, bx, y + 8, basic), (sx - 4 * len(sra) - (5 if sx > 225 else 0), y, sx, y + 8, sra)]
        grid = ca.grid_from_words([words])[0]
        self.assertEqual(len(grid[0]), 3)
        self.assertEqual([r[2] for r in grid[1:]], ["£5,846.88", "£0.00", "£12,379.68", "£0.00"])

    def test_total_members_allowance_is_a_total(self):
        self.assertEqual(ca.category("Total Members Allowance"), "total")
        self.assertEqual(ca.category("Total Basic Allowance"), "basic")

    def test_semicolon_csv(self):
        grid = ca.grid_from_csv("Member Name;Basic Allowance\nAdatia;12900.0\n")
        self.assertEqual(grid[1], ["Adatia", "12900.0"])

    def test_column_total_catches_lost_heading(self):
        grid = [["Member", "Basic Allowance", "", "Travel"],
                ["AHMED A", "18,876.00", "100.00", "10.00"], ["ALDEN D", "18,876.00", "5,658.00", "0.00"],
                ["Grand Total", "37,752.00", "5,758.00", "10.00"]]
        s = ca.summarise(ca.read_grid(grid))
        self.assertTrue(any(m.startswith("all columns") for m in s["column_check"]["mismatches"]))

    def test_years(self):
        for t in ["2025-26", "2025/2026", "Expenses and allowances 2025 to 2026", "membersallowances202526.pdf",
                  "1 April 2025 to 31 March 2026", "council-members-allowances-2025-2026.xlsx"]:
            self.assertEqual(ca.year_of(t), "2025-26", t)
        self.assertIsNone(ca.year_of("October 2026"))

    def test_amounts(self):
        self.assertEqual(ca.amount("£1,234.50"), 1234.5)
        self.assertEqual(ca.amount("-"), 0.0)
        self.assertEqual(ca.amount("(12.00)"), -12.0)
        self.assertTrue(ca.is_amount("£0.00"))
        self.assertFalse(ca.is_amount("Cllr Smith"))

    def test_categories(self):
        self.assertEqual(ca.category("Basic Allowance"), "basic")
        self.assertEqual(ca.category("Special Responsibility Allowance"), "special_responsibility")
        self.assertEqual(ca.category("Mileage, Travel, Expenses & Subsistence"), "travel")
        self.assertEqual(ca.category("Total"), "total")
        self.assertEqual(ca.category("Total (2)"), "total")
        self.assertEqual(ca.category("Carers allowance"), "carers")

    def test_pdf_layout_and_totals(self):
        g = ca.grid_from_layout_text(LAYOUT)[0]
        self.assertEqual(g[0], ["Last Name, First Name", "Basic Pay Only", "Special Responsibility Allowance", "Total",
                                "Mileage, Travel, Expenses & Subsistence", "Total"])
        s = ca.summarise(ca.read_grid(g))
        self.assertEqual(len(s["councillors"]), 4)
        self.assertEqual(s["total_check"]["mismatches"], [])
        self.assertEqual(s["councillors"][3]["total"], 33441.21)
        self.assertEqual(s["totals_by_category"], {"basic": 48300.0, "special_responsibility": 49057.92, "travel": 407.25})

    def test_html_table(self):
        page = ("<table><tr><th>Member</th><th>Basic allowance £</th><th>Special Responsibility Allowance £</th></tr>"
                + "".join(f"<tr><td>Cllr {n}</td><td>15,141.96</td><td>{v}</td></tr>" for n, v in [("A", "-"), ("B", "6,188.04"), ("C", "7,727.04"), ("D", "-")])
                + "<tr><td>Total</td><td>60,567.84</td><td>13,915.08</td></tr></table>")
        s = ca.summarise(ca.read_grid(ca.grids_from_html(page)[0]))
        self.assertEqual([c["name"] for c in s["councillors"]], ["Cllr A", "Cllr B", "Cllr C", "Cllr D"])
        self.assertEqual(s["councillors"][1]["total"], 21330.0)
        self.assertEqual(s["total"], 74482.92)

    def test_pdf_columns_across_pages(self):
        try:
            from reportlab.pdfgen import canvas
        except ImportError:
            self.skipTest("reportlab not installed")
        import io as _io
        buf = _io.BytesIO()
        c = canvas.Canvas(buf)
        xs = [200, 290, 380, 470]
        def row(y, name, vals, xs=xs):
            c.drawString(40, y, name)
            for v, x in zip(vals, xs):
                if v:
                    c.drawRightString(x, y, v)
        c.drawString(40, 800, "Notice is given that in 2025/2026 the following sums were paid under the scheme of allowances")
        for x, t in [(40, "COUNCILLOR"), (160, "Basic"), (250, "Special"), (340, "Dependents'"), (440, "TOTAL")]:
            c.drawString(x, 740, t)
        for x, t in [(160, "Allowance"), (250, "Responsibility"), (340, "Carers'")]:
            c.drawString(x, 728, t)
        for x, t in [(250, "Allowance"), (340, "Allowance")]:
            c.drawString(x, 716, t)
        row(690, "ADAIR R*", ["£1,683.40", "£1,302.66", "", "£2,986.06"])
        row(676, "ADEGOKE C", ["£15,776.61", "£8,455.95", "£60.00", "£24,292.56"])
        row(662, "ALLAN P*", ["£1,683.40", "", "", "£1,683.40"])
        c.showPage()
        narrow = [230, 300, 370, 440]  # the next page is laid out narrower, without a header
        row(800, "CARLTON S*", ["£1,683.40", "£2,605.42", "", "£4,288.82"], narrow)
        row(786, "CLARKE J", ["£1,683.40", "", "", "£1,683.40"], narrow)
        row(772, "TOTAL", ["£22,510.21", "£12,364.03", "£60.00", "£34,934.24"], narrow)
        c.save()
        g = ca.grid_from_pdf(buf.getvalue())[0]
        self.assertEqual(g[0], ["COUNCILLOR", "Basic Allowance", "Special Responsibility Allowance", "Dependents' Carers' Allowance", "TOTAL"])
        s = ca.summarise(ca.read_grid(g))
        self.assertEqual([x["name"] for x in s["councillors"]], ["ADAIR R*", "ADEGOKE C", "ALLAN P*", "CARLTON S*", "CLARKE J"])
        self.assertEqual(s["total_check"]["mismatches"], [])
        self.assertEqual(s["totals_by_category"]["carers"], 60.0)

    def test_long_format(self):
        g = [["COUNCILLOR", "TYPE OF PAYMENT", "AMOUNT"]] + [[n, "Members' Basic Allowance", "100"] for n in "ABCDE"] + [["", "Special Responsibility Allowance", "50"]]
        s = ca.summarise(ca.read_grid(g))
        self.assertEqual(s["councillors"][-1]["amounts"], {"Members' Basic Allowance": 100.0, "Special Responsibility Allowance": 50.0})
        self.assertEqual(s["total"], 550.0)


if __name__ == "__main__":
    unittest.main()
