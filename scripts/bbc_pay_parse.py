"""Read the BBC's pay and expenses PDFs (as `pdftotext -bbox` output) into rows.

The BBC publishes these only as PDFs:
- the "Pay disclosures" section of each Annual Report: on-air talent and senior leaders (off-air)
  paid more than the Charter threshold from licence fee revenue, in £5,000 bands;
- quarterly expenses reports for the same senior leaders.

Columns are found from each table's header words (Principal programme / Name / Programme
commitments / Pay, or Pay / Name / Role, or Full Name / Grouping / ... for expenses), and
every word is put in the column whose left edge it is under. No network access here, so the
tests can run the parser on saved extracts.
"""
import html
import re

BAND = re.compile(r'£\s?([\d,]+)\s*[-–]\s*£\s?([\d,]+)')
LOCAL = re.compile(r'\b([A-Z]{3})\s?([\d,]+)\s*[-–]\s*([\d,]+)')
DATE = re.compile(r'^(\d{2})/(\d{2})/(\d{4})$')
NUM = re.compile(r'^-?[\d,]*\.?\d+$')


def words(bbox_html):
    """Pages of words: [[(x0, y0, x1, y1, text), ...], ...]."""
    pages = []
    for page in re.findall(r'<page .*?</page>', bbox_html, re.S):
        ws = [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in re.findall(
            r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', page)]
        pages.append(ws)
    return pages


def lines(ws, tol=3.0):
    """Group words into lines by their vertical centre, top to bottom, each sorted left to right."""
    out = []
    for w in sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        c = (w[1] + w[3]) / 2
        if out and abs(out[-1][0] - c) <= tol:
            out[-1][1].append(w)
        else:
            out.append([c, [w]])
    return [(c, sorted(ws, key=lambda w: w[0])) for c, ws in out]


def text(ws):
    return ' '.join(w[4] for w in ws).strip()


def band(s):
    m = BAND.search(s or '')
    return (int(m.group(1).replace(',', '')), int(m.group(2).replace(',', ''))) if m else None


def split_cols(ws, starts):
    """starts: [(name, x)] left to right. Each word goes to the last column whose start is left of it."""
    cols = {n: [] for n, _ in starts}
    for w in ws:
        name = starts[0][0]
        for n, x in starts:
            if w[0] >= x - 4:
                name = n
        cols[name].append(w)
    return {n: text(v) for n, v in cols.items()}


def _find(ws, *seq):
    """x of the first word of the phrase `seq` on a line, or None."""
    t = [w[4] for w in ws]
    for i in range(len(t) - len(seq) + 1):
        if t[i:i + len(seq)] == list(seq):
            return ws[i][0]
    return None


def is_footer(t):
    return bool(re.fullmatch(r'(t\s*)?Contents|Return to contents|\d{1,3}|BBC .*Annual Report and Accounts.*|.*Governance|'
                             r'Pay disclosures( continued)?|On-air|Off-air|Detailed on-air talent pay tables', t) or 'Return to contents' in t or 'D I S C L O S U R E S' in t)


PARTICLE = {'de', 'van', 'der', 'von', 'ap', 'al', 'du', 'le', 'la', 'di', 'da', 'den', 'dos', 'del', 'bin'}


def is_name(t):
    """A person's name as printed in the tables: 1-6 capitalised words (particles allowed), no digits."""
    toks = t.split()
    if not 1 <= len(toks) <= 6 or re.search(r'\d', t) or any(len(x) > 3 and x.isupper() for x in toks):
        return False
    return all(tok in PARTICLE or re.match(r"^[(“\"]?[A-ZÀ-ÞĀ-Ž][\w’'.\-À-ÿ]*[)”\"]?\*?$", tok) for tok in toks) and toks[-1] not in ('Group', 'Ltd', 'Committee')


SECTIONS = {'news and current affairs', 'radio', 'sport', 'television', 'multiple genres and television', 'multiple genres',
            'radio and television', 'nations', 'education', 'senior executives'}


def clean_heading(t):
    return re.sub(r'\s*\(?continued\)?$', '', t).rstrip('*').strip()


def join_wrapped(parts):
    """Join the lines of a commitments cell: '; ' between items, a space where a line plainly wrapped."""
    if any(';' in p for p in parts):  # the cell separates its items itself, so every line break is a wrap
        return ' '.join(parts)
    out = parts[0]
    for nxt in parts[1:]:
        wrapped = (re.search(r'(\b(and|of|the|The|on|at|for|in|to|with|from|a)|[&,;\-–])$', out) or nxt[:1].islower() or nxt[:1] in '(&'
                   ) and not re.match(r'c\.\s?\d', nxt)
        out += (' ' if wrapped else '; ') + nxt
    return out


def threshold(bbox_html):
    m = re.search(r'paid more than £\s?(1\d\d,000)', ' '.join(text(ws) for ws in words(bbox_html)))
    return int(m.group(1).replace(',', '')) if m else None


def parse_pay(bbox_html):
    """Return (on_air, off_air, issues) from the Pay disclosures pages of one Annual Report.

    A table runs from its header line until another header; lines that are not table rows
    (paragraphs on the same page) are skipped, and so are the lines after them until the next
    row with a name, so prose never ends up in someone's programme commitments."""
    on_air, off_air, issues = [], [], []
    mode, starts, section, group, broken, pending = None, None, '', '', False, ''
    started = False
    for ws in words(bbox_html):
        page_lines = lines(ws)
        page_text = text(ws)
        # the disclosures start on the page that cites the Charter threshold; earlier pages (Board fees,
        # remuneration report) have their own Name/Pay tables that are not part of this list
        if not started:
            if not (re.search(r'paid more than £1\d\d,000', page_text) or any(
                    _find(lw, 'Principal') is not None and _find(lw, 'Name') is not None and _find(lw, 'Pay') is not None for _, lw in page_lines)):
                continue
            started = True
        has_header = any(_find(lw, 'Name') is not None and _find(lw, 'Pay') is not None for _, lw in page_lines)
        if not has_header and len(BAND.findall(page_text)) < 3:
            if on_air or off_air:
                break  # the tables never continue onto a page without pay bands
            continue
        for _, lw in page_lines:
            t = text(lw)
            if is_footer(t):
                continue
            h = clean_heading((pending + ' ' + t).strip()).lower()
            if mode == 'off':
                pass
            elif h in SECTIONS or clean_heading(t).lower() in SECTIONS:
                section = clean_heading(t if clean_heading(t).lower() in SECTIONS else pending + ' ' + t)
                section = section[0].upper() + section[1:].lower() if section.isupper() else section
                pending, broken = '', False
                continue
            pending = t if mode != 'off' and any(sec.startswith(clean_heading(t).lower() + ' ') for sec in SECTIONS) and len(t) > 3 else ''
            if pending:
                continue
            if _find(lw, 'Name') is not None and _find(lw, 'Pay') is not None:
                if _find(lw, 'Principal') is not None:
                    mode, broken = 'on', False
                    starts = [('programme', 0), ('name', _find(lw, 'Name')),
                              ('commitments', _find(lw, 'Programme', 'commitments') or _find(lw, 'Programme')), ('pay', _find(lw, 'Pay'))]
                    continue
                if _find(lw, 'Role') is not None:
                    mode, broken = 'off', False
                    order = sorted([('pay', _find(lw, 'Pay')), ('name', _find(lw, 'Name')), ('role', _find(lw, 'Role'))], key=lambda c: c[1])
                    starts = [(order[0][0], 0)] + order[1:]
                    continue
            if mode is None:
                continue
            c = split_cols(lw, starts)
            if mode == 'on':
                pay_txt = c['pay']
                if not pay_txt and BAND.search(c['commitments']):
                    pay_txt = BAND.search(c['commitments']).group(0)
                    c['commitments'] = BAND.sub('', c['commitments']).strip()
                if c['programme'] and not (c['name'] or c['commitments'] or pay_txt):
                    h = clean_heading(c['programme'])
                    if h.lower() in SECTIONS:
                        section, broken = h, False
                    elif on_air and not broken:
                        on_air[-1]['programme'] = (on_air[-1]['programme'] + ' ' + c['programme']).strip()
                    continue
                if c['name'] and not is_name(c['name']):
                    broken = True
                    continue
                if c['name']:
                    broken = False
                    prev = on_air[-1] if on_air and on_air[-1]['section'] == section else None
                    prog = c['programme']
                    if prev and prog and (prev['programme'].endswith(' and') or prog[0].islower() or prog[0] == '('):
                        prev['programme'] = prev['programme'] + ' ' + prog
                        prog = ''
                    rec = dict(section=section, programme=prog or (prev['programme'] if prev else ''),
                               name=c['name'].rstrip('*'), commitments=[c['commitments']] if c['commitments'] else [], band=band(pay_txt), local=None)
                    on_air.append(rec)
                    continue
                if not on_air or broken:
                    continue
                rec = on_air[-1]
                if c['programme']:
                    rec['programme'] = (rec['programme'] + ' ' + c['programme']).strip()
                if c['commitments']:
                    rec['commitments'].append(c['commitments'])
                if pay_txt:
                    if rec['band'] is None and band(pay_txt):
                        rec['band'] = band(pay_txt)
                    elif LOCAL.search(pay_txt):
                        rec['local'] = pay_txt
            else:
                b = band(c['pay'])
                name_x = dict(starts)['name']
                if not b and not BAND.search(t) and lw[0][0] < name_x - 4 and not c['role']:
                    # a group heading; long ones ("Technology Group and Product Group") run on under Name
                    group, broken = clean_heading(t), False
                    continue
                if c['name'] and not is_name(c['name']):
                    broken = True
                    continue
                if c['name']:
                    broken = False
                    prev = off_air[-1]['band'] if off_air and off_air[-1]['group'] == group else None
                    off_air.append(dict(group=group, name=c['name'].rstrip('*'), role=c['role'], band=b or prev))
                elif broken or not off_air:
                    continue
                elif c['role']:
                    off_air[-1]['role'] = (off_air[-1]['role'] + ' ' + c['role']).strip()
                elif b and off_air[-1]['band'] is None:
                    off_air[-1]['band'] = b
    # commitments that wrapped mid-phrase were joined with "; "; undo that where the next line plainly continues
    for r in on_air:
        r['commitments'] = join_wrapped(r['commitments']) if r['commitments'] else ''
        r['programme'] = re.sub(r'(\s+(\d{2,3}|Governance|continued|\(continued\)))+$', '', re.sub(r'\s+', ' ', r['programme'])).strip()
        if r['band'] is None:
            issues.append(f"on-air: no pay band printed for {r['name']}")
    for r in off_air:
        if r['band'] is None:
            issues.append(f"off-air: no pay band printed for {r['name']}")
    return on_air, off_air, issues


EXP_KEYS = {'full': 'name', 'name': 'name', 'grouping': 'grouping', 'sub-type': 'subtype', 'sub': 'subtype', 'type': 'subtype',
            'reason': 'reason', 'date': 'date', 'incurred': 'date', 'amount': 'amount', '£': None,
            'reimbursement': 'reimbursement', 'publication': 'notes', 'notes': 'notes'}


def _exp_header(block):
    """Column centres from a (possibly multi-line) expenses header. Words of one heading are near each other."""
    cols = []  # [key, x0, x1]
    for w in sorted(block, key=lambda w: w[0]):
        key = EXP_KEYS.get(w[4].lower(), 'unknown')
        if key is None:
            continue
        if key == 'amount' and cols and cols[-1][0] == 'reimbursement' and w[0] - cols[-1][2] < 60:
            cols[-1][2] = max(cols[-1][2], w[2]); continue
        same = [c for c in cols if c[0] == key and (w[0] - c[2] < 25 or (c[1] - 5 <= w[0] <= c[2] + 5))]
        if same:
            same[0][1], same[0][2] = min(same[0][1], w[0]), max(same[0][2], w[2])
        elif key != 'unknown':
            cols.append([key, w[0], w[2]])
    # a stacked header ("Reimbursement / Amount £") can put a second Amount under Reimbursement: keep the leftmost
    seen, out = set(), []
    for c in sorted(cols, key=lambda c: c[1]):
        if c[0] not in seen:
            seen.add(c[0]); out.append(c)
    return out if {'name', 'grouping', 'date', 'amount'} <= seen else None


def _exp_col(w, cols, date_left=None):
    """The column whose centre-to-centre band holds the word's left edge (headers may be centred, cells left-aligned).

    Long Reason cells reach towards the Date column, so where the table's dates start is the hard edge
    between the text columns on the left and the date and amount columns on the right."""
    if date_left is not None:
        k = next(i for i, c in enumerate(cols) if c[0] == 'date')
        cols = cols[k:] if w[0] >= date_left - 3 else cols[:k]
    centres = [(c[1] + c[2]) / 2 for c in cols]
    for i in range(len(cols) - 1, -1, -1):
        lo = cols[0][1] - 1000 if i == 0 else (centres[i - 1] + centres[i]) / 2
        if w[0] >= lo - 2:
            return cols[i][0]
    return cols[0][0]


def parse_expenses(bbox_html):
    """Rows of a quarterly expenses report: name, grouping, subtype, reason, date (ISO), amount, notes.

    Each person's table can have its own header and column widths. Cells that wrap are printed on
    extra lines above and below the row's date, so a line without a date goes to the nearest
    line in the same table that has one."""
    rows, issues = [], []
    for ws in words(bbox_html):
        ls = lines(ws)
        tables, cur, skip = [], None, set()
        for i, (cy, lw) in enumerate(ls):
            if i in skip:
                continue
            if any(w[4] in ('Grouping', 'GROUPING') for w in lw):
                near = [j for j in range(max(0, i - 2), min(len(ls), i + 3)) if abs(ls[j][0] - cy) < 14
                        and not any(DATE.match(w[4]) for w in ls[j][1])]
                cols = _exp_header([w for j in near for w in ls[j][1]])
                if cols:
                    if cur and any(j < i for j in near):
                        cur['body'] = [b for b in cur['body'] if b[0] < min(ls[j][0] for j in near) - 1]
                    cur = {'cols': cols, 'body': []}
                    tables.append(cur)
                    skip.update(near)
                    continue
            if cur is not None:
                cur['body'].append((cy, lw))
        for t in tables:
            cols, body = t['cols'], t['body']
            anchors = [c for c, lw in body if any(DATE.match(w[4]) and _exp_col(w, cols) == 'date' for w in lw)]
            if not anchors:
                continue
            date_left = min(w[0] for c, lw in body for w in lw if DATE.match(w[4]) and _exp_col(w, cols) == 'date')
            cells = {a: {c[0]: [] for c in cols} for a in anchors}
            for c, lw in body:
                a = min(anchors, key=lambda a: (abs(a - c), a))
                if abs(a - c) > 16:
                    continue
                for w in lw:
                    cells[a][_exp_col(w, cols, date_left)].append((c, w))
            for a in anchors:
                r = {k: ' '.join(w[4] for c, w in sorted(v, key=lambda cw: (round(cw[0]), cw[1][0]))) for k, v in cells[a].items()}
                m = DATE.match(r['date'].split(' ')[0])
                toks = [x for x in r.get('amount', '').replace(',', '').replace('£', '').split(' ') if x]
                amt = [x for x in toks if NUM.match(x)][-1:]
                stray = [x for x in toks if not NUM.match(x)]
                if stray:  # the end of a wrapped cell to the left (e.g. "STNS", "- LONDON") printed under Amount
                    order = [c[0] for c in cols]
                    left = order[order.index('amount') - 1] if order.index('amount') > 0 else 'reason'
                    left = 'reason' if left == 'date' else left
                    r[left] = (r.get(left, '') + ' ' + ' '.join(stray)).strip()
                if not m or not amt:
                    issues.append('expenses: unreadable row ' + repr(r)[:200])
                    continue
                name = re.sub(r'^(Mr|Mrs|Ms|Miss|Dr|Mx|Sir|Dame|Lord|Lady)\s+', '', r['name']).strip()
                rows.append(dict(name=name, grouping=r.get('grouping', ''), subtype=r.get('subtype', ''), reason=r.get('reason', ''),
                                 date=f'{m.group(3)}-{m.group(2)}-{m.group(1)}', amount=round(float(amt[0]), 2),
                                 notes=' '.join(x for x in (r.get('notes') or '').split() if x not in ('0', '0.00'))))
    return rows, issues
