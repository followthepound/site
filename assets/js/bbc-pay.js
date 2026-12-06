// BBC pay disclosures (Annual Report) and senior leaders' expenses, from data/bbc/.
(function () {
  'use strict';
  const box = document.getElementById('bbc-pay-body'); if (!box) return;
  const el = (tag, props, ...kids) => {
    const e = document.createElement(tag);
    if (props) for (const [k, v] of Object.entries(props)) { if (v == null) continue; if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v; else e.setAttribute(k, v); }
    for (const k of kids) if (k != null) e.append(k);
    return e;
  };
  const pounds = v => '£' + Math.round(v).toLocaleString('en-GB');
  const pence = v => (v < 0 ? '−£' : '£') + Math.abs(v).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const band = b => b ? pounds(b.low) + ' – ' + pounds(b.high) : 'No band printed';
  const ext = (href, text) => el('a', { href, target: '_blank', rel: 'noopener noreferrer', text });
  const fold = t => (t || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[’']/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  const yearText = y => y.replace('-', '/');
  const ukDate = d => { const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d || ''); return m ? m[3] + '/' + m[2] + '/' + m[1] : (d || ''); };
  const load = f => fetch('./data/bbc/' + f, { cache: 'no-store' }).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
  const table = (head, rows, cls) => {
    const t = el('table', { class: 'proc-table' + (cls ? ' ' + cls : '') }, el('tr', null, ...head.map(h => el('th', { text: h }))));
    for (const r of rows) t.append(r instanceof Node ? r : el('tr', null, ...r.map(c => el('td', null, c instanceof Node ? c : document.createTextNode(c == null ? '' : String(c))))));
    return el('div', { class: 'table-wrap' }, t);
  };

  Promise.all([load('pay.json'), load('photos.json').catch(() => ({})), load('expenses.json').catch(() => null)]).then(([pay, photos, expenses]) => {
    const years = pay.years;
    // everyone's history across years, by name as printed
    const hist = {};
    for (const y of years) {
      for (const r of y.on_air) (hist[fold(r.name)] = hist[fold(r.name)] || []).push({ year: y.year, kind: 'On-air', what: [r.programme, r.commitments].filter(Boolean).join(': '), band: r.band, local: r.local });
      for (const r of y.off_air) (hist[fold(r.name)] = hist[fold(r.name)] || []).push({ year: y.year, kind: 'Senior leader', what: [r.group, r.role].filter(Boolean).join(': '), band: r.band });
    }
    const expensesBy = {};
    for (const q of (expenses ? expenses.quarters : [])) for (const row of q.rows) {
      const p = expensesBy[fold(row[0])] = expensesBy[fold(row[0])] || {};
      (p[q.quarter + ' · ' + q.kind] = p[q.quarter + ' · ' + q.kind] || { q, rows: [] }).rows.push(row);
    }

    const photo = (name, size) => {
      const p = (photos[name] || {}).photo;
      if (!p) return null;
      const img = el('img', { class: size > 60 ? 'rp-mp-photo' : 'bbc-thumb', src: p.thumb, alt: 'Photo of ' + name, width: String(size), height: String(size), loading: 'lazy' });
      img.onerror = () => img.remove();
      return img;
    };
    const credit = name => {
      const p = (photos[name] || {}).photo;
      if (!p) return el('p', { class: 'small', text: 'No openly licensed photo found. BBC publicity photos are copyright, so none is shown.' });
      return el('p', { class: 'small' }, 'Photo: ', p.author, ', ', p.licence_url ? ext(p.licence_url, p.licence) : p.licence, ', via ', ext(p.file_page, 'Wikimedia Commons'));
    };

    // ------------------------------------------------------------ detail panel (shared)
    const detail = el('aside', { class: 'card rp-detail', id: 'bbc-detail', 'aria-label': 'Person detail', tabindex: '-1', hidden: '' });
    let split = null;
    function closeDetail() { detail.hidden = true; detail.replaceChildren(); if (split) split.classList.remove('open'); document.body.classList.remove('rp-split-open'); }
    function openDetail(name, host) {
      if (split && split !== host) split.classList.remove('open');
      split = host;
      if (detail.parentNode !== host) host.prepend(detail);
      const h = (hist[fold(name)] || []).slice().sort((a, b) => b.year.localeCompare(a.year));
      const x = el('button', { type: 'button', class: 'rp-close', 'aria-label': 'Close', text: '×' }); x.onclick = closeDetail;
      const kids = [el('div', { class: 'rp-detail-bar' }, el('strong', { text: name }), x),
        el('div', { class: 'rp-mp-head' }, photo(name, 96), el('div', null, el('h3', { text: name }), el('p', { class: 'small', text: h.length ? h[0].kind + ' · ' + h[0].what : '' }))),
        credit(name)];
      if (h.length) {
        kids.push(el('h4', { text: 'Pay from licence fee revenue, by year' }),
          table(['Year', 'Listed as', 'Pay band'], h.map(r => [yearText(r.year), r.what, band(r.band) + (r.local ? ' (' + r.local + ')' : '')]), 'rp-claims'),
          el('p', { class: 'small', text: 'Years not shown: not on the list, so paid below the threshold from licence fee revenue, or not at the BBC. Names are matched as printed in each report, ignoring accents.' }));
      }
      const ex = expensesBy[fold(name)];
      if (ex) {
        kids.push(el('h4', { text: 'Expenses claimed' }));
        for (const [label, { q, rows }] of Object.entries(ex).sort((a, b) => b[0].localeCompare(a[0]))) {
          const total = rows.reduce((s, r) => s + r[5], 0);
          kids.push(el('details', null, el('summary', { text: q.quarter.replace(/^(\d{4})-(\d\d)/, '$1/$2') + ' (' + q.months + ')' + (q.kind !== 'expenses' ? ', ' + q.kind : '') + ': ' + pence(total) + ' in ' + rows.length + ' items' }),
            table(['Date', 'Type', 'Reason', 'Amount'], rows.slice().sort((a, b) => a[4].localeCompare(b[4])).map(r => [ukDate(r[4]), [r[1], r[2]].filter(Boolean).join(': '), [r[3], r[6]].filter(Boolean).join(' · '), pence(r[5])]), 'rp-claims'),
            el('p', { class: 'small' }, 'Source: ', ext(q.source, 'BBC expenses report (PDF)'))));
        }
      } else if (h.some(r => r.kind === 'Senior leader') && expenses) {
        kids.push(el('p', { class: 'small', text: 'No expenses found under this exact name in the quarterly reports read here (' + expenses.quarters.map(q => q.quarter).filter((v, i, a) => a.indexOf(v) === i).join(', ') + '). The reports sometimes print a fuller name.' }));
      }
      detail.replaceChildren(...kids);
      detail.hidden = false; host.classList.add('open'); document.body.classList.add('rp-split-open');
      detail.scrollTop = 0; detail.focus({ preventScroll: true });
      if (window.matchMedia('(max-width:900px)').matches) detail.scrollIntoView({ block: 'start' });
    }
    const nameButton = (name, host) => { const b = el('button', { type: 'button', class: 'linklike', text: name }); b.onclick = () => openDetail(name, host); return b; };

    // ------------------------------------------------------------ tabs
    const tabs = el('div', { class: 'filters', role: 'tablist' });
    const panes = {};
    function addTab(id, label, render) {
      const b = el('button', { type: 'button', role: 'tab', 'aria-selected': 'false', text: label });
      const pane = el('div', { role: 'tabpanel', hidden: '' });
      let done = false;
      b.onclick = () => {
        closeDetail();
        for (const [k, p] of Object.entries(panes)) { p.pane.hidden = k !== id; p.btn.setAttribute('aria-selected', String(k === id)); p.btn.style.opacity = k === id ? '1' : '.65'; }
        if (!done) { done = true; render(pane); }
        try { history.replaceState(null, '', '#bbc-pay/' + id); } catch (e) { /* ignore */ }
      };
      panes[id] = { btn: b, pane };
      tabs.append(b);
      return pane;
    }

    // One list (on-air or off-air) for a chosen year, with a text filter, a category filter and a sort.
    function payList(pane, kind) {
      const isOn = kind === 'on';
      const pre = 'bbc-' + kind;
      const yearSel = el('select', { id: pre + '-year' }, ...years.map(y => el('option', { value: y.year, text: yearText(y.year) })));
      const catSel = el('select', { id: pre + '-cat' });
      const q = el('input', { id: pre + '-q', type: 'search', placeholder: isOn ? 'Name or programme' : 'Name or role', autocomplete: 'off' });
      const sortSel = el('select', { id: pre + '-sort' }, el('option', { value: 'pay', text: 'Highest pay first' }), el('option', { value: 'name', text: 'Name A to Z' }));
      const summary = el('div', { class: 'grid' }), out = el('div');
      const host = el('div', { class: 'rp-split' }, detail, el('div', { class: 'rp-list' }, summary, out));
      pane.replaceChildren(el('div', { class: 'filters' },
        el('div', null, el('label', { for: pre + '-year', text: 'Financial year' }), yearSel),
        el('div', null, el('label', { for: pre + '-cat', text: isOn ? 'Area' : 'Part of the BBC' }), catSel),
        el('div', null, el('label', { for: pre + '-q', text: 'Search' }), q),
        el('div', null, el('label', { for: pre + '-sort', text: 'Sort by' }), sortSel)), host);
      const src = el('p', { class: 'small' });
      pane.append(src);
      function fillCats() {
        const y = years.find(v => v.year === yearSel.value);
        const cats = [...new Set((isOn ? y.on_air : y.off_air).map(r => isOn ? r.section : r.group))].filter(Boolean);
        const keep = catSel.value;
        catSel.replaceChildren(el('option', { value: '', text: 'All' }), ...cats.map(c => el('option', { value: c, text: c })));
        if (cats.includes(keep)) catSel.value = keep;
      }
      function render() {
        const y = years.find(v => v.year === yearSel.value);
        const all = isOn ? y.on_air : y.off_air;
        const f = fold(q.value), cat = catSel.value;
        let rows = all.filter(r => (!cat || (isOn ? r.section : r.group) === cat) && (!f || fold([r.name, r.programme, r.commitments, r.role, r.group].join(' ')).includes(f)));
        rows = rows.slice().sort(sortSel.value === 'name' ? (a, b) => a.name.localeCompare(b.name) : (a, b) => ((b.band || {}).low || 0) - ((a.band || {}).low || 0) || a.name.localeCompare(b.name));
        const banded = all.filter(r => r.band);
        const lo = banded.reduce((s, r) => s + r.band.low, 0), hi = banded.reduce((s, r) => s + r.band.high, 0);
        const top = banded.slice().sort((a, b) => b.band.low - a.band.low)[0];
        summary.replaceChildren(
          el('div', null, el('h4', { text: (isOn ? 'Presenters, editors and correspondents' : 'Senior leaders') + ' listed, ' + yearText(y.year) }), el('p', { class: 'result', text: String(all.length) }),
            el('p', { class: 'small', text: 'Paid more than ' + pounds(y.threshold || 150000) + ' from licence fee revenue in the year.' })),
          el('div', null, el('h4', { text: 'Their combined pay' }), el('p', { class: 'result', text: '£' + (lo / 1e6).toFixed(1) + 'm – £' + (hi / 1e6).toFixed(1) + 'm' }),
            el('p', { class: 'small', text: 'Adding up the bottom and the top of each person’s band.' })),
          top ? el('div', null, el('h4', { text: 'Highest paid' }), el('p', { class: 'result', text: top.name }), el('p', { class: 'small', text: band(top.band) + ' · ' + (isOn ? top.programme : top.role) })) : null);
        const head = isOn ? ['', 'Name', 'Programme', 'Commitments', 'Pay'] : ['', 'Name', 'Role', 'Part of the BBC', 'Pay'];
        const trs = rows.map(r => el('tr', null,
          el('td', { class: 'bbc-photo-cell' }, photo(r.name, 40)),
          el('td', null, nameButton(r.name, host)),
          el('td', { class: 'bbc-text', text: isOn ? r.programme : r.role }),
          el('td', { class: 'bbc-text', text: isOn ? r.commitments : r.group }),
          el('td', { class: 'rp-amount' }, band(r.band), r.local ? el('span', { class: 'small rp-flag', text: r.local }) : null)));
        out.replaceChildren(rows.length ? table(head, trs, 'rp-claims bbc-table') : el('p', { text: 'Nobody matches.' }),
          all.some(r => !r.band) ? el('p', { class: 'small', text: '“No band printed”: the report lists the name without a pay figure. In the early years the BBC kept people from the previous year’s list for comparison even when they were paid less than the threshold.' }) : null,
          isOn && all.some(r => r.local) ? el('p', { class: 'small', text: 'Presenters based abroad are paid a local salary; the BBC converts it into pounds and prints the local band too.' }) : null);
        src.replaceChildren('Source: ', ext(y.source, 'BBC Group Annual Report and Accounts ' + yearText(y.year) + ', Pay disclosures (PDF)'), ' · ', ext(y.page, 'publication page'),
          '. Photos only where an openly licensed one exists on Wikimedia Commons (credited beside it).');
      }
      yearSel.onchange = () => { fillCats(); closeDetail(); render(); };
      catSel.onchange = q.oninput = sortSel.onchange = render;
      fillCats(); render();
    }

    function expensesList(pane) {
      if (!expenses || !expenses.quarters.length) { pane.replaceChildren(el('p', { text: 'The expenses reports could not be read yet.' })); return; }
      const qs = expenses.quarters;
      const sel = el('select', { id: 'bbc-exp-q' }, ...qs.map((q, i) => el('option', { value: String(i), text: q.quarter.replace(/^(\d{4})-(\d\d)/, '$1/$2') + ' (' + q.months + ')' + (q.kind !== 'expenses' ? ', ' + q.kind : '') })));
      const q = el('input', { id: 'bbc-exp-name', type: 'search', placeholder: 'Name', autocomplete: 'off' });
      const out = el('div'), summary = el('div', { class: 'grid' });
      const host = el('div', { class: 'rp-split' }, detail, el('div', { class: 'rp-list' }, summary, out));
      pane.replaceChildren(el('div', { class: 'filters' }, el('div', null, el('label', { for: 'bbc-exp-q', text: 'Quarter' }), sel), el('div', null, el('label', { for: 'bbc-exp-name', text: 'Search' }), q)), host,
        el('p', { class: 'small' }, 'Source: ', ext(expenses.page, 'BBC expenses disclosures'), '. Travel booked centrally (flights, hotels) was published separately as “central bookings” until 2024/25 and is included in the expenses reports since 2025/26. Negative amounts are refunds or credits.'));
      function render() {
        const cur = qs[Number(sel.value)];
        const per = {};
        for (const r of cur.rows) { const p = per[r[0]] = per[r[0]] || { n: 0, total: 0, kinds: {} }; p.n++; p.total += r[5]; p.kinds[r[1]] = (p.kinds[r[1]] || 0) + r[5]; }
        const f = fold(q.value);
        const people = Object.entries(per).filter(([n]) => !f || fold(n).includes(f)).sort((a, b) => b[1].total - a[1].total);
        summary.replaceChildren(
          el('div', null, el('h4', { text: 'Total in the quarter' }), el('p', { class: 'result', text: pence(cur.total) }), el('p', { class: 'small', text: cur.rows.length + ' items, ' + Object.keys(per).length + ' people' })),
          el('div', null, el('h4', { text: 'Largest headings' }), el('p', { class: 'small', text: Object.entries(cur.rows.reduce((s, r) => { s[r[1]] = (s[r[1]] || 0) + r[5]; return s; }, {})).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([k, v]) => k + ' ' + pence(v)).join(' · ') })));
        out.replaceChildren(table(['Name', 'Items', 'Biggest heading', 'Total'], people.map(([n, p]) => [nameButton(n, host), p.n, Object.entries(p.kinds).sort((a, b) => b[1] - a[1])[0][0], pence(p.total)])),
          el('p', { class: 'small' }, 'Source for this quarter: ', ext(cur.source, 'BBC report (PDF)'), '. Read from the PDF; a handful of rows whose cells wrap unusually may be split slightly differently from the printed page.'));
      }
      sel.onchange = () => { closeDetail(); render(); };
      q.oninput = render;
      render();
    }

    box.replaceChildren(tabs);
    box.append(addTab('on-air', 'Presenters (on-air)', pane => payList(pane, 'on')));
    box.append(addTab('leaders', 'Senior leaders (off-air)', pane => payList(pane, 'off')));
    box.append(addTab('expenses', 'Senior leaders’ expenses', expensesList));
    // #bbc-pay/<tab> or #bbc-pay/person/<name> (from the site search)
    function fromHash(first) {
      const want = (/^#bbc-pay\/([\w-]+)/.exec(location.hash) || [])[1];
      const person = want === 'person' ? decodeURIComponent(location.hash.split('/').slice(2).join('/')) : null;
      if (!first && !want) return;
      const tab = person ? (years[0].on_air.some(r => r.name === person) ? 'on-air' : 'leaders') : want;
      (panes[tab] || panes['on-air']).btn.click();
      if (person && hist[fold(person)]) {
        const host = panes[tab].pane.querySelector('.rp-split');
        if (host) { openDetail(person, host); box.scrollIntoView({ block: 'start' }); }
      }
    }
    window.addEventListener('hashchange', () => fromHash(false));
    fromHash(true);
  }).catch(() => { box.textContent = 'BBC pay data is not available yet.'; });
})();
