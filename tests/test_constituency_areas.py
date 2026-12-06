import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import import_constituency_areas as ca  # noqa: E402


class ConstituencyAreaTests(unittest.TestCase):
    def test_norm_matches_ipsa_to_ons(self):
        self.assertEqual(ca.norm("Ynys Môn CC"), ca.norm("Ynys Môn"))
        self.assertEqual(ca.norm("Queen's Park and Maida Vale BC"), ca.norm("Queen’s Park and Maida Vale"))
        self.assertEqual(ca.norm("Newcastle-under-Lyme BC"), ca.norm("Newcastle-under-Lyme"))
        self.assertEqual(ca.norm("Fermanagh and South Tyrone"), "fermanaghandsouthtyrone")

    def test_assign_prefers_boundaries_by_year(self):
        sets = {"2024": {"a": {"name": "A", "region": "London", "areas": ["New"]}},
                "2010": {"a": {"name": "A", "region": "London", "areas": ["Old"]}, "b": {"name": "B", "region": "Wales", "areas": ["Powys"]}}}
        d, unmatched = ca.assign({"2023-24": ["A BC", "B CC"], "2025-26": ["A BC", "C CC"]}, sets)
        self.assertEqual(d["areas"][d["years"]["2023-24"]["A BC"][1][0]], "Old")
        self.assertEqual(d["areas"][d["years"]["2025-26"]["A BC"][1][0]], "New")
        self.assertEqual(d["regions"][d["years"]["2023-24"]["B CC"][0]], "Wales")
        self.assertEqual(unmatched, {"2025-26": ["C CC"]})


if __name__ == "__main__":
    unittest.main()
