"""Find openly licensed photos for the people named in data/bbc/pay.json.

The BBC's own presenter photos are copyright, so they are not used. A photo is used only when:
  - Wikidata has exactly one person with that name whose employer is the BBC (or part of it), found
    with one SPARQL query; or, for on-air names only, exactly one person with that name whose
    description says they broadcast, report or play sport (a BBC mention breaks ties); and that
    person has an image (P18); and
  - the image's licence on Wikimedia Commons is CC0, public domain, CC BY or CC BY-SA.
The licence, author and file page go into data/bbc/photos.json and are shown next to the photo.
Anyone not matched gets no photo. Earlier answers are kept; people without a photo are looked up
again after 30 days.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import unquote

UA = {"User-Agent": "uk-public-money-monitor/1.0 (+https://followthepound.uk/)"}
PAY = Path("data/bbc/pay.json")
OUT = Path("data/bbc/photos.json")
WD = "https://www.wikidata.org/w/api.php"
SPARQL = "https://query.wikidata.org/sparql"
RULES = 3  # bump when the matching rules change, so every name is looked up again
# everyone Wikidata says worked for the BBC or a part of it, under every English name they are known by
BBC_PEOPLE = """SELECT ?p ?name ?image ?desc WHERE { ?p wdt:P31 wd:Q5; wdt:P108 ?org. ?org (wdt:P749|wdt:P361)* wd:Q9531.
  { ?p rdfs:label ?name } UNION { ?p skos:altLabel ?name } FILTER(lang(?name) = "en") OPTIONAL { ?p wdt:P18 ?image }
  OPTIONAL { ?p schema:description ?desc FILTER(lang(?desc) = "en") } }"""
# a senior leader (off-air) who shares a name with a BBC presenter or pundit is not that person
ON_SCREEN = re.compile(r"\b(player|footballer|cricketer|snooker|athlete|presenter|DJ|disc jockey|commentator|actor|actress|singer|comedian|"
                       r"newsreader|personality)\b", re.I)
COMMONS = "https://commons.wikimedia.org/w/api.php"
BBC = "Q9531"
ON_AIR = re.compile(r"\b(BBC|broadcaster|presenter|journalist|newsreader|news ?reader|anchor|disc jockey|DJ|radio|television|TV|"
                    r"footballer|football|cricketer|cricket|rugby|athlete|tennis|pundit|commentator|correspondent|editor|"
                    r"reporter|sportscaster|host|comedian)\b", re.I)
OK_LICENCE = re.compile(r"^(CC0|CC[ -]BY(-SA)?( \d(\.\d)?)?|Public domain|PD\b)", re.I)
RETRY_DAYS = 30


def get(url, params):
    import requests
    for i in range(4):
        r = requests.get(url, params=params, headers=UA, timeout=60)
        if r.status_code == 429:
            time.sleep(5 * (i + 1))
            continue
        r.raise_for_status()
        d = r.json()
        if isinstance(d, dict) and d.get("error"):  # Wikidata reports throttling (maxlag) in the body
            time.sleep(5 * (i + 1))
            continue
        return d
    raise RuntimeError(f"{url}: no answer after retries")


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


def people():
    """{name: 'on'|'off'} from every year (on-air wins if someone appears in both)."""
    out = {}
    for y in json.loads(PAY.read_text())["years"]:
        for r in y["off_air"]:
            out.setdefault(r["name"], "off")
        for r in y["on_air"]:
            out[r["name"]] = "on"
    return out


def plain(v):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", v or ""))).strip()


def bbc_people():
    """{normalised name: {qid: (image or None, description)}} for every person whose employer is the BBC."""
    d = get(SPARQL, {"query": BBC_PEOPLE, "format": "json"})
    out = {}
    for b in d["results"]["bindings"]:
        qid = b["p"]["value"].rsplit("/", 1)[-1]
        img = b.get("image", {}).get("value")
        img = unquote(img.rsplit("/", 1)[-1]) if img else None
        slot = out.setdefault(norm(b["name"]["value"]), {})
        slot[qid] = (img or (slot.get(qid) or (None,))[0], b.get("desc", {}).get("value", ""))
    return out


NOT_ON_AIR = re.compile(r"\b(American|Australian|Canadian|politician|bishop|actor|actress|singer|painter|architect|lawyer|scientist)\b", re.I)


def match(name, kind, staff):
    """The one Wikidata person with this name who fits, or None (no match, or more than one)."""
    known = staff.get(norm(name), {})
    if len(known) == 1:
        qid, (img, desc) = next(iter(known.items()))
        if kind == "off" and ON_SCREEN.search(desc):
            return None
        return {"qid": qid, "image": img, "how": "employer BBC" + (": " + desc if desc else "")}
    if known or kind != "on":
        return None  # two BBC people share the name, or a senior leader not recorded as BBC staff: no guessing
    hits = get(WD, {"action": "wbsearchentities", "search": name, "language": "en", "type": "item", "limit": 20, "format": "json"})
    ids = [h["id"] for h in hits.get("search", [])]
    if not ids:
        return None
    ents = get(WD, {"action": "wbgetentities", "ids": "|".join(ids), "props": "claims|labels|aliases|descriptions",
                    "languages": "en", "format": "json"}).get("entities", {})
    ok = []
    for qid in ids:
        e = ents.get(qid, {})
        claims = e.get("claims", {})
        vals = lambda p: [c.get("mainsnak", {}).get("datavalue", {}).get("value") for c in claims.get(p, [])]  # noqa: E731
        if not any(isinstance(v, dict) and v.get("id") == "Q5" for v in vals("P31")):
            continue
        names = [e.get("labels", {}).get("en", {}).get("value", "")] + [a["value"] for a in e.get("aliases", {}).get("en", [])]
        if norm(name) not in {norm(n) for n in names}:
            continue
        desc = e.get("descriptions", {}).get("en", {}).get("value", "")
        if ON_AIR.search(desc) and not NOT_ON_AIR.search(desc):
            images = [v for v in vals("P18") if isinstance(v, str)]
            ok.append({"qid": qid, "bbc": "BBC" in desc, "image": images[0] if images else None, "how": "description: " + desc})
    if len(ok) > 1:
        ok = [o for o in ok if o["bbc"]]
    return ok[0] if len(ok) == 1 else None


def licence(filename):
    d = get(COMMONS, {"action": "query", "titles": "File:" + filename, "prop": "imageinfo", "iiprop": "url|extmetadata",
                      "iiurlwidth": 240, "format": "json"})
    page = next(iter(d.get("query", {}).get("pages", {}).values()), {})
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata", {})
    lic = plain(meta.get("LicenseShortName", {}).get("value"))
    if not OK_LICENCE.match(lic) or not info.get("thumburl"):
        return None, lic
    return {"thumb": info["thumburl"], "file_page": info.get("descriptionurl"), "licence": lic,
            "licence_url": plain(meta.get("LicenseUrl", {}).get("value")) or None,
            "author": plain(meta.get("Artist", {}).get("value"))[:160] or "unknown"}, lic


def main():
    known = json.loads(OUT.read_text()) if OUT.exists() else {}
    known = {k: v for k, v in known.items() if v.get("rules") == RULES}
    today = dt.date.today()
    staff = bbc_people()
    print(f"Wikidata: {len(staff)} names of BBC staff", flush=True)
    found = skipped = 0
    for name, kind in sorted(people().items()):
        k = known.get(name)
        if k and (k.get("photo") or (today - dt.date.fromisoformat(k["checked"])).days < RETRY_DAYS):
            continue
        rec = {"checked": today.isoformat(), "rules": RULES}
        try:
            m = match(name, kind, staff)
            if m:
                rec["wikidata"], rec["matched_by"] = m["qid"], m["how"]
                if m["image"]:
                    photo, lic = licence(m["image"])
                    if photo:
                        rec["photo"] = photo
                    else:
                        rec["why"] = f"licence not open: {lic or 'unknown'}"
                else:
                    rec["why"] = "no image on Wikidata"
            else:
                rec["why"] = "no single matching Wikidata person"
        except Exception as e:  # noqa: BLE001
            print(f"{name}: {e}", flush=True)
            continue
        known[name] = rec
        found += bool(rec.get("photo"))
        skipped += not rec.get("photo")
        time.sleep(0.3)
    OUT.write_text(json.dumps(dict(sorted(known.items())), ensure_ascii=False, indent=0))
    total = sum(1 for v in known.values() if v.get("photo"))
    print(f"photos: {found} new, {skipped} without, {total} of {len(known)} people have one")
    return 0


if __name__ == "__main__":
    sys.exit(main())
