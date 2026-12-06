"""Split IPSA's individual business costs (every claim) into one file per MP and year for the MP detail panel.

Input:  <raw-dir>/ipsa-claims-<year>.csv.gz, the IPSA `individualBusinessCosts` CSVs as downloaded by
        scripts/import_representatives_pay.py and kept in the `ipsa-claims` release (not committed: about
        60,000 rows a year).
Output: <out>/<year>/<parliamentary id>.json, {"id", "name", "year", "columns", "rows"}, one row per claim line.

Run at deploy time by .github/workflows/pages.yml; the output is gitignored.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
from pathlib import Path

# (output column, IPSA heading)
COLUMNS = [("date", "Date"), ("claim", "Claim Number"), ("category", "Category"), ("cost_type", "Cost Type"),
           ("short", "Short Description"), ("details", "Details"), ("journey", "Journey Type"), ("from", "From"), ("to", "To"),
           ("travel", "Travel"), ("nights", "Nights"), ("mileage", "Mileage"), ("claimed", "Amount Claimed"), ("paid", "Amount Paid"),
           ("not_paid", "Amount Not Paid"), ("repaid", "Amount Repaid"), ("status", "Status"), ("reason_not_paid", "Reason If Not Paid"),
           ("supply_period", "Supply Period")]
NUMBERS = {"nights", "mileage", "claimed", "paid", "not_paid", "repaid"}


def num(v):
    s = (v or "").strip().replace(",", "").replace("£", "")
    if not s:
        return 0
    try:
        f = round(float(s), 2)
    except ValueError:
        return 0
    return int(f) if f == int(f) else f


def iso_date(v):
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", (v or "").strip())
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else (v or "").strip()


def split_claims(body):
    """CSV text -> {pid: {"name", "rows"}}; rows are sorted by date, then claim number."""
    reader = csv.reader(io.StringIO(body.lstrip("﻿")))
    head = [h.strip().lstrip("﻿") for h in next(reader)]
    pid_i, name_i = head.index("Parliamentary ID"), head.index("Name")
    idx = [(k, head.index(h) if h in head else None) for k, h in COLUMNS]
    out = {}
    for r in reader:
        if len(r) <= pid_i or not r[pid_i].strip():
            continue
        row = []
        for k, i in idx:
            v = r[i] if i is not None and i < len(r) else ""
            row.append(num(v) if k in NUMBERS else iso_date(v) if k == "date" else (v or "").strip())
        m = out.setdefault(r[pid_i].strip(), dict(name=r[name_i].strip() if name_i < len(r) else "", rows=[]))
        m["rows"].append(row)
    for m in out.values():
        m["rows"].sort(key=lambda x: (x[0], x[1]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default="raw-ipsa")
    ap.add_argument("--out", default="data/representatives/claims")
    a = ap.parse_args(argv)
    files = sorted(Path(a.raw_dir).glob("ipsa-claims-*.csv.gz"))
    if not files:
        print("No IPSA claim files found; the MP panel will show totals only.")
        return 0
    for f in files:
        year = re.search(r"ipsa-claims-(\d{4}-\d\d)", f.name).group(1)
        mps = split_claims(gzip.decompress(f.read_bytes()).decode("utf-8"))
        d = Path(a.out) / year
        d.mkdir(parents=True, exist_ok=True)
        for pid, m in mps.items():
            payload = dict(id=pid, name=m["name"], year=year, columns=[k for k, _ in COLUMNS], rows=m["rows"])
            (d / f"{pid}.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(year, len(mps), "MPs", sum(len(m["rows"]) for m in mps.values()), "claim lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
