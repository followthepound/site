"""Import BBC pay disclosures and senior leaders' expenses.

Sources (all published by the BBC as PDFs; read with `pdftotext -bbox` and scripts/bbc_pay_parse.py):
  Annual Report "Pay disclosures"  on-air talent and senior leaders (off-air) paid more than the Charter
                                    threshold (£150,000 to 2021/22, £178,000 since) from licence fee revenue,
                                    in pay bands. Report links: data/bbc/sources.json, plus newer years found
                                    on GOV.UK (the report is laid before Parliament and published there).
  Expenses disclosures page         quarterly expenses (and, until 2024/25, separate central bookings)
                                    for the same senior leaders.

Output: data/bbc/pay.json, data/bbc/expenses.json, data/bbc/import-report.json.
A report that cannot be fetched or read keeps the year's previous output; the failure goes to the report.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bbc_pay_parse import parse_expenses, parse_pay, threshold  # noqa: E402

UA = {"User-Agent": "uk-public-money-monitor/1.0 (+https://followthepound.uk/)"}
OUT = Path("data/bbc")
SOURCES = OUT / "sources.json"
PAY = OUT / "pay.json"
EXPENSES = OUT / "expenses.json"
REPORT = OUT / "import-report.json"
GOVUK_PATH = "/government/publications/bbc-group-annual-report-and-accounts-for-{a}-to-{b}"


def get(url, **kw):
    import requests  # lazily, so the tests run with the standard library only
    r = requests.get(url, headers=UA, timeout=300, **kw)
    r.raise_for_status()
    return r


def bbox(url):
    r = get(url)
    if r.content[:4] != b"%PDF":
        raise ValueError(f"not a PDF ({r.headers.get('content-type')})")
    with tempfile.TemporaryDirectory() as d:
        pdf, out = Path(d) / "f.pdf", Path(d) / "f.html"
        pdf.write_bytes(r.content)
        subprocess.run(["pdftotext", "-bbox", str(pdf), str(out)], check=True)
        return out.read_text(encoding="utf-8", errors="replace")


def year_label(start):
    return f"{start}-{str(start + 1)[2:]}"


def newer_reports(known):
    """Look on GOV.UK for Annual Reports newer than the newest one listed."""
    found = []
    start = max(int(y[:4]) for y in known) + 1 if known else 2017
    while start <= dt.date.today().year:
        path = GOVUK_PATH.format(a=start, b=start + 1)
        try:
            d = get("https://www.gov.uk/api/content" + path).json()
        except Exception:
            break
        pdfs = [a["url"] for a in d.get("details", {}).get("attachments", []) if a.get("url", "").lower().endswith(".pdf")]
        if not pdfs:
            break
        found.append({"year": year_label(start), "url": pdfs[0], "page": "https://www.gov.uk" + path})
        start += 1
    return found


def band_dict(b):
    return {"low": b[0], "high": b[1]} if b else None


def import_pay(sources, report):
    prev = {y["year"]: y for y in (json.loads(PAY.read_text()) if PAY.exists() else {}).get("years", [])}
    reports = sources["annual_reports"]
    try:
        extra = newer_reports({r["year"] for r in reports})
    except Exception as e:  # noqa: BLE001
        extra, report["errors"] = [], report["errors"] + [f"GOV.UK lookup: {e}"]
    years = []
    for src in sorted(extra + reports, key=lambda r: r["year"], reverse=True):
        try:
            doc = bbox(src["url"])
            on, off, issues = parse_pay(doc)
            if len(on) < 20 or len(off) < 20:
                raise ValueError(f"only {len(on)} on-air and {len(off)} off-air rows read")
            years.append({
                "year": src["year"], "threshold": threshold(doc), "source": src["url"], "page": src["page"],
                "on_air": [dict(section=r["section"], programme=r["programme"], name=r["name"], commitments=r["commitments"],
                                band=band_dict(r["band"]), local=r["local"]) for r in on],
                "off_air": [dict(group=r["group"], name=r["name"], role=r["role"], band=band_dict(r["band"])) for r in off],
                "notes": issues,
            })
            report["pay"].append({"year": src["year"], "on_air": len(on), "off_air": len(off), "notes": issues})
            print(f"{src['year']}: {len(on)} on-air, {len(off)} off-air, {len(issues)} without a band", flush=True)
        except Exception as e:  # noqa: BLE001
            report["errors"].append(f"{src['year']} {src['url']}: {e}")
            print(f"{src['year']}: FAILED {e}", flush=True)
            if src["year"] in prev:
                years.append(prev[src["year"]])
    if years:
        PAY.write_text(json.dumps({"updated": dt.date.today().isoformat(), "years": years}, ensure_ascii=False, separators=(",", ":")))


QUARTER = re.compile(r"q([1-4])-(20\d\d)-(\d\d)", re.I)
MONTHS = {"1": "April to June", "2": "July to September", "3": "October to December", "4": "January to March"}


def expense_links(page_html, base):
    """Expenses PDFs on the disclosures page: [(kind, quarter id, url)]. Gifts and hospitality registers are left out."""
    from urllib.parse import urljoin
    out = []
    for href in re.findall(r'href="([^"]+\.pdf)"', page_html):
        name = href.rsplit("/", 1)[-1].lower()
        m = QUARTER.search(name)
        if not m or name.startswith("g-and-h"):
            continue
        kind = "central bookings" if "central-bookings" in name else "expenses"
        out.append((kind, f"{m.group(2)}-{m.group(3)} Q{m.group(1)}", urljoin(base, href)))
    return sorted(set(out), key=lambda x: (x[1], x[0]), reverse=True)


def import_expenses(sources, report):
    prev = {(q["quarter"], q["kind"]): q for q in (json.loads(EXPENSES.read_text()) if EXPENSES.exists() else {}).get("quarters", [])}
    page = sources["expenses_page"]
    try:
        links = expense_links(get(page).text, page)
    except Exception as e:  # noqa: BLE001
        report["errors"].append(f"expenses page: {e}")
        return
    quarters = []
    for kind, q, url in links:
        try:
            rows, issues = parse_expenses(bbox(url))
            if not rows:
                raise ValueError("no rows read")
            quarters.append({"quarter": q, "months": MONTHS[q[-1]], "kind": kind, "source": url,
                             "total": round(sum(r["amount"] for r in rows), 2),
                             "columns": ["name", "grouping", "subtype", "reason", "date", "amount", "notes"],
                             "rows": [[r[k] for k in ("name", "grouping", "subtype", "reason", "date", "amount", "notes")] for r in rows]})
            report["expenses"].append({"quarter": q, "kind": kind, "rows": len(rows), "unread": len(issues), "examples": issues[:5]})
            print(f"{q} {kind}: {len(rows)} rows, {len(issues)} unread", flush=True)
        except Exception as e:  # noqa: BLE001
            report["errors"].append(f"{q} {kind} {url}: {e}")
            if (q, kind) in prev:
                quarters.append(prev[(q, kind)])
    if quarters:
        EXPENSES.write_text(json.dumps({"updated": dt.date.today().isoformat(), "page": page, "quarters": quarters},
                                       ensure_ascii=False, separators=(",", ":")))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sources = json.loads(SOURCES.read_text())
    report = {"run": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "pay": [], "expenses": [], "errors": []}
    import_pay(sources, report)
    import_expenses(sources, report)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    if report["errors"]:
        print("Errors:", *report["errors"], sep="\n  ")
    return 1 if not PAY.exists() else 0


if __name__ == "__main__":
    sys.exit(main())
