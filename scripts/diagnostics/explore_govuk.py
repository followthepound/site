"""Diagnostic: list GOV.UK publication attachments and preview spreadsheet structure.
Usage: python explore_govuk.py <govuk path> [attachment-substring ...]"""
import io, sys, json, requests, pandas as pd
path = sys.argv[1]; full = [a[6:] for a in sys.argv[2:] if a.startswith("sheet=")]
engine_override = next((a[7:] for a in sys.argv[2:] if a.startswith("engine=")), None)
wanted = [w.lower() for w in sys.argv[2:] if not w.startswith(("sheet=", "engine="))]
if path.startswith("search:"):
    q = requests.get("https://www.gov.uk/api/search.json", params={"q": path[7:], "count": 15, "fields": "title,link,public_timestamp,format"}, timeout=60).json()
    for r in q.get("results", []):
        print("HIT", r.get("public_timestamp", "")[:10], r.get("format"), r.get("title"), "|", r.get("link"))
    path = next((r["link"] for r in q.get("results", []) if r.get("link", "").startswith(("/government/statistics/", "/government/publications/"))), None)
    if not path:
        sys.exit(0)
if path.startswith("pdf:"):
    # pdf:<url>[|<url>...] prints the text of each PDF (pdftotext -layout), for documents published only as PDF
    import subprocess, tempfile
    for url in path[4:].split("|"):
        r = requests.get(url.strip(), timeout=120, headers={"User-Agent": "uk-public-money-monitor (+https://followthepound.uk/)"})
        print("=== PDF", url, "STATUS", r.status_code, r.headers.get("content-type"), len(r.content))
        if r.ok and r.content[:4] == b"%PDF":
            with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                f.write(r.content); f.flush()
                print(subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout[:150000])
    sys.exit(0)
if path.startswith(("page:", "get:")):
    # page:<url> lists the links on any HTML page; get:<url> prints the start of any response (JSON APIs, CSV)
    import re, html
    from urllib.parse import urljoin
    url = path.split(":", 1)[1]
    r = requests.get(url, timeout=90, headers={"User-Agent": "uk-public-money-monitor (+https://followthepound.uk/)"})
    print("STATUS", r.status_code, r.headers.get("content-type"), len(r.content))
    if path.startswith("get:"):
        print(r.text[:12000]); sys.exit(0)
    for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", text)).strip()
        h = urljoin(url, html.unescape(href))
        if not wanted or any(w in (h + t).lower() for w in wanted):
            print("LINK", t[:120], "|", h)
    sys.exit(0)
if path.startswith("url:"):
    d = {"title": "direct", "details": {"attachments": [{"title": "direct", "url": path[4:]}]}}
else:
    d = requests.get("https://www.gov.uk/api/content/" + path.strip("/"), timeout=60).json()
print("TITLE", d.get("title"), "| updated", d.get("public_updated_at"))
docs = d.get("details", {}).get("attachments") or []
for doc in d.get("links", {}).get("documents", []) or []:
    print("DOC", doc.get("base_path"))
for a in docs:
    print("ATT", a.get("title"), "|", a.get("url"), "|", a.get("content_type"))
for a in docs:
    url = a.get("url") or ""
    if not wanted or not any(w in (url + (a.get("title") or "")).lower() for w in wanted):
        continue
    if not url.lower().endswith((".ods", ".xlsx", ".xls", ".csv")):
        continue
    print("=== PREVIEW", url)
    raw = requests.get(url, timeout=180).content
    if url.lower().endswith(".csv"):
        print(raw[:3000].decode("utf-8", "replace")); continue
    book = pd.ExcelFile(io.BytesIO(raw), engine=engine_override or ("odf" if url.lower().endswith(".ods") else None))
    for s in book.sheet_names:
        if full and s.replace(" ", "_") in full:
            df = book.parse(s, header=None)
            print("--- FULL SHEET", s, df.shape)
            for i in range(len(df)):
                cells = [f"{j}:{str(v)[:90]}" for j, v in enumerate(df.iloc[i].tolist()) if str(v) != "nan"]
                if cells:
                    print("ROW", i, " | ".join(cells)[:4000])
            continue
        if full:
            continue
        df = book.parse(s, header=None, nrows=14)
        print("--- SHEET", s, df.shape)
        print(df.iloc[:14, :12].to_string(max_colwidth=28))
        for i in range(min(len(df), 10)):
            cells = [f"{j}:{str(v)[:70]}" for j, v in enumerate(df.iloc[i].tolist()) if str(v) != "nan"]
            if cells:
                print("ROW", i, " | ".join(cells)[:3000])
