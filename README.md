# UK Public Money Monitor

Independent transparency site for UK public money: what the state collects, what it spends, who it pays, and how its major projects are going. Live at https://followthepound.uk/

Every figure comes from an official publisher and links back to it. Data is refreshed automatically on GitHub Actions; nothing runs on paid services and no AI API is used in daily operation.

## What is on the site

| Module | Source | Data file | Refresh |
| --- | --- | --- | --- |
| Public contracts, suppliers and buyers | Contracts Finder and Find a Tender (OCDS) | `data/procurement/` | daily, plus historical backfill |
| HMRC tax receipts by tax, monthly and annual | HMRC | `data/hmrc/receipts.json` | daily check |
| Public spending by function | HM Treasury PSS (TES tables 9, 9a, 9b) | `data/treasury/pss-expenditure-on-services.json` | daily check |
| Spending by nation and English region | HM Treasury Country and Regional Analysis | `data/treasury/country-regional-analysis.json` | daily check |
| Benefit spending and caseloads, 1948-49 to forecast | DWP benefit expenditure and caseload tables | `data/welfare/benefit-expenditure-caseloads.json` | daily check |
| NHS trust and foundation trust accounts | NHS England TAC data | `data/nhs/trust-accounts.json` | daily check |
| NHS Scotland payments to GP practices | Public Health Scotland open data (CKAN API) | `data/nhs/scotland-gp-payments.json` | daily check |
| NHS Wales spending by health condition | Welsh Government programme budgets (StatsWales API) | `data/nhs/wales-programme-budgets.json` | daily check |
| Government grants: departments, schemes, recipients, awards | Cabinet Office Government Grants Register | `data/grants/government-grants.json` | daily check |
| Civil Service pay and staff by department | Cabinet Office Civil Service Statistics | `data/government/civil-service-pay.json` | daily check |
| Council Tax bills by band | MHCLG | `data/local-government/council-tax-england.json` | daily check |
| Council spending by service, England | MHCLG revenue outturn (RSX) | `data/local-government/revenue-outturn-england.json` | daily check |
| Council spending by service, Wales | Welsh Government revenue outturn (StatsWales API) | `data/local-government/revenue-outturn-wales.json` | daily check |
| Overseas development assistance | FCDO / Statistics on International Development | `data/fcdo-normalized/` | weekly |
| Government major projects | NISTA annual reports (2025-26 verified against the official CSV) | `data/gmpp-*.json`, `data/nista-*.json` | weekly check |
| ONS public sector finances | ONS | `data/ons-*.json` | daily |
| Income Tax and NI calculator | GOV.UK rates pages | `data/tax/income-tax-rates.json` | checked by hand each tax year |

`data/catalogue.json` lists every dataset with its publisher, basis, unit, verification status and limitations, plus the modules that are not covered yet and why. The Sources section of the site is built from it.

## Rules the data follows

- Missing is never shown as zero. A council that did not file, a trust that did not exist, a withheld project cost all appear as "not available".
- Different measures are never added together: cash receipts and accrued revenue, outturn and forecast, nominal and real terms, contract values and payments, framework ceilings and call-offs.
- Estimates, budgets, tender values and framework maximums are labelled as such and never presented as spending.
- Suppliers are linked only through published identifiers (Companies House number and similar), never by name alone.
- A failed import keeps the last good data. Each importer validates its output (row counts, published totals, accounting identities) before replacing anything, and records the outcome in `data/official-tables-report.json` or the module's own report.

## How it runs

| Workflow | What it does |
| --- | --- |
| `procurement.yml` | Contracts Finder and Find a Tender import into monthly raw partitions (stored as assets of the `procurement-raw` release); only the import state is committed |
| `refresh-official-tables.yml` | HMRC, Treasury, DWP, NHS, MHCLG and grants tables (`scripts/import_official_tables.py`) |
| `import-fcdo.yml`, `normalize-fcdo.yml` | ODA data |
| `import-nista.yml` | major projects, including verification of the 2025-26 records |
| `refresh-bbc-pay.yml` | BBC pay disclosures (on-air talent and senior leaders over the Charter threshold) read from each Annual Report PDF since 2017/18, senior leaders' quarterly expenses PDFs, and openly licensed photos from Wikidata / Wikimedia Commons (`scripts/import_bbc_pay.py`, `scripts/bbc_pay_parse.py`, `scripts/import_bbc_photos.py`); weekly |
| `pages.yml` | builds the procurement database (`data/procurement/notices`, `suppliers`, `buyers`, `summary.json`) from the raw archive and the site-wide search index (`data/search/`), then deploys the site to GitHub Pages. Runs on every push and after every data workflow; if a build or validation fails nothing is deployed and the previous site stays live |
| `explore-sources.yml` | diagnostic: lists a publication's attachments and previews spreadsheets |

Tests: `python -m unittest tests.test_procurement tests.test_official_tables`

The site is static and built with [Astro](https://astro.build): a homepage plus one page per module (`contracts.html`, `nhs.html`, `major-projects.html` and so on). Each page's content is in `src/fragments/<page>.html`; the page list, titles, menu group and scripts are in `src/lib/pages.json`; the shared header, four menus, search and footer are in `src/layouts/Base.astro`; the homepage hero and headline figures are in `src/pages/index.astro` (figures read from `data/hmrc/receipts.json` at build time). The page scripts stay plain JavaScript in `assets/js/` and the one stylesheet is `assets/css/site.css` (light and dark colour tokens at the top); script URLs get a content hash automatically. `npm ci && npm run build` writes the HTML into `dist/`; `pages.yml` copies `data/`, `assets/` and `dist/` into the published site. `assets/js/page-map.js` is generated by the build (`src/pages/assets/js/page-map.js.ts`) and old single-page links such as `index.html#representatives-pay` are forwarded by `assets/js/router.js`. Ids must be unique across pages and every page must belong to one of the four menus (the build and `tests/test_pages.py` check both). The procurement database and search index are generated, not committed. To run it locally: `gh release download procurement-raw --pattern '*.ndjson.gz' --dir raw-procurement`, `python scripts/build_procurement.py`, `python scripts/build_search_index.py`, `npm run build`, then copy `dist/` over a copy of the repository and serve that folder (`python3 -m http.server`).

## Known gaps

See "Not covered yet, and why" on the Sources section, or `gaps` in `data/catalogue.json`. In short: military aid has no official machine-readable series; NHS commissioners and the devolved health services, council spending in Scotland and Northern Ireland, government property and pay outside the Civil Service are next.

The NHS England page that lists the trust accounts files refuses automated requests, so the file links for each new year are added to `data/nhs/tac-sources.json` when NHS England publishes them.

## Source access notes

- GOV.UK publications are found through the GOV.UK Content and Search APIs; files come from assets.publishing.service.gov.uk.
- Welsh data comes from the StatsWales API (`https://api.stats.gov.wales/v1/<dataset id>/download/csv`), which needs no key.
- Scottish NHS data comes from the Public Health Scotland open data portal (CKAN API at `https://www.opendata.nhs.scot/api/3/action/`).
- gov.scot and england.nhs.uk refuse automated requests from GitHub Actions (they answer with an empty HTTP 202 challenge). The NHS England trust accounts links are therefore kept by hand in `data/nhs/tac-sources.json`, and Scottish council finance is listed as a gap.
- `explore-sources.yml` (manual only) previews any publication: a GOV.UK path, `search:<words>`, `url:<file>`, `page:<url>` (lists links) or `get:<url>` (raw response).

## Licence

Data is reused under the Open Government Licence v3.0 from the publishers named above.
