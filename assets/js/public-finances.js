// ONS public sector finances: headline series, monthly, financial-year and calendar-year summaries.
function money(x){return new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:2}).format(x)}
async function loadONS(){
 const status=document.getElementById('ons-status'), panel=document.getElementById('ons-data');
 const cards=document.getElementById('ons-receipts'), chart=document.getElementById('ons-chart');
 panel.replaceChildren();cards.replaceChildren();chart.replaceChildren();
 try {
  const response=await fetch('./data/ons-public-finances.json',{cache:'no-store'});
  if(!response.ok)throw new Error('Dataset not yet published');
  const data=await response.json();
  if(!data.series||typeof data.series!=='object'||!data.retrieved_at)throw new Error('Invalid dataset');
  const stamp=new Date(data.retrieved_at);
  if(Number.isNaN(stamp.getTime()))throw new Error('Invalid retrieval date');
  const statuses=data.refresh_status||{};
  let count=0;
  function freshness(item,code){
   const raw=item.retrieved_at||data.retrieved_at;
   const date=new Date(raw);
   const age=Number.isNaN(date.getTime())?null:Math.max(0,Math.floor((Date.now()-date.getTime())/86400000));
   return ' · retrieved '+(age===null?'unknown':date.toLocaleDateString('en-GB'))+
     (age!==null&&age>35?' · STALE ('+age+' days)':'')+
     (statuses[code]==='retained'?' · previous snapshot':'');
  }
  function valid(code){
   const item=data.series[code];
   if(!item||!Array.isArray(item.observations)||item.observations.length<12||!item.source||!item.label)return null;
   if(!item.observations.every(o=>o&&typeof o.period==='string'&&typeof o.value==='number'&&Number.isFinite(o.value)))return null;
   return item;
  }
  const debt=valid('hf6x');
  if(debt){
   count++;
   const rows=debt.observations,latest=rows[rows.length-1];
   const title=document.createElement('p');title.textContent=debt.label+' ('+debt.unit+')';
   const value=document.createElement('p');value.className='result';value.textContent=latest.value.toLocaleString('en-GB')+'% · '+latest.period;
   const link=document.createElement('a');link.href=debt.source;link.textContent='Original ONS debt series';link.target='_blank';link.rel='noopener noreferrer';
   const detail=document.createElement('p');detail.className='small';detail.textContent=freshness(debt,'hf6x');panel.append(title,value,detail,link);
   const recent=rows.slice(-60), w=720,h=210,pad=30,values=recent.map(x=>x.value);
   const min=Math.floor(Math.min(...values)/10)*10,max=Math.ceil(Math.max(...values)/10)*10,span=Math.max(1,max-min);
   const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
   svg.setAttribute('viewBox','0 0 '+w+' '+h);svg.setAttribute('width','100%');
   const poly=document.createElementNS(ns,'polyline');poly.setAttribute('fill','none');poly.setAttribute('stroke','#7ac5ff');poly.setAttribute('stroke-width','3');
   poly.setAttribute('points',recent.map((o,i)=>(pad+i*(w-2*pad)/Math.max(1,recent.length-1))+','+(h-pad-(o.value-min)*(h-2*pad)/span)).join(' '));
   svg.appendChild(poly);chart.appendChild(svg);
   const note=document.createElement('p');note.className='small';note.textContent='Last '+recent.length+' months · '+recent[0].period+'–'+latest.period+' · '+min+'–'+max+'% GDP';chart.appendChild(note);
  }
  for(const code of ['anbv','anlp']){
   const item=valid(code);if(!item)continue;
   count++;const last=item.observations[item.observations.length-1],card=document.createElement('div');card.className='card';
   const title=document.createElement('h3');title.textContent=item.label;
   const amount=document.createElement('p');amount.className='result';amount.textContent='£'+(last.value/1000).toLocaleString('en-GB',{maximumFractionDigits:2})+'bn';
   const period=document.createElement('p');period.textContent=last.period+' · monthly, nominal'+freshness(item,code);
   const link=document.createElement('a');link.href=item.source;link.textContent='Original ONS series';link.target='_blank';link.rel='noopener noreferrer';
   card.append(title,amount,period,link);cards.appendChild(card);
  }
  if(!count)throw new Error('No validated series');
  status.textContent='ONS public finances · '+count+' verified series available · last refresh attempted '+stamp.toLocaleDateString('en-GB')+'. Individual retrieval dates shown below.';
 }catch(e){
  status.textContent='No validated ONS dataset is published yet. Check the GitHub Actions data refresh.';
  panel.replaceChildren();cards.replaceChildren();chart.replaceChildren();
 }
}loadONS();
async function loadONSAnnual(){
 const select=document.getElementById('ons-annual-year'),results=document.getElementById('ons-annual-results');
 try{
  const response=await fetch('./data/ons-calendar-year-summary.json',{cache:'no-store'});if(!response.ok)throw Error('unavailable');
  const data=await response.json();const series=data.series;const years=[...new Set(Object.values(series).flatMap(s=>s.annual.map(p=>p.year)))].sort().reverse();
  for(const year of years){const option=document.createElement('option');option.value=year;option.textContent=year;select.appendChild(option)}
  const money=n=>new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:0}).format(n);
  function render(){const year=select.value;results.replaceChildren();for(const code of ['anbv','anlp','hf6x']){const group=series[code];const p=group.annual.find(x=>x.year===year);if(!p)continue;const card=document.createElement('article');card.className='project';const h=document.createElement('h3');h.textContent=group.label;const value=document.createElement('p');value.textContent=(code==='hf6x'?p.value.toFixed(1)+'% of GDP':money(p.value))+' · '+(p.complete?'12 months, full calendar year':p.months+' months, partial year')+' · through '+p.last_period;const source=document.createElement('a');source.href=group.source;source.target='_blank';source.rel='noopener noreferrer';source.textContent='ONS original data';card.append(h,value,source);results.appendChild(card)}}
  select.addEventListener('change',render);render();
 }catch(e){results.textContent='Annual ONS summaries unavailable.'}
}loadONSAnnual();async function loadONSFiscal(){
 const select=document.getElementById('ons-fiscal-year'),results=document.getElementById('ons-fiscal-results');
 try{
  const response=await fetch('./data/ons-financial-year-summary.json',{cache:'no-store'});if(!response.ok)throw Error('unavailable');
  const data=await response.json();const series=data.series;const years=[...new Set(Object.values(series).flatMap(s=>s.years.map(p=>p.financial_year)))].sort().reverse();
  for(const year of years){const option=document.createElement('option');option.value=year;option.textContent=year;select.appendChild(option)}
  const money=n=>new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:0}).format(n);
  function render(){const year=select.value;results.replaceChildren();for(const code of ['anbv','anlp','hf6x']){const group=series[code];const p=group.years.find(x=>x.financial_year===year);if(!p)continue;const card=document.createElement('article');card.className='project';const h=document.createElement('h3');h.textContent=group.label;const value=document.createElement('p');value.textContent=(code==='hf6x'?p.value.toFixed(1)+'% of GDP':money(p.value))+' · '+(p.complete?'complete 12-month financial year':p.months+' months, incomplete financial year')+' · '+p.period_start+' to '+p.period_end;const source=document.createElement('a');source.href=group.source;source.target='_blank';source.rel='noopener noreferrer';source.textContent='ONS source';card.append(h,value,source);results.appendChild(card)}}
  select.addEventListener('change',render);render();
 }catch(e){results.textContent='Financial-year ONS summaries unavailable.'}
}loadONSFiscal();async function loadONSMonthlyComparisons(){
 const select=document.getElementById('ons-monthly-select'),results=document.getElementById('ons-monthly-results');
 try{
  const response=await fetch('./data/ons-monthly-comparisons.json',{cache:'no-store'});if(!response.ok)throw Error('unavailable');
  const data=await response.json();if(!Array.isArray(data.months))throw Error('invalid');
  const months=data.months.slice().reverse();for(const p of months){const o=document.createElement('option');o.value=p.period;o.textContent=p.period;select.appendChild(o)}
  const money=n=>new Intl.NumberFormat('en-GB',{style:'currency',currency:'GBP',maximumFractionDigits:0}).format(n);
  function render(){results.replaceChildren();const p=months.find(x=>x.period===select.value);if(!p)return;for(const [code,label] of [['anbv','Central government current receipts'],['anlp','Central government current expenditure'],['hf6x','Public sector net debt / GDP']]){if(typeof p[code]!=='number')continue;const card=document.createElement('article');card.className='project';const h=document.createElement('h3');h.textContent=label;const value=document.createElement('p');value.textContent=code==='hf6x'?p[code].toFixed(1)+'% of GDP':money(p[code+'_gbp']);card.append(h,value);if(typeof p[code+'_yoy_change']==='number'){const change=document.createElement('p');change.textContent='Change vs same month previous year: '+(code==='hf6x'?p[code+'_yoy_change'].toFixed(2)+' percentage points':money(p[code+'_yoy_change'])+(typeof p[code+'_yoy_percent']==='number'?' ('+p[code+'_yoy_percent'].toFixed(2)+'%)':''));card.appendChild(change)}results.appendChild(card)}}
  select.addEventListener('change',render);render();
 }catch(e){results.textContent='Monthly comparison data unavailable.'}
}loadONSMonthlyComparisons();
