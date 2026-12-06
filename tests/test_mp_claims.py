import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_mp_claims as bc  # noqa: E402
from tests.test_representatives_pay import CLAIMS  # noqa: E402


class MpClaimsTests(unittest.TestCase):
    def test_split_per_mp(self):
        m = bc.split_claims("﻿" + CLAIMS)["42"]
        self.assertEqual(m["name"], "A Member")
        cols = [k for k, _ in bc.COLUMNS]
        rows = [dict(zip(cols, r)) for r in m["rows"]]
        self.assertEqual([r["date"] for r in rows], ["2024-10-08", "2024-10-09", "2024-10-10"])
        self.assertEqual(rows[0]["details"], "Rent, monthly")
        self.assertEqual(rows[1]["repaid"], 100)
        self.assertEqual((rows[2]["from"], rows[2]["to"], rows[2]["not_paid"], rows[2]["reason_not_paid"]), ("London", "Leeds", 80, "Late"))

    def test_files_written(self):
        with tempfile.TemporaryDirectory() as t:
            raw, out = Path(t, "raw"), Path(t, "out")
            raw.mkdir()
            (raw / "ipsa-claims-2024-25.csv.gz").write_bytes(gzip.compress(CLAIMS.encode()))
            bc.main(["--raw-dir", str(raw), "--out", str(out)])
            d = json.loads((out / "2024-25" / "42.json").read_text())
            self.assertEqual((d["id"], d["year"], len(d["rows"])), ("42", "2024-25", 3))
            self.assertEqual(d["columns"][0], "date")


if __name__ == "__main__":
    unittest.main()
