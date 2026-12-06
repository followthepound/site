#!/usr/bin/env python3
"""Build the site's HTML pages from pages/<slug>.html content fragments.

Every page shares the same head, header (site search), navigation and footer, so those live
here once. Each page's own content is in pages/<slug>.html. The output is <slug>.html at the
repository root (the homepage is index.html), so relative ./data and ./assets paths keep working.

It also writes assets/js/page-map.js: every element id on every page mapped to that page.
assets/js/router.js uses it to send old single-page links (index.html#procurement/supplier/...)
and search results to the right page.

Run after editing a fragment, the navigation or a page's scripts:
    python scripts/build_pages.py          # write the pages
    python scripts/build_pages.py --check  # fail if any page is out of date (used by the tests)
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'UK Public Money Monitor'

# Script and stylesheet versions: bump when the file changes so browsers fetch the new copy.
V = {
    'site.css': '20261206d',
    'nav.js': '20261206a',
    'page-map.js': '20261130a',
    'router.js': '20261130a',
    'global-search.js': '20261130a',
    'table-download.js': '20261125f',
    'procurement.js': '20261129a',
    'revenue-spending.js': '20261125f',
    'hmrc-revenue.js': '20261130a',
    'four-nations.js': '20261130a',
    'nhs-trusts.js': '20261125f',
    'nhs-wales.js': '20261127a',
    'scotland-gp.js': '20261127a',
    'grants.js': '20261125f',
    'civil-service-pay.js': '20261127a',
    'representatives-pay.js': '20261206b',
    'bbc-pay.js': '20261206a',
    'local-government.js': '20261125f',
    'council-spending.js': '20261125f',
    'council-spending-wales.js': '20261127a',
    'major-projects.js': '20261130a',
    'fcdo-breakdown.js': '20261125f',
    'fcdo-projects.js': '20261130a',
    'public-finances.js': '20261130a',
    'calculator.js': '20261125f',
    'sources.js': '20261125f',
}

# Navigation order follows the money: where it comes from, where it goes, who receives it.
PAGES = [
    dict(slug='index', nav='Home', title='Follow your tax pounds', scripts=[]),
    dict(slug='tax-receipts', nav='Tax receipts', title='Tax receipts',
         lead='What HMRC collects, tax by tax, month by month and year by year.',
         scripts=['revenue-spending.js', 'hmrc-revenue.js']),
    dict(slug='calculator', nav='Tax calculator', title='Your Income Tax and National Insurance',
         lead='Work out roughly what you pay and see how it splits across public services.',
         scripts=['calculator.js']),
    dict(slug='council-tax', nav='Council Tax', title='Council Tax',
         lead='Council Tax bills in England by council and band.', scripts=['local-government.js']),
    dict(slug='spending', nav='Spending', title='Public spending by function',
         lead='What the state spends on health, education, defence, pensions and every other function.',
         scripts=['revenue-spending.js']),
    dict(slug='regions', nav='Regions', title='Spending by nation and region',
         lead='How identifiable public spending is shared between the four nations and the English regions.',
         scripts=['revenue-spending.js', 'four-nations.js']),
    dict(slug='welfare', nav='Welfare', title='Benefits and pensions',
         lead='Benefit spending and caseloads from 1948-49 to the latest forecast.', scripts=['revenue-spending.js']),
    dict(slug='nhs', nav='NHS', title='NHS spending',
         lead='NHS trust accounts in England, payments to GP practices in Scotland and NHS Wales spending by condition.',
         scripts=['nhs-trusts.js', 'nhs-wales.js', 'scotland-gp.js']),
    dict(slug='council-spending', nav='Council spending', title='Council spending',
         lead='What each council in England and Wales spends on each service.',
         scripts=['council-spending.js', 'council-spending-wales.js']),
    dict(slug='grants', nav='Grants', title='Government grants',
         lead='Grant schemes, the departments that run them and the organisations that receive the money.',
         scripts=['grants.js']),
    dict(slug='overseas-aid', nav='Overseas aid', title='Overseas aid',
         lead='UK official development assistance by country, agency, sector and project.',
         scripts=['fcdo-breakdown.js', 'fcdo-projects.js']),
    dict(slug='major-projects', nav='Major projects', title='Government major projects',
         lead='The biggest government projects: what they cost, when they are due and how they are going.',
         scripts=['major-projects.js']),
    dict(slug='contracts', nav='Contracts', title='Public contracts',
         lead='Who the public sector buys from: contract notices, awards, suppliers and buyers.',
         scripts=['procurement.js']),
    dict(slug='civil-service-pay', nav='Civil Service pay', title='Civil Service pay',
         lead='Staff numbers and pay in each government department.', scripts=['civil-service-pay.js']),
    dict(slug='representatives-pay', nav='MPs’ and councillors’ pay', title='MPs’ and councillors’ pay',
         lead='What MPs are paid and claim for their offices and staff, and the allowances councillors receive.',
         scripts=['representatives-pay.js']),
    dict(slug='bbc-pay', nav='BBC pay', title='BBC pay',
         lead='BBC presenters and senior leaders paid more than £178,000 from the licence fee, and the expenses its senior leaders claim.',
         scripts=['bbc-pay.js']),
    dict(slug='public-finances', nav='Public finances', title='Public sector finances',
         lead='The whole picture from the ONS: receipts, spending, borrowing and debt.',
         scripts=['public-finances.js']),
    dict(slug='sources', nav='Sources', title='Data sources and methodology',
         lead='Where every figure comes from, how often it is refreshed and what is not covered yet.',
         scripts=['sources.js']),
]
# The four top menus and the pages in each (the homepage is reached through the site name).
MENUS = ['Where it comes from', 'Where it goes', 'Who receives it', 'The whole picture']
GROUP = {
    'tax-receipts': 'Where it comes from', 'calculator': 'Where it comes from', 'council-tax': 'Where it comes from',
    'spending': 'Where it goes', 'regions': 'Where it goes', 'welfare': 'Where it goes', 'nhs': 'Where it goes',
    'council-spending': 'Where it goes', 'grants': 'Where it goes', 'overseas-aid': 'Where it goes', 'major-projects': 'Where it goes',
    'contracts': 'Who receives it', 'civil-service-pay': 'Who receives it', 'representatives-pay': 'Who receives it', 'bbc-pay': 'Who receives it',
    'public-finances': 'The whole picture', 'sources': 'The whole picture',
}
COMMON_SCRIPTS = ['nav.js', 'page-map.js', 'router.js', 'global-search.js', 'table-download.js']


def href(slug):
    return './' if slug == 'index' else f'./{slug}.html'


def asset(name):
    folder = 'css' if name.endswith('.css') else 'js'
    return f'./assets/{folder}/{name}?v={V[name]}'


# Cloudflare Web Analytics: cookieless visitor counts, no consent banner needed.
ANALYTICS = ('<!-- Cloudflare Web Analytics --><script type=\'module\' src=\'https://static.cloudflareinsights.com/beacon.min.js\' '
             'data-cf-beacon=\'{"token": "81607dde06394d1da3d903e4870de3d5"}\'></script><!-- End Cloudflare Web Analytics -->')


def page_html(page, body):
    slug = page['slug']
    menus = ''
    for i, g in enumerate(MENUS, 1):
        items = [p for p in PAGES if GROUP.get(p['slug']) == g]
        here = any(p['slug'] == slug for p in items)
        links = ''.join(f'<li><a href="{href(p["slug"])}"' + (' aria-current="page"' if p['slug'] == slug else '')
                        + f'>{p["nav"]}</a></li>' for p in items)
        menus += (f'<li class="menu-item{" current" if here else ""}">'
                  f'<button type="button" class="menu-button" aria-expanded="false" aria-controls="menu-{i}">{g}</button>'
                  f'<ul class="submenu" id="menu-{i}">{links}</ul></li>')
    nav = f'<nav class="topnav" aria-label="Main"><ul class="menu">{menus}</ul></nav>'
    title = SITE if slug == 'index' else f'{page["title"]} · {SITE}'
    intro = ''
    if page.get('lead'):
        intro = f'<div class="page-intro"><h1>{page["title"]}</h1><p>{page["lead"]}</p></div>'
        sections = re.findall(r'<section class="card" id="([^"]+)"><h2>(.*?)</h2>', body)
        if len(sections) > 2:
            links = ''.join(f'<li><a href="#{sid}">{h}</a></li>' for sid, h in sections)
            intro += f'<nav class="card on-this-page" aria-label="On this page"><strong>On this page</strong><ul>{links}</ul></nav>'
    scripts = ''.join(f'<script src="{asset(s)}" defer></script>' for s in page['scripts'] + COMMON_SCRIPTS)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{title}</title>'
        f'<meta name="description" content="{html.escape(page.get("lead") or "Follow where UK taxpayers’ money goes and who receives it, from official published data.")}">'
        f'<link rel="stylesheet" href="{asset("site.css")}"></head><body>'
        '<!-- Generated by scripts/build_pages.py from pages/' + slug + '.html. Edit that file, not this one. -->\n'
        f'<header><a class="brand" href="./">{SITE}</a>'
        '<p>Independent public finance transparency for England, Scotland, Wales and Northern Ireland</p>'
        '<div class="search-wrap" id="global-search-wrap"><label for="global-search">Search everything: projects, contracts, suppliers, councils, taxes, aid</label>'
        '<input id="global-search" type="search" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="global-suggestions" autocomplete="off" placeholder="Try hospital, HS2, Capita, Leeds, VAT, Ukraine">'
        '<div id="global-suggestions" class="suggestions" role="listbox"></div></div>'
        '<p id="global-status" class="small" role="status"></p></header>\n'
        f'{nav}\n'
        '<div class="layout">'
        f'<main>{intro}\n{body.strip()}\n'
        '<p class="small">Prototype v0.2 · Sources must be independently verified before figures are published · '
        'Visitor counts use cookie-free Cloudflare Web Analytics; no personal data is stored</p></main>\n'
        '</div>\n'
        f'{scripts}{ANALYTICS}</body></html>\n'
    )


def build():
    out, ids, bodies = {}, {}, {}
    for page in PAGES:
        slug = page['slug']
        body = bodies[slug] = (ROOT / 'pages' / f'{slug}.html').read_text(encoding='utf-8')
        for i in re.findall(r'\sid="([^"]+)"', body):
            if i in ids and ids[i] != slug:
                raise SystemExit(f'id "{i}" is used on both {ids[i]} and {slug}')
            ids[i] = slug
        if slug != 'index' and GROUP.get(slug) not in MENUS:
            raise SystemExit(f'{slug}: not in any top menu (add it to GROUP)')
        for name in page['scripts']:
            if not (ROOT / 'assets/js' / name).exists():
                raise SystemExit(f'{slug}: missing script {name}')
    for page in PAGES:
        slug = page['slug']
        # a link to a section on another page points at that page
        body = re.sub(r'href="#([\w-]+)([^"]*)"',
                      lambda m: m.group(0) if ids.get(m.group(1), slug) == slug else f'href="{href(ids[m.group(1)])}#{m.group(1)}{m.group(2)}"',
                      bodies[slug])
        out[f'{slug}.html'] = page_html(page, body)
    page_map = {i: href(s) for i, s in sorted(ids.items())}
    out['assets/js/page-map.js'] = (
        '// Generated by scripts/build_pages.py: which page holds each element id (used by router.js).\n'
        'window.PAGE_MAP = ' + json.dumps(page_map, separators=(',', ':')) + ';\n')
    return out


def main():
    check = '--check' in sys.argv
    stale = []
    for name, text in build().items():
        path = ROOT / name
        if path.exists() and path.read_text(encoding='utf-8') == text:
            continue
        stale.append(name)
        if not check:
            path.write_text(text, encoding='utf-8')
    if check and stale:
        raise SystemExit('Out of date, run python scripts/build_pages.py: ' + ', '.join(stale))
    print(('stale: ' if check else 'written: ') + (', '.join(stale) or 'nothing'))


if __name__ == '__main__':
    main()
