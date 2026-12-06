// MPs' pay and business costs (IPSA) and councillors' allowances (council statements), from data/representatives/.
(function () {
  'use strict';
  const box = document.getElementById('representatives-pay-body'); if (!box) return;
  const el = (tag, props, ...kids) => {
    const e = document.createElement(tag);
    if (props) for (const [k, v] of Object.entries(props)) { if (v == null) continue; if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v; else e.setAttribute(k, v); }
    for (const k of kids) if (k != null) e.append(k);
    return e;
  };
  const pounds = v => v == null ? 'Not published' : (v < 0 ? '−£' : '£') + Math.abs(Math.round(v)).toLocaleString('en-GB');
  const pence = v => v == null ? 'Not published' : (v < 0 ? '−£' : '£') + Math.abs(v).toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const ext = (href, text) => el('a', { href, target: '_blank', rel: 'noopener noreferrer', text });
  const table = (caption, head, rows, cls) => {
    const t = el('table', { class: 'proc-table' + (cls ? ' ' + cls : '') }, caption ? el('caption', { text: caption }) : null, el('tr', null, ...head.map(h => el('th', { text: h }))));
    for (const r of rows) t.append(r instanceof Node ? r : el('tr', null, ...r.map(c => el('td', null, c instanceof Node ? c : document.createTextNode(c == null ? '' : String(c))))));
    return el('div', { class: 'table-wrap' }, t);
  };
  // accent- and punctuation-insensitive text, so 'ynys mon' finds 'Ynys Môn' and 'queens park' finds 'Queen's Park'
  const fold = t => (t || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  // 0 = starts with, 1 = a word starts with, 2 = contains, 9 = no match
  const rankText = (text, f) => { const t = fold(text); return t.startsWith(f) ? 0 : (' ' + t).includes(' ' + f) ? 1 : t.includes(f) ? 2 : 9; };
  // Suggestions under a search box (combobox): find(f) returns [{title, sub, pick}] for the folded query f.
  function suggest(q, sugg, prefix, find, emptyText) {
    let matches = [], active = -1;
    const isOpen = () => sugg.classList.contains('open');
    function close() { sugg.classList.remove('open'); q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); active = -1; }
    function setActive(i) {
      const opts = sugg.querySelectorAll('.suggestion');
      opts.forEach((o, j) => o.setAttribute('aria-selected', String(j === i)));
      active = i;
      if (opts[i]) { q.setAttribute('aria-activedescendant', opts[i].id); opts[i].scrollIntoView({ block: 'nearest' }); }
    }
    function choose(m) { close(); m.pick(); }
    function open() {
      const f = fold(q.value);
      if (!f) { matches = []; close(); return; }
      matches = find(f) || [];
      sugg.replaceChildren(...(matches.length ? matches.map((m, i) => {
        const o = el('button', { type: 'button', class: 'suggestion', role: 'option', id: prefix + i, 'aria-selected': 'false', tabindex: '-1' }, el('strong', { text: m.title }), m.sub ? el('small', { text: m.sub }) : null);
        o.addEventListener('mousedown', e => e.preventDefault()); o.onclick = () => choose(m);
        return o;
      }) : [el('div', { class: 'empty', text: emptyText() })]));
      sugg.classList.add('open'); q.setAttribute('aria-expanded', 'true'); active = -1;
    }
    q.addEventListener('keydown', e => {
      if (e.key === 'Escape') { close(); return; }
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (!isOpen()) open();
        if (matches.length) setActive((active + (e.key === 'ArrowDown' ? 1 : -1) + matches.length + (active < 0 && e.key === 'ArrowUp' ? 1 : 0)) % matches.length);
      } else if (e.key === 'Enter') {
        if (isOpen() && matches[active]) { e.preventDefault(); choose(matches[active]); } else close();
      }
    });
    q.addEventListener('blur', close);
    q.addEventListener('focus', () => q.value && open());
    return open;
  }
  const BUDGETS = [['staffing', 'Staffing (paying the MP’s staff)'], ['office', 'Office costs (constituency office, rent, equipment)'], ['accommodation', 'Accommodation (London or constituency home)'], ['travel', 'Travel and subsistence'], ['winding_up', 'Winding-up (closing the office after leaving)'], ['other', 'Other costs (security, disability support, contingency)']];
  const spend = (m, k) => (m.budgets[k] || {}).spend || 0;
  const businessTotal = m => BUDGETS.reduce((s, [k]) => s + spend(m, k), 0);
  const personal = m => (m.pay.basic_salary || 0) + (m.pay.additional_salary || 0) + (m.pay.lalp || 0) + (m.pay.resettlement || 0);

  const tabs = el('div', { class: 'filters', role: 'tablist' });
  const panes = {};
  function addTab(id, label, render) {
    const b = el('button', { type: 'button', role: 'tab', 'aria-selected': 'false', text: label });
    const pane = el('div', { role: 'tabpanel', hidden: '' });
    let done = false;
    b.onclick = (ev) => {
      for (const [k, p] of Object.entries(panes)) { p.pane.hidden = k !== id; p.btn.setAttribute('aria-selected', String(k === id)); p.btn.style.opacity = k === id ? '1' : '.65'; }
      if (!done) { done = true; render(pane); }
      if (ev && ev.isTrusted) try { history.replaceState(null, '', '#representatives-pay/' + id); } catch (e) { /* ignore */ }
    };
    panes[id] = { btn: b, pane };
    tabs.append(b);
    return pane;
  }
  box.replaceChildren(tabs);

  const load = f => fetch('./data/representatives/' + f, { cache: 'no-store' }).then(r => { if (!r.ok) throw new Error(f); return r.json(); });

  // ---------------------------------------------------------------- MPs
  box.append(addTab('mps', 'MPs', pane => {
    pane.append(el('p', { text: 'Loading MPs’ pay…' }));
    load('mps-index.json').then(idx => {
      const rates = idx.rates || {}, mp = rates.mp_salary || [], ch = rates.committee_chair_salary || [];
      const yearSel = el('select', { id: 'rp-mp-year' }, ...idx.years.map(y => el('option', { value: y.file, text: y.year })));
      const q = el('input', { id: 'rp-mp-query', type: 'search', placeholder: 'Name or constituency', autocomplete: 'off', role: 'combobox', 'aria-autocomplete': 'list', 'aria-expanded': 'false', 'aria-controls': 'rp-mp-suggestions' });
      const sugg = el('div', { id: 'rp-mp-suggestions', class: 'suggestions', role: 'listbox', 'aria-label': 'Matching MPs' });
      const SORTS = { name: ['Name', null], personal: ['personal pay', personal], business: ['business costs', businessTotal], staffing: ['staffing costs', m => spend(m, 'staffing')], office: ['office costs', m => spend(m, 'office')], accommodation: ['accommodation costs', m => spend(m, 'accommodation')], travel: ['travel costs', m => spend(m, 'travel')] };
      // one control for field and direction: value is "field:asc" or "field:desc"
      const sortSel = el('select', { id: 'rp-mp-sort' }, el('option', { value: 'name:asc', text: 'Name A to Z' }), el('option', { value: 'name:desc', text: 'Name Z to A' }),
        ...Object.entries(SORTS).filter(([k]) => k !== 'name').flatMap(([k, [t]]) => [el('option', { value: k + ':desc', text: 'Highest ' + t }), el('option', { value: k + ':asc', text: 'Lowest ' + t })]));
      const regionSel = el('select', { id: 'rp-mp-region' }), areaSel = el('select', { id: 'rp-mp-area' });
      const geoBox = [el('div', null, el('label', { for: 'rp-mp-region', text: 'Region or nation' }), regionSel), el('div', null, el('label', { for: 'rp-mp-area', text: 'County / authority', title: 'County council or unitary authority (ONS)' }), areaSel)];
      geoBox.forEach(b => { b.hidden = true; });
      const head = el('div'), out = el('div'), geoNote = el('p', { class: 'small', hidden: '' });
      // Selecting an MP splits the list: the MP's detail on the left, the (narrower) list on the right.
      const detail = el('aside', { class: 'card rp-detail', id: 'rp-mp-detail', 'aria-label': 'MP detail', tabindex: '-1', hidden: '' });
      const split = el('div', { class: 'rp-split' }, detail, el('div', { class: 'rp-list' }, head, out));
      let current = null;
      const ratesBox = el('div', { class: 'grid' },
        el('div', null, el('h4', { text: 'MP salary, from ' + (mp[0] || [''])[0] }), el('p', { class: 'result', text: pounds((mp[0] || [])[1]) }),
          el('p', { class: 'small', text: 'Set by IPSA, the same for every MP. ' + (mp[1] ? 'From ' + mp[1][0] + ': ' + pounds(mp[1][1]) + '.' : '') })),
        el('div', null, el('h4', { text: 'Extra for select committee chairs' }), el('p', { class: 'result', text: pounds((ch[0] || [])[1]) }),
          el('p', { class: 'small', text: 'An additional salary on top of the MP salary, also set by IPSA (members of the Panel of Chairs get one too).' })));
      const ms = idx.ministerial_salaries;
      let ministers = null;
      if (ms) {
        const rows = [];
        for (const s of ms.sections) for (const r of s.rows) rows.push([r.posts.join('; '), s.title.replace(/^Ministers who are members of the /, ''), pounds(r.entitled), pounds(r.claimed)]);
        ministers = el('details', null, el('summary', { text: 'Ministers: salary paid on top of the MP salary (' + ms.title.replace(/^Salaries of members of His Majesty's Government:\s*/, '') + ')' }),
          el('p', { class: 'small', text: 'Ministers in the Commons get their MP salary plus a ministerial salary. “Claimed” is what ministers actually take; it is lower because ministers have not taken the increases since 2010. Ministers in the Lords receive only the ministerial salary.' }),
          table(null, ['Post', 'House', 'Entitled', 'Claimed'], rows), ext(ms.page, 'Cabinet Office: salaries of members of His Majesty’s Government'));
      }
      pane.replaceChildren(ratesBox, ministers || '', el('div', { class: 'filters' }, el('div', null, el('label', { for: 'rp-mp-year', text: 'Financial year' }), yearSel), el('div', null, el('label', { for: 'rp-mp-query', text: 'Search' }), el('div', { class: 'search-wrap' }, q, sugg)), ...geoBox, el('div', null, el('label', { for: 'rp-mp-sort', text: 'Sort by' }), sortSel)), split,
        el('p', { class: 'small' }, 'Source: ', ext(idx.page, 'IPSA annual publication of MPs’ budgets, costs and claims'), ' and ', ext(rates.page || idx.page, 'IPSA: MPs’ pay and pensions'), '. Business costs pay for running an MP’s office and staff; they are not income to the MP. Accommodation and travel are paid to let MPs work in two places.'), geoNote);
      let data = null, geo = null;
      const CLAIM_SORTS = { 'date:desc': 'Newest first', 'date:asc': 'Oldest first', 'paid:desc': 'Largest first', 'paid:asc': 'Smallest first' };
      const claimFiles = {};
      const loadClaims = (year, id) => claimFiles[year + '/' + id] || (claimFiles[year + '/' + id] = load('claims/' + year + '/' + id + '.json').catch(e => { delete claimFiles[year + '/' + id]; throw e; }));
      const ukDate = d => { const m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d || ''); return m ? m[3] + '/' + m[2] + '/' + m[1] : (d || ''); };
      // Every claim line IPSA published for the MP, with a category filter, a text filter and a sort.
      function claimList(m, box) {
        const c = m.claims;
        const grouped = () => {
          if (!c) return el('p', { class: 'small', text: 'IPSA published no claims for ' + m.name + ' in ' + data.year + '.' });
          const rows = [];
          for (const [cat, types] of Object.entries(c.by_category).sort()) for (const [t, v] of Object.entries(types).sort((a, b) => b[1] - a[1])) rows.push([cat, t, pence(v)]);
          return table('Claims grouped by category and cost type', ['Category', 'Cost type', 'Paid'], rows);
        };
        if (!c) { box.replaceChildren(grouped()); return; }
        box.replaceChildren(el('p', { text: 'Loading every claim…' }));
        const year = data.year;
        loadClaims(year, m.id).then(f => {
          if (current !== m) return;
          const col = Object.fromEntries(f.columns.map((k, i) => [k, i]));
          const rows = f.rows.map(r => Object.fromEntries(Object.entries(col).map(([k, i]) => [k, r[i]])));
          const cats = {};
          for (const r of rows) cats[r.category] = (cats[r.category] || 0) + 1;
          const catSel = el('select', { id: 'rp-claim-cat' }, el('option', { value: '', text: 'All categories (' + rows.length.toLocaleString('en-GB') + ')' }),
            ...Object.keys(cats).sort().map(k => el('option', { value: k, text: k + ' (' + cats[k].toLocaleString('en-GB') + ')' })));
          const cq = el('input', { id: 'rp-claim-q', type: 'search', placeholder: 'Supplier, description, place', autocomplete: 'off' });
          const cs = el('select', { id: 'rp-claim-sort' }, ...Object.entries(CLAIM_SORTS).map(([v, t]) => el('option', { value: v, text: t })));
          const sum = el('p', { class: 'small', role: 'status' }), list = el('div');
          function draw() {
            const f2 = fold(cq.value), [k, o] = cs.value.split(':'), dir = o === 'asc' ? 1 : -1;
            const shown = rows.filter(r => (!catSel.value || r.category === catSel.value) && (!f2 || fold([r.cost_type, r.short, r.details, r.journey, r.from, r.to, r.travel, r.status].join(' ')).includes(f2)));
            shown.sort(k === 'date' ? (a, b) => a.date.localeCompare(b.date) * dir || a.claim.localeCompare(b.claim) : (a, b) => (a.paid - b.paid) * dir || a.date.localeCompare(b.date));
            const paid = shown.reduce((s, r) => s + r.paid - r.repaid, 0);
            sum.textContent = shown.length.toLocaleString('en-GB') + ' of ' + rows.length.toLocaleString('en-GB') + ' claim lines · paid, net of repayments: ' + pence(paid) + '.';
            list.replaceChildren(shown.length ? table(null, ['Date', 'What', 'Details', 'Paid'], shown.map(r => {
              const what = el('td', null, el('strong', { text: r.cost_type || r.category }), el('small', { class: 'muted', style: 'display:block', text: r.category }));
              const trip = [r.journey, r.from && r.to ? r.from + ' → ' + r.to : r.from || r.to, r.travel, r.nights ? r.nights + ' night' + (r.nights === 1 ? '' : 's') : '', r.mileage ? r.mileage + ' miles' : ''].filter(Boolean).join(' · ');
              const note = r.status && r.status !== 'Paid' ? r.status + (r.reason_not_paid ? ': ' + r.reason_not_paid : '') + (r.repaid ? ' (' + pence(r.repaid) + ' repaid)' : '') : '';
              const det = el('td', { class: 'rp-claim-text' }, [r.short, r.details].filter(Boolean).join(' · '), trip ? el('small', { class: 'muted', style: 'display:block', text: trip }) : null, note ? el('small', { class: 'rp-flag', text: note }) : null);
              return el('tr', null, el('td', { text: ukDate(r.date), style: 'white-space:nowrap' }), what, det, el('td', { class: 'rp-amount' }, pence(r.paid), r.claimed !== r.paid ? el('small', { class: 'muted', style: 'display:block', text: 'claimed ' + pence(r.claimed) }) : null));
            }), 'rp-claims') : el('p', { text: 'No claim matches this filter.' }));
          }
          catSel.onchange = draw; cq.oninput = draw; cs.onchange = draw;
          box.replaceChildren(
            el('p', { class: 'small', text: 'Every line IPSA published for ' + m.name + ' in ' + year + ': office and staffing costs, rent, travel, hotels and other claims. Staffing payroll is the salaries of the MP’s staff; IPSA publishes small items and some rent and payroll as aggregated yearly figures.' + (c.not_paid ? ' Claims not paid: ' + pence(c.not_paid) + '.' : '') }),
            el('div', { class: 'filters' }, el('div', null, el('label', { for: 'rp-claim-cat', text: 'Category' }), catSel), el('div', null, el('label', { for: 'rp-claim-q', text: 'Filter' }), cq), el('div', null, el('label', { for: 'rp-claim-sort', text: 'Order' }), cs)),
            sum, list, el('details', null, el('summary', { text: 'Totals by category and cost type' }), grouped()),
            el('p', { class: 'small' }, 'Source: ', ext(data.files.individualBusinessCosts, 'IPSA individual business costs ' + year), '.'));
          draw();
        }).catch(() => { if (current === m) box.replaceChildren(el('p', { class: 'small', text: 'The itemised claim list is not available right now; totals by category are shown instead.' }), grouped()); });
      }
      function closeDetail(keepHash) {
        if (!current) return;
        const was = current;
        current = null; detail.hidden = true; detail.replaceChildren(); split.classList.remove('open'); document.body.classList.remove('rp-split-open');
        if (!keepHash) try { history.replaceState(null, '', '#representatives-pay/mps'); } catch (e) { /* ignore */ }
        render();
        const b = out.querySelector('[data-mp="' + was.id + '"]');
        if (b) { b.focus({ preventScroll: true }); b.scrollIntoView({ block: 'center' }); }
      }
      function showDetail(m) {
        current = m;
        const b = BUDGETS.map(([k, label]) => { const x = m.budgets[k] || {}; return [label, x.budget == null ? (x.spend == null ? '—' : 'No cap') : pounds(x.budget), x.spend == null ? '—' : pounds(x.spend), x.reason || '']; });
        const back = el('button', { type: 'button', class: 'rp-back', text: '← Back to all MPs' }); back.onclick = () => closeDetail();
        const x = el('button', { type: 'button', class: 'rp-close', 'aria-label': 'Close', title: 'Close (Esc)', text: '✕' }); x.onclick = () => closeDetail();
        const parts = [
          table('Pay received · ' + data.year, ['Heading', 'Amount'], [
            ['MP salary (basic salary actually paid in the year)', pence(m.pay.basic_salary)],
            ['Additional salary' + (m.pay.additional_salary_reason ? ' (' + m.pay.additional_salary_reason + ')' : ''), pence(m.pay.additional_salary)],
            ['London Area Living Payment' + (m.pay.lalp_period ? ' (' + m.pay.lalp_period + ')' : ''), pence(m.pay.lalp)],
            ['Resettlement / loss-of-office payment', pence(m.pay.resettlement)]]),
          table('Business costs paid by IPSA, by budget · total ' + pounds(businessTotal(m)), ['Budget', 'Available', 'Spent', 'Why this budget'], b)];
        const o = m.other || {};
        const extra = [];
        if (o.connected_party && o.connected_party.length) extra.push(['Employs a connected party (relative or partner)', o.connected_party.join(' · ')]);
        if (o.contingency_granted) extra.push(['Contingency funding granted', pence(o.contingency_granted)]);
        if (o.staff_reward_payments) extra.push(['Reward and recognition payments to staff', pence(o.staff_reward_payments)]);
        if (o.debts_written_off) extra.push(['Debts written off by IPSA', pence(o.debts_written_off)]);
        if (extra.length) parts.push(table('Other published details', ['Item', 'Value'], extra));
        const claimsBox = el('div');
        const p = place(m);
        // IPSA's Parliamentary ID is the UK Parliament Members API id, which serves the official portrait
        const photo = el('img', { class: 'rp-mp-photo', src: 'https://members-api.parliament.uk/api/Members/' + encodeURIComponent(m.id) + '/Thumbnail', alt: 'Official portrait of ' + m.name, width: '96', height: '96', loading: 'lazy' });
        photo.onerror = () => photo.remove();
        detail.replaceChildren(el('div', { class: 'rp-detail-bar' }, back, x),
          el('div', { class: 'rp-mp-head' }, photo, el('div', null, el('h3', { text: m.name }), el('p', { class: 'small', text: [seat(m), p ? p.areas.join(', ') + ' · ' + p.region : '', data.year].filter(Boolean).join(' · ') }),
            el('p', { class: 'small' }, ext('https://members.parliament.uk/member/' + m.id + '/contact', 'Parliament profile'), ' · photo: UK Parliament'))),
          ...parts, el('h4', { text: 'Everything claimed' + (m.claims ? ' · ' + m.claims.claims.toLocaleString('en-GB') + ' claims' : '') }), claimsBox);
        detail.hidden = false; split.classList.add('open'); document.body.classList.add('rp-split-open');
        try { history.replaceState(null, '', '#representatives-pay/mps/' + m.id); } catch (e) { /* ignore */ }
        render();
        claimList(m, claimsBox);
        detail.scrollTop = 0;
        const top = split.getBoundingClientRect().top;
        if (top < 0 || top > innerHeight * .6) split.scrollIntoView({ behavior: 'smooth', block: 'start' });
        detail.focus({ preventScroll: true });
      }
      document.addEventListener('keydown', e => { if (e.key === 'Escape' && current && !e.target.closest('.search-wrap')) closeDetail(); });
      const place = m => { const g = geo && geo.years[data.year] && geo.years[data.year][m.constituency]; return g ? { region: geo.regions[g[0]], areas: g[1].map(i => geo.areas[i]) } : null; };
      const seat = m => (m.constituency || '').replace(/\s+(BC|CC)$/, '');
      const geoMatch = m => {
        const p = place(m);
        if (regionSel.value && (!p || p.region !== regionSel.value)) return false;
        if (areaSel.value && (!p || !p.areas.includes(areaSel.value))) return false;
        return true;
      };
      const listed = () => data.mps.filter(m => personal(m) || businessTotal(m));
      function fillSelect(sel, all, counts, keep) {
        const names = Object.keys(counts).sort((a, b) => a.localeCompare(b));
        sel.replaceChildren(el('option', { value: '', text: all }), ...names.map(n => el('option', { value: n, text: n + ' (' + counts[n] + ')' })));
        sel.value = names.includes(keep) ? keep : '';
      }
      function buildGeo() {
        const ok = !!(geo && geo.years[data.year]);
        geoBox.forEach(b => { b.hidden = !ok; });
        geoNote.hidden = !ok;
        if (!ok) { regionSel.value = areaSel.value = ''; return; }
        const rc = {}, ac = {};
        for (const r of geo.regions) rc[r] = 0;
        for (const m of listed()) {
          const p = place(m); if (!p) continue;
          rc[p.region]++;
          if (!regionSel.value || p.region === regionSel.value) for (const a of p.areas) ac[a] = (ac[a] || 0) + 1;
        }
        for (const r of Object.keys(rc)) if (!rc[r]) delete rc[r];
        const keepR = regionSel.value, keepA = areaSel.value;
        regionSel.replaceChildren(el('option', { value: '', text: 'All' }), ...Object.keys(rc).map(n => el('option', { value: n, text: n + ' (' + rc[n] + ')' })));
        regionSel.value = rc[keepR] ? keepR : '';
        fillSelect(areaSel, 'All', ac, keepA);
        const src = geo.sources.find(x => x.boundaries === (+data.year.slice(0, 4) >= 2024 ? '2024' : '2010')) || geo.sources[0];
        geoNote.replaceChildren('Regions, counties and unitary authorities: ', ext(src.url, 'ONS ' + src.title), ', with English regions from the ONS local authority to region lookup. A constituency that crosses a boundary is listed under every county or unitary authority it covers.' + (+data.year.slice(0, 4) === 2024 ? ' 2024-25 spans the July 2024 election; constituencies are placed using the new boundaries where the name exists in both.' : ''));
        geoNote.hidden = false;
      }
      function render() {
        const [field, order] = sortSel.value.split(':'), f = fold(q.value), key = SORTS[field][1], dir = order === 'asc' ? 1 : -1;
        const all = listed();
        let rows = all.filter(m => geoMatch(m) && (!f || fold(m.name + ' ' + (m.constituency || '')).includes(f)));
        rows = rows.sort(key ? (a, b) => (key(a) - key(b)) * dir || a.name.localeCompare(b.name) : (a, b) => a.name.localeCompare(b.name) * dir);
        const t = data.totals;
        head.replaceChildren(el('p', { class: 'small', role: 'status', text: (rows.length === all.length ? '' : 'Showing ' + rows.length + ' of ' + all.length + ' MPs. ') + data.mps.length + ' MPs in ' + data.year + ' (including those who left or arrived during the year). Salaries paid: ' + pounds(t.basic_salary) + '; additional salaries: ' + pounds(t.additional_salary) + '; business costs: ' + pounds(BUDGETS.reduce((s, [k]) => s + (t['spend_' + k] || 0), 0)) + ', of which staffing ' + pounds(t.spend_staffing) + '.' }));
        const trs = rows.slice(0, 700).map(m => {
          const b = el('button', { type: 'button', class: 'linklike', text: m.name, 'data-mp': m.id, 'aria-controls': 'rp-mp-detail', 'aria-expanded': String(m === current) }); b.onclick = () => (m === current ? closeDetail() : showDetail(m));
          const p = place(m);
          if (current) return el('tr', m === current ? { class: 'hit' } : null, el('td', null, b, el('small', { class: 'muted', style: 'display:block', text: seat(m) })),
            el('td', { text: pounds(m.pay.basic_salary + (m.pay.additional_salary || 0)) }), el('td', { text: pounds(businessTotal(m)) }));
          return el('tr', null, el('td', null, b), el('td', null, seat(m), p ? el('small', { class: 'muted', style: 'display:block', text: p.areas.join(', ') + ' · ' + p.region }) : null), el('td', { text: pounds(m.pay.basic_salary) }),
            el('td', { text: m.pay.additional_salary ? pounds(m.pay.additional_salary) + ' (' + (m.pay.additional_salary_reason || '') + ')' : '—' }),
            el('td', { text: m.pay.lalp ? pounds(m.pay.lalp) : '—' }), el('td', { text: pounds(spend(m, 'accommodation')) }), el('td', { text: pounds(spend(m, 'travel')) }),
            el('td', { text: pounds(spend(m, 'office')) }), el('td', { text: pounds(spend(m, 'staffing')) }));
        });
        out.replaceChildren(rows.length ? (current ? table('MPs · ' + data.year, ['MP', 'Salary', 'Business costs'], trs)
          : table('MPs · ' + data.year + ' · select a name to see their pay and everything they claimed', ['MP', 'Constituency', 'Salary paid', 'Additional salary', 'London Area Living Payment', 'Accommodation', 'Travel', 'Office', 'Staffing'], trs)) : el('p', { text: 'No MPs match this search and filter.' }));
      }
      // ---- name suggestions as you type
      const openSugg = suggest(q, sugg, 'rp-mp-opt-', f => {
        if (!data) return [];
        const rank = m => { const n = rankText(m.name, f); return n < 9 ? n : rankText(seat(m), f) + 3; };
        return listed().filter(geoMatch).map(m => [rank(m), m]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name)).slice(0, 8)
          .map(([, m]) => { const p = place(m); return { title: m.name, sub: seat(m) + (p ? ' · ' + p.areas[0] : ''), pick: () => { q.value = m.name; render(); showDetail(m); } }; });
      }, () => 'No MP or constituency matches that' + (regionSel.value || areaSel.value ? ' in the selected area' : ''));
      function loadYear() {
        const was = current && current.id;
        out.replaceChildren(el('p', { text: 'Loading…' }));
        Promise.all([load(yearSel.value.replace(/^data\/representatives\//, '')), geoP]).then(([d, g]) => {
          data = d; geo = g; buildGeo();
          // keep the same MP open in the newly chosen year if they were an MP then; a #representatives-pay/mps/<id> link opens them
          const want = was || (/^#representatives-pay\/mps\/(\w+)/.exec(location.hash) || [])[1];
          const m = want && data.mps.find(x => x.id === want);
          if (m) showDetail(m); else closeDetail();
          render();
        }).catch(() => out.replaceChildren(el('p', { text: 'MP data is not available right now.' })));
      }
      const geoP = load('constituency-areas.json').catch(() => null);
      q.addEventListener('input', () => { if (data) { render(); openSugg(); } });
      sortSel.onchange = () => data && render();
      regionSel.onchange = () => { if (data) { buildGeo(); render(); } };
      areaSel.onchange = () => data && render();
      yearSel.onchange = loadYear;
      loadYear();
    }).catch(() => pane.replaceChildren(el('p', { text: 'MP pay data is not available right now.' })));
  }));

  // ---------------------------------------------------------------- councillors
  // one data load shared by the county and city tabs; kind is 'county' or 'city'
  let councilData = null;
  const loadCouncils = () => councilData || (councilData = Promise.all([load('councillors.json'), load('constituency-areas.json').catch(() => null)]));
  const councilTab = kind => pane => {
    const P = 'rp-' + kind + '-', city = kind === 'city';
    pane.append(el('p', { text: 'Loading councillors’ allowances…' }));
    loadCouncils().then(([d, geo]) => {
      const CAT = { basic: 'Basic allowance', special_responsibility: 'Special responsibility allowances', civic: 'Chair / civic allowances', travel: 'Travel', subsistence: 'Subsistence', carers: 'Carers’ and dependants’ allowances', ict: 'Phone, broadband and IT', co_opted: 'Co-opted members', deduction: 'Deductions', employer_costs: 'Employer’s National Insurance or pension (a cost to the council, not paid to the councillor)', other: 'Other headings' };
      // city councils are grouped by the (ceremonial) county they are in, named in council-sources.json
      const countyOf = c => c.county || c.area || 'Other';
      const countySel = el('select', { id: P + 'county' });
      const q = el('input', { id: P + 'query', type: 'search', placeholder: 'Council or councillor', autocomplete: 'off', role: 'combobox', 'aria-autocomplete': 'list', 'aria-expanded': 'false', 'aria-controls': P + 'suggestions' });
      const sugg = el('div', { id: P + 'suggestions', class: 'suggestions', role: 'listbox', 'aria-label': 'Matching councils and councillors' });
      const regionSel = el('select', { id: P + 'region' });
      const out = el('div'), people = el('div'), detail = el('div', { class: 'card', hidden: '' });
      // Region: the council's area in the ONS county/unitary list (via constituency-areas.json), else its nation.
      const areaRegion = {};
      if (geo) for (const y of Object.values(geo.years)) for (const [r, as] of Object.values(y)) for (const a of as) areaRegion[fold(geo.areas[a])] = geo.regions[r];
      const NATION = { wales: 'Wales', scotland: 'Scotland', 'northern ireland': 'Northern Ireland', 'northern-ireland': 'Northern Ireland' };
      for (const c of d.councils) {
        const base = fold(c.area || c.name.replace(/\s+(County|City|Borough|District)?\s*Council$/i, ''));
        const hit = Object.keys(areaRegion).find(a => a === base) || Object.keys(areaRegion).find(a => a.startsWith(base + ' '));
        c._region = hit ? areaRegion[hit] : NATION[(c.nation || '').toLowerCase()] || null;
      }
      const basicTop = c => { const v = c.councillors.map(x => Object.entries(x.amounts).find(([h]) => (c.headings.find(y => y.label === h) || {}).category === 'basic')).filter(Boolean).map(([, v]) => v); return v.length ? Math.max(...v) : null; };
      const tns = c => (c.totals_by_category.travel || 0) + (c.totals_by_category.subsistence || 0);
      const SORTS = { total: ['total paid', c => c.total || 0], basic: ['basic allowance', c => basicTop(c) || 0], sra: ['special responsibility allowances', c => c.totals_by_category.special_responsibility || 0], travel: ['travel and subsistence', tns], count: ['number of councillors', c => c.councillors.length] };
      const sortSel = el('select', { id: P + 'sort' }, el('option', { value: 'name:asc', text: 'Name A to Z' }), el('option', { value: 'name:desc', text: 'Name Z to A' }),
        ...Object.entries(SORTS).flatMap(([k, [t]]) => [el('option', { value: k + ':desc', text: (k === 'count' ? 'Most ' : 'Highest ') + t }), el('option', { value: k + ':asc', text: (k === 'count' ? 'Fewest ' : 'Lowest ') + t })]));
      const mine = d.councils.filter(c => c.type === kind);
      const regions = [...new Set(mine.map(c => c._region).filter(Boolean))].sort((a, b) => ((geo && geo.regions.indexOf(a)) - (geo && geo.regions.indexOf(b))) || a.localeCompare(b));
      regionSel.append(el('option', { value: '', text: 'All' }), ...regions.map(r => el('option', { value: r, text: r + ' (' + mine.filter(c => c._region === r).length + ')' })));
      const counties = [...new Set(mine.map(countyOf))].sort((a, b) => a.localeCompare(b));
      countySel.append(el('option', { value: '', text: 'All' }), ...counties.map(n => el('option', { value: n, text: n + ' (' + mine.filter(c => countyOf(c) === n).length + ')' })));
      const inScope = c => c.type === kind && (!regionSel.value || c._region === regionSel.value) && (!city || !countySel.value || countyOf(c) === countySel.value);
      function showCouncil(c, person) {
        const heads = c.headings.map(h => h.label);
        let mark = null;
        const rows = c.councillors.map(x => {
          const tr = el('tr', x === person ? { class: 'hit' } : null, el('td', { text: x.name }), ...heads.map(h => el('td', { text: x.amounts[h] == null ? '' : pence(x.amounts[h]) })));
          if (x === person) mark = tr;
          return tr;
        });
        const cats = Object.entries(c.totals_by_category).map(([k, v]) => [CAT[k] || k, pounds(v)]);
        const close = el('button', { type: 'button', text: 'Close' }); close.onclick = () => { detail.hidden = true; };
        detail.replaceChildren(el('h3', { text: c.name + ' · ' + (c.year || '') }),
          el('p', { class: 'small', text: c.councillors.length + ' councillors (including anyone who served part of the year). Total paid: ' + pounds(c.total) + (c.total_check && c.total_check.column ? '. Every row was checked against the council’s own total column.' : '.') }),
          table('Paid, by heading', ['Heading', 'Total'], cats),
          table('Each councillor, under the council’s own headings', ['Councillor', ...heads], rows),
          el('p', { class: 'small' }, 'Source: ', ext(c.source, c.name + ' statement of allowances paid ' + (c.year || '')), ' (', ext(c.landing, 'council page'), ')'), close);
        detail.hidden = false;
        (mark || detail).scrollIntoView({ behavior: 'smooth', block: mark ? 'center' : 'nearest' });
      }
      function render() {
        const [field, order] = sortSel.value.split(':'), dir = order === 'asc' ? 1 : -1, f = fold(q.value);
        const scoped = d.councils.filter(inScope);
        const named = c => !f || fold(c.name).includes(f);
        const who = f ? scoped.flatMap(c => c.councillors.filter(x => fold(x.name).includes(f)).map(x => [c, x])) : [];
        const list = scoped.filter(c => named(c) || who.some(([k]) => k === c));
        const key = SORTS[field] && SORTS[field][1];
        list.sort(key ? (a, b) => (key(a) - key(b)) * dir || a.name.localeCompare(b.name) : (a, b) => a.name.localeCompare(b.name) * dir);
        if (city) {  // grouped by county: a county goes where its first council falls in the chosen order (names: A to Z by county)
          const first = {};
          list.forEach((c, i) => { if (!(countyOf(c) in first)) first[countyOf(c)] = i; });
          const gkey = field === 'name' ? (a, b) => countyOf(a).localeCompare(countyOf(b)) * dir : (a, b) => first[countyOf(a)] - first[countyOf(b)];
          list.sort(gkey);  // stable: keeps the chosen order inside each county
        }
        const trs = [];
        let group = null;
        for (const c of list) {
          if (city && countyOf(c) !== group) {
            group = countyOf(c);
            const n = list.filter(x => countyOf(x) === group).length;
            trs.push(el('tr', { class: 'group' }, el('th', { colspan: '7', scope: 'colgroup', text: group + (n > 1 ? ' · ' + n + ' city councils' : '') })));
          }
          trs.push(row(c));
        }
        function row(c) {
          const b = el('button', { type: 'button', class: 'linklike', text: c.name }); b.onclick = () => showCouncil(c);
          const top = basicTop(c);
          return el('tr', null, el('td', null, b, c._region ? el('small', { class: 'muted', style: 'display:block', text: c._region }) : null), el('td', { text: c.year || '', style: 'white-space:nowrap' }), el('td', { text: String(c.councillors.length) }), el('td', { text: top == null ? '—' : pounds(top) }),
            el('td', { text: pounds(c.totals_by_category.special_responsibility || 0) }), el('td', { text: pounds(tns(c)) }), el('td', { text: pounds(c.total) }));
        }
        out.replaceChildren(list.length ? table((city ? 'City councils, by county' : 'County councils') + ' · select one to see every councillor', ['Council', 'Year', 'Councillors', 'Basic allowance for a full year', 'Special responsibility allowances', 'Travel and subsistence', 'Total paid'], trs) : el('p', { text: 'No council or councillor matches this search and filter.' }));
        if (!who.length) { people.replaceChildren(); return; }
        who.sort(field === 'name' ? (a, b) => a[1].name.localeCompare(b[1].name) * dir : (a, b) => ((a[1].total || 0) - (b[1].total || 0)) * dir || a[1].name.localeCompare(b[1].name));
        people.replaceChildren(table('Councillors matching “' + q.value.trim() + '”' + (who.length > 200 ? ' · first 200 of ' + who.length : ''), ['Councillor', 'Council', 'Total paid'], who.slice(0, 200).map(([c, x]) => {
          const b = el('button', { type: 'button', class: 'linklike', text: x.name }); b.onclick = () => showCouncil(c, x);
          return el('tr', null, el('td', null, b), el('td', { text: c.name }), el('td', { text: x.total == null ? '—' : pence(x.total) }));
        })));
      }
      const openSugg = suggest(q, sugg, P + 'opt-', f => {
        const scoped = d.councils.filter(inScope);
        const cs = scoped.map(c => [rankText(c.name, f), { title: c.name, sub: [city ? 'City council · ' + countyOf(c) : 'County council', c._region].filter(Boolean).join(' · '), pick: () => { q.value = c.name; render(); showCouncil(c); } }]);
        const ps = scoped.flatMap(c => c.councillors.map(x => [rankText(x.name, f) + 3, { title: x.name, sub: 'Councillor · ' + c.name, pick: () => { q.value = x.name; render(); showCouncil(c, x); } }]));
        return cs.concat(ps).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1].title.localeCompare(b[1].title)).slice(0, 8).map(x => x[1]);
      }, () => 'No council or councillor matches that' + (regionSel.value || countySel.value ? ' with these filters' : ''));
      q.addEventListener('input', () => { render(); openSugg(); });
      countySel.onchange = render; regionSel.onchange = render; sortSel.onchange = render;
      const fw = (d.frameworks || []).map(f => el('div', null, el('h4', { text: f.title }), el('p', { class: 'result', text: pounds(f.basic) }), el('p', { class: 'small', text: f.note + ' ' }, ext(f.source, f.publisher))));
      // how many councils of this kind an entry stands for: 'kinds' on grouped entries, 'type' on single ones
      const share = g => g.kinds ? (g.kinds[kind] || 0) : g.type ? (g.type === kind ? 1 : 0) : (/city/i.test(g.name) === city ? (g.count || 1) : 0);
      const notCovered = (d.not_covered || []).filter(share);
      const missing = notCovered.reduce((n, g) => n + share(g), 0);
      const gaps = notCovered.length ? el('details', { id: P + 'gaps' }, el('summary', { text: 'The ' + missing + ' ' + kind + ' councils not covered yet, and why' }), el('ul', null, ...notCovered.map(g => el('li', null, g.name + ': ' + g.reason + ' ', g.source ? ext(g.source, 'council page') : '')))) : '';
      const why = el('button', { type: 'button', class: 'linklike', text: 'See which and why' });
      why.onclick = () => { if (gaps) { gaps.open = true; gaps.scrollIntoView({ behavior: 'smooth', block: 'start' }); } };
      const coverage = el('p', { class: 'small', role: 'note' }, 'Covers ' + mine.length + ' ' + kind + ' councils so far. ' + (missing ? missing + ' more are not covered yet, mostly because their websites block automated downloads or publish no per-councillor statement. ' : ''), missing ? why : null);
      pane.replaceChildren(
        el('p', { text: 'Councillors are not salaried employees. They receive allowances under their council’s members’ allowances scheme: a basic allowance paid to every councillor, special responsibility allowances for roles such as leader, cabinet member or committee chair, and travel, subsistence and carers’ expenses. In England each council sets its own amounts after advice from an independent remuneration panel, and must publish what each councillor was paid under each heading.' }),
        fw.length ? el('div', { class: 'grid' }, ...fw) : '',
        el('div', { class: 'filters' }, el('div', null, el('label', { for: P + 'query', text: 'Search' }), el('div', { class: 'search-wrap' }, q, sugg)),
          regions.length ? el('div', null, el('label', { for: P + 'region', text: 'Region or nation' }), regionSel) : null,
          city ? el('div', null, el('label', { for: P + 'county', text: 'County' }), countySel) : null, el('div', null, el('label', { for: P + 'sort', text: 'Sort by' }), sortSel)),
        coverage, detail, out, people, gaps,
        el('p', { class: 'small', text: d.legal_basis || '' }), geo ? el('p', { class: 'small', text: 'Regions: ONS local authority and region lookups, the same source as the MP list.' + (city ? ' Counties are the ceremonial counties each city lies in.' : '') }) : null);
      render();
    }).catch(() => pane.replaceChildren(el('p', { text: 'Councillor data is not available right now.' })));
  };
  box.append(addTab('counties', 'County councillors', councilTab('county')));
  box.append(addTab('cities', 'City councillors', councilTab('city')));


  let start = location.hash.startsWith('#representatives-pay/') ? location.hash.split('/')[1] : 'mps';
  if (start === 'councillors') start = 'counties';  // links from before the county and city tabs were split
  (panes[start] || panes.mps).btn.click();
})();
