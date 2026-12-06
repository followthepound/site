"""Constituency -> region/nation and county or unitary authority, for filtering the MP list.

IPSA publishes only the constituency name. The areas come from ONS Open Geography Portal lookups:
  * Ward to Westminster Parliamentary Constituency to LAD to CTYUA (July 2024) Lookup in the UK (2024 boundaries)
  * Ward to Westminster Parliamentary Constituency to LAD to CTYUA (December 2020) Lookup in the UK (2010 boundaries)
  * Local Authority District to Region lookups in England (every edition ONS lists, so 2020 and 2024 LAD codes both resolve)
A constituency is listed under every county or unitary authority (CTYUA/UTLA) any of its wards falls in.
Wales, Scotland and Northern Ireland are their own "region" (nation).

Output: data/representatives/constituency-areas.json, keyed by financial year and IPSA's constituency string.
"""
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "representatives" / "constituency-areas.json"
UA = {"User-Agent": "uk-public-money-monitor (+https://followthepound.uk/)"}
SEARCH = "https://www.arcgis.com/sharing/rest/search"
ITEM = "https://www.arcgis.com/sharing/rest/content/items/{}?f=json"
PORTAL = "https://geoportal.statistics.gov.uk/datasets/{}"
SETS = {
    # boundary set -> ONS item id
    "2024": "62eb9df29a2f4521b5076a419ff9a47e",
    "2010": "58e0179684854a9bab22c3af9825de20",
}
NATIONS = {"W": "Wales", "S": "Scotland", "N": "Northern Ireland"}
REGION_ORDER = ["North East", "North West", "Yorkshire and The Humber", "East Midlands", "West Midlands", "East of England",
                "London", "South East", "South West", "Wales", "Scotland", "Northern Ireland"]


def norm(name):
    """Match IPSA ('Ynys Môn CC', "Queen's Park and Maida Vale BC") to ONS ('Ynys Môn') names."""
    s = re.sub(r"\s+(BC|CC)$", "", (name or "").strip())
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "", s)


def get_json(session, url, params=None):
    r = session.get(url, params=params, headers=UA, timeout=120)
    r.raise_for_status()
    d = r.json()
    if isinstance(d, dict) and d.get("error"):
        raise RuntimeError(f"{url}: {d['error']}")
    return d


def fetch_layer(session, service_url):
    layer = service_url.rstrip("/") + "/0"
    oid = get_json(session, layer, {"f": "json"}).get("objectIdField") or "ObjectId"  # older layers use FID
    url = layer + "/query"
    rows, offset = [], 0
    while True:
        d = get_json(session, url, {"where": "1=1", "outFields": "*", "returnGeometry": "false", "f": "json",
                                    "resultOffset": offset, "resultRecordCount": 2000, "orderByFields": oid})
        feats = [f["attributes"] for f in d.get("features", [])]
        rows += feats
        if not feats or not d.get("exceededTransferLimit"):
            return rows
        offset += len(feats)


def field(row, pattern):
    for k in row:
        if re.fullmatch(pattern, k, re.I):
            return k
    raise KeyError(pattern)


def lad_regions(session):
    q = 'title:"Local Authority District to Region" owner:ONSGeography_data type:"Feature Service"'
    res = get_json(session, SEARCH, {"q": q, "num": 100, "f": "json"}).get("results", [])
    regions, used = {}, []
    for item in sorted(res, key=lambda r: r.get("modified", 0)):
        if "lookup" not in item["title"].lower() or not item.get("url"):
            continue
        try:
            rows = fetch_layer(session, item["url"])
            lad, rgn = field(rows[0], r"LAD\d\dCD"), field(rows[0], r"RGN\d\dNM")
        except Exception as e:  # one broken edition should not stop the rest
            print("skip", item["title"], e)
            continue
        for r in rows:
            regions[r[lad]] = r[rgn]
        used.append({"title": item["title"], "url": PORTAL.format(item["id"])})
    if not regions:
        raise RuntimeError("no LAD to Region lookup found")
    return regions, used


def build_set(session, item_id, regions):
    meta = get_json(session, ITEM.format(item_id))
    rows = fetch_layer(session, meta["url"])
    r0 = rows[0]
    pcd, pnm = field(r0, r"PCON\d\dCD"), field(r0, r"PCON\d\dNM")
    lad, ut = field(r0, r"LAD\d\dCD"), field(r0, r"(UTLA|CTYUA)\d\dNM")
    out = defaultdict(lambda: {"areas": Counter(), "regions": Counter()})
    missing = set()
    for r in rows:
        c = out[r[pnm]]
        c["code"] = r[pcd]
        c["areas"][r[ut]] += 1
        reg = NATIONS.get(r[pcd][:1]) or regions.get(r[lad])
        if reg:
            c["regions"][reg] += 1
        else:
            missing.add(r[lad])
    if missing:
        print("LADs with no region:", sorted(missing))
    cons = {}
    for name, c in out.items():
        cons[norm(name)] = {"name": name, "code": c["code"], "region": c["regions"].most_common(1)[0][0] if c["regions"] else None,
                            "areas": sorted(c["areas"], key=lambda a: (-c["areas"][a], a))}
    return cons, {"title": meta["title"], "url": PORTAL.format(item_id), "constituencies": len(cons)}


def assign(years, sets):
    """years: {'2025-26': [constituency strings]} -> per-year mapping, choosing the boundary set by election date."""
    regions, areas = list(REGION_ORDER), []
    ai = {}
    result, unmatched = {}, {}
    for year, names in years.items():
        order = ["2024", "2010"] if int(year[:4]) >= 2024 else ["2010", "2024"]
        m = {}
        for n in sorted(set(names)):
            hit = next((sets[s][norm(n)] for s in order if norm(n) in sets[s]), None)
            if not hit or not hit["region"]:
                unmatched.setdefault(year, []).append(n)
                continue
            if hit["region"] not in regions:
                regions.append(hit["region"])
            idx = []
            for a in hit["areas"]:
                if a not in ai:
                    ai[a] = len(areas)
                    areas.append(a)
                idx.append(ai[a])
            m[n] = [regions.index(hit["region"]), idx]
        result[year] = m
    return {"regions": regions, "areas": areas, "years": result}, unmatched


def main():
    import requests  # imported lazily so the unit tests need no extra packages
    session = requests.Session()
    regions, region_sources = lad_regions(session)
    sets, sources = {}, []
    for key, item in SETS.items():
        sets[key], meta = build_set(session, item, regions)
        sources.append({"boundaries": key, **meta})
    idx = json.loads((ROOT / "data/representatives/mps-index.json").read_text())
    years = {}
    for y in idx["years"]:
        d = json.loads((ROOT / y["file"]).read_text())
        years[d["year"]] = [m["constituency"] for m in d["mps"] if m.get("constituency")]
    data, unmatched = assign(years, sets)
    data.update({"sources": sources, "region_sources": region_sources, "unmatched": unmatched,
                 "note": "A constituency appears under every county or unitary authority that any of its wards is in. "
                         "Years from 2024-25 use the July 2024 boundaries first; earlier years use the 2010 boundaries.",
                 "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    total = sum(len(v) for v in years.values())
    miss = sum(len(v) for v in unmatched.values())
    print(f"matched {total - miss} of {total} constituency rows; unmatched: {json.dumps(unmatched, ensure_ascii=False)}")
    if miss > total * 0.02:
        sys.exit("too many unmatched constituencies, not writing")
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
