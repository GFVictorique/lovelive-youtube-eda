'use strict';
const SERIES = {
  "μ's": /[μµ]'?s|μ’s|Printemps|BiBi|lily white/i,
  'Aqours': /Aqours|サンシャイン|Guilty Kiss|AZALEA|CYaRon/i,
  '虹ヶ咲': /虹ヶ咲|Nijigasaki|A・ZU・NA|DiverDiva|QU4RTZ|R3BIRTH/i,
  'Liella!': /Liella|スーパースター|CatChu|KALEIDOSCOPE|5yncri5e/i,
  '蓮ノ空': /蓮ノ空|Hasunosora|スリーズブーケ|DOLLCHESTRA|みらくらぱーく|Edel Note/i,
  'イキヅライブ': /イキヅライブ|いきづらい部|IKIZULIVE/i,
};
const CONTENT = {
  'MV／Music Video': /\bMV\b|Music Video|3DMV|アニメーションMV|リリックビデオ/i,
  'PV／予告／告知': /\bPV\b|予告|告知|特報|ティザー/i,
  '試聴': /試聴/i,
  'ラジオ': /ラジオ|Radio|放課後/i,
  'ライブ映像': /LIVE映像|ライブ映像|Live Movie|ライブダイジェスト/i,
  'CM': /\bCM\b|ＣＭ/i,
  'ダンス／振付': /ダンス|Dance|振付|踊ってみた/i,
  'ゲーム': /スクフェス|スクスタ|リンクラ|Link！Like|ゲーム/i,
};
const $ = id => document.getElementById(id);
const fmt = (x, d=0) => x==null || !isFinite(x) ? '—' : Number(x).toLocaleString('zh-TW',{maximumFractionDigits:d,minimumFractionDigits:d});
const esc = s => String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const median = a => { const v=a.filter(x=>isFinite(x)).sort((x,y)=>x-y); if(!v.length)return NaN; const m=v.length>>1; return v.length%2?v[m]:(v[m-1]+v[m])/2; };
const sum = a => a.reduce((s,x)=>s+(isFinite(x)?x:0),0);

let ALL=[], EDA=null, FILTERED=[];

function parseCSV(text){
  const rows=[]; let row=[],cur='',q=false;
  for(let i=0;i<text.length;i++){const c=text[i],n=text[i+1];
    if(q){ if(c==='"'&&n==='"'){cur+='"';i++;} else if(c==='"')q=false; else cur+=c; }
    else if(c==='"')q=true;
    else if(c===','){row.push(cur);cur='';}
    else if(c==='\n'){row.push(cur);rows.push(row);row=[];cur='';}
    else if(c!=='\r')cur+=c;
  }
  if(cur||row.length){row.push(cur);rows.push(row);}
  const head=rows.shift();
  return rows.filter(r=>r.length>1).map(r=>Object.fromEntries(head.map((h,i)=>[h,r[i]??''])));
}

function enrich(rows){
  const maxDate=Math.max(...rows.map(r=>Date.parse(r.publish_date)||0));
  return rows.map(r=>{
    const views=+r.views, likes=+r.likes, comments=+r.comments, dur=+r.duration_sec;
    const age=Math.max(1,Math.round((maxDate-Date.parse(r.publish_date))/864e5));
    return {...r,duration_sec:dur,views,likes,comments,age_days:age,
      views_per_day:views/age,
      like_rate_pct:views>0?likes/views*100:NaN,
      comment_rate_pct:views>0?comments/views*100:NaN,
      year:+String(r.publish_date).slice(0,4), month:String(r.publish_date).slice(0,7),
      title_len:(r.title||'').length};
  });
}

function barChart(el,data,{label='label',value='value',color='#e91e63'}={}){
  if(!data.length){el.innerHTML='<p class="note">無資料</p>';return;}
  const W=720,H=280,P={l:56,r:12,t:14,b:42},max=Math.max(...data.map(d=>d[value]))||1;
  const bw=(W-P.l-P.r)/data.length;
  const bars=data.map((d,i)=>{const h=(H-P.t-P.b)*d[value]/max,x=P.l+i*bw,y=H-P.b-h;
    return `<rect class="bar" x="${x+1}" y="${y}" width="${Math.max(1,bw-2)}" height="${h}" fill="${color}"><title>${esc(d[label])}: ${fmt(d[value],1)}</title></rect>`;}).join('');
  const step=Math.ceil(data.length/12);
  const ticks=data.filter((_,i)=>i%step===0).map(d=>{const i=data.indexOf(d);
    return `<text class="tick" x="${P.l+i*bw+bw/2}" y="${H-18}" text-anchor="middle">${esc(d[label])}</text>`;}).join('');
  el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img"><line class="axis" x1="${P.l}" y1="${H-P.b}" x2="${W-P.r}" y2="${H-P.b}"/>
    <text class="tick" x="4" y="${P.t+8}">${fmt(max)}</text>${bars}${ticks}</svg>`;
}

function scatter(el,rows){
  const pts=rows.filter(r=>r.duration_sec>0&&r.views>0);
  if(!pts.length){el.innerHTML='<p class="note">無資料</p>';return;}
  const W=720,H=300,P={l:64,r:14,t:14,b:44};
  const xs=pts.map(r=>Math.log10(r.duration_sec)),ys=pts.map(r=>Math.log10(r.views));
  const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  const X=v=>P.l+(v-x0)/(x1-x0||1)*(W-P.l-P.r), Y=v=>H-P.b-(v-y0)/(y1-y0||1)*(H-P.t-P.b);
  el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img">
    <line class="axis" x1="${P.l}" y1="${H-P.b}" x2="${W-P.r}" y2="${H-P.b}"/>
    <line class="axis" x1="${P.l}" y1="${P.t}" x2="${P.l}" y2="${H-P.b}"/>
    <text class="tick" x="${P.l}" y="${H-16}">時長 log10(秒) ${x0.toFixed(1)}–${x1.toFixed(1)}</text>
    <text class="tick" x="4" y="${P.t+8}">觀看 10^${y1.toFixed(1)}</text>
    ${pts.map(r=>`<circle cx="${X(Math.log10(r.duration_sec)).toFixed(1)}" cy="${Y(Math.log10(r.views)).toFixed(1)}" r="2.4" fill="#e91e63" opacity=".45"><title>${esc(r.title)}｜${fmt(r.views)} 觀看｜${fmt(r.duration_sec)} 秒</title></circle>`).join('')}
  </svg>`;
}

function table(el,heads,rows){
  el.innerHTML=`<div class="tablewrap"><table><thead><tr>${heads.map(h=>`<th class="${h.num?'num':''}">${esc(h.label)}</th>`).join('')}</tr></thead>
  <tbody>${rows.map(r=>`<tr>${heads.map(h=>`<td class="${h.num?'num':''}">${h.html?h.html(r):esc(r[h.key])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}

function groupStats(rows,rules){
  return Object.entries(rules).map(([name,re])=>{
    const g=rows.filter(r=>re.test(r.title||''));
    return {group:name,count:g.length,total_views:sum(g.map(r=>r.views)),
      median_views:median(g.map(r=>r.views)),median_vpd:median(g.map(r=>r.views_per_day)),
      median_like:median(g.map(r=>r.like_rate_pct)),median_dur:median(g.map(r=>r.duration_sec))};
  }).sort((a,b)=>b.count-a.count);
}
const groupHeads=[
  {key:'group',label:'群組'},{key:'count',label:'支數',num:1,html:r=>fmt(r.count)},
  {key:'median_views',label:'中位觀看',num:1,html:r=>fmt(r.median_views)},
  {key:'median_vpd',label:'中位觀看/天',num:1,html:r=>fmt(r.median_vpd,1)},
  {key:'median_like',label:'中位按讚率%',num:1,html:r=>fmt(r.median_like,2)},
  {key:'median_dur',label:'中位時長(秒)',num:1,html:r=>fmt(r.median_dur)}];

function ranks(a){const s=[...a].sort((x,y)=>x-y);const m=new Map();s.forEach((v,i)=>{if(!m.has(v))m.set(v,i+1);});
  // average ranks for ties
  const counts={};s.forEach(v=>counts[v]=(counts[v]||0)+1);
  return a.map(v=>m.get(v)+(counts[v]-1)/2);}
function spearman(rows,a,b){
  const p=rows.filter(r=>isFinite(r[a])&&isFinite(r[b]));if(p.length<3)return NaN;
  const x=ranks(p.map(r=>r[a])),y=ranks(p.map(r=>r[b]));
  const mx=sum(x)/x.length,my=sum(y)/y.length;
  const num=sum(x.map((v,i)=>(v-mx)*(y[i]-my)));
  const den=Math.sqrt(sum(x.map(v=>(v-mx)**2))*sum(y.map(v=>(v-my)**2)));
  return den?num/den:NaN;
}

function applyFilters(){
  const q=$('q').value.trim().toLowerCase(), s=$('series').value, c=$('content').value;
  const y0=+$('yearFrom').value,y1=+$('yearTo').value,minV=+$('minViews').value||0,maxD=(+$('maxDur').value||9999)*60;
  FILTERED=ALL.filter(r=>
    (!q||(r.title||'').toLowerCase().includes(q)) &&
    (!s||SERIES[s].test(r.title||'')) && (!c||CONTENT[c].test(r.title||'')) &&
    r.year>=y0&&r.year<=y1&&r.views>=minV&&r.duration_sec<=maxD);
  render();
}

function render(){
  const rows=FILTERED;
  const kpis=[
    ['影片數',fmt(rows.length),`全體 ${fmt(ALL.length)} 支`],
    ['總觀看',fmt(sum(rows.map(r=>r.views))),'累計值'],
    ['中位觀看',fmt(median(rows.map(r=>r.views))),'右偏分布看中位數'],
    ['中位觀看/天',fmt(median(rows.map(r=>r.views_per_day)),1),'粗略年齡校正'],
    ['中位按讚率',fmt(median(rows.map(r=>r.like_rate_pct)),2)+'%','likes/views'],
    ['中位時長',fmt(median(rows.map(r=>r.duration_sec))/60,1)+' 分','duration'],
  ];
  $('kpis').innerHTML=kpis.map(([t,v,s])=>`<div class="kpi"><span>${t}</span><b>${v}</b><span>${s}</span></div>`).join('');

  // monthly
  const byMonth={};rows.forEach(r=>byMonth[r.month]=(byMonth[r.month]||0)+1);
  barChart($('monthlyChart'),Object.entries(byMonth).sort().map(([label,value])=>({label,value})));
  // yearly
  const years=[...new Set(rows.map(r=>r.year))].sort();
  const yearly=years.map(y=>{const g=rows.filter(r=>r.year===y);return{year:y,count:g.length,
    total_views:sum(g.map(r=>r.views)),median_views:median(g.map(r=>r.views)),
    median_vpd:median(g.map(r=>r.views_per_day)),median_like:median(g.map(r=>r.like_rate_pct))};});
  barChart($('yearlyChart'),yearly.map(d=>({label:String(d.year),value:d.median_vpd})),{color:'#7b1fa2'});
  table($('yearlyTable'),[
    {key:'year',label:'年'},{key:'count',label:'支數',num:1,html:r=>fmt(r.count)},
    {key:'median_views',label:'中位觀看',num:1,html:r=>fmt(r.median_views)},
    {key:'median_vpd',label:'中位觀看/天',num:1,html:r=>fmt(r.median_vpd,1)},
    {key:'median_like',label:'中位按讚率%',num:1,html:r=>fmt(r.median_like,2)}],yearly);

  // histogram log10 views
  const logs=rows.filter(r=>r.views>0).map(r=>Math.log10(r.views));
  if(logs.length){const lo=Math.floor(Math.min(...logs)),hi=Math.ceil(Math.max(...logs)),bins=[];
    for(let b=lo;b<hi;b+=0.25)bins.push({label:'10^'+b.toFixed(2),value:logs.filter(v=>v>=b&&v<b+0.25).length});
    barChart($('histChart'),bins,{color:'#ff7aa8'});}
  scatter($('scatterChart'),rows);

  const binDefs=[[0,60,'≤1分'],[60,120,'1–2分'],[120,180,'2–3分'],[180,300,'3–5分'],[300,600,'5–10分'],[600,1200,'10–20分'],[1200,1800,'20–30分'],[1800,3600,'30–60分'],[3600,Infinity,'>60分']];
  const bins=binDefs.map(([a,b,label])=>{const g=rows.filter(r=>r.duration_sec>a&&r.duration_sec<=b||(a===0&&r.duration_sec<=b));
    return{bin:label,count:g.length,share:rows.length?g.length/rows.length*100:0,
      median_views:median(g.map(r=>r.views)),median_vpd:median(g.map(r=>r.views_per_day)),
      median_like:median(g.map(r=>r.like_rate_pct))};});
  table($('durationTable'),[
    {key:'bin',label:'區間'},{key:'count',label:'支數',num:1,html:r=>fmt(r.count)},
    {key:'share',label:'占比%',num:1,html:r=>fmt(r.share,1)},
    {key:'median_views',label:'中位觀看',num:1,html:r=>fmt(r.median_views)},
    {key:'median_vpd',label:'中位觀看/天',num:1,html:r=>fmt(r.median_vpd,1)},
    {key:'median_like',label:'中位按讚率%',num:1,html:r=>fmt(r.median_like,2)}],bins);

  const pairs=[['views','likes','觀看 × 按讚'],['views','comments','觀看 × 留言'],['likes','comments','按讚 × 留言'],
    ['duration_sec','views','時長 × 觀看'],['duration_sec','views_per_day','時長 × 觀看/天'],
    ['age_days','views','年齡 × 觀看'],['title_len','views','標題長度 × 觀看']];
  table($('corrTable'),[{key:'pair',label:'配對'},{key:'rho',label:'Spearman ρ',num:1,html:r=>fmt(r.rho,3)}],
    pairs.map(([a,b,pair])=>({pair,rho:spearman(rows,a,b)})));

  table($('seriesTable'),groupHeads,groupStats(rows,SERIES));
  table($('contentTable'),groupHeads,groupStats(rows,CONTENT));

  const metric=$('rankMetric').value;
  const top=[...rows].filter(r=>isFinite(r[metric])).sort((a,b)=>b[metric]-a[metric]).slice(0,20);
  const videoHeads=[
    {key:'title',label:'標題',html:r=>`<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a>`},
    {key:'publish_date',label:'發布日期'},
    {key:'duration_sec',label:'時長(秒)',num:1,html:r=>fmt(r.duration_sec)},
    {key:'views',label:'觀看',num:1,html:r=>fmt(r.views)},
    {key:'likes',label:'按讚',num:1,html:r=>fmt(r.likes)},
    {key:'comments',label:'留言',num:1,html:r=>fmt(r.comments)},
    {key:'views_per_day',label:'觀看/天',num:1,html:r=>fmt(r.views_per_day,1)},
    {key:'like_rate_pct',label:'按讚率%',num:1,html:r=>fmt(r.like_rate_pct,2)}];
  table($('rankTable'),videoHeads,top);
  table($('dataTable'),videoHeads,[...rows].sort((a,b)=>String(b.publish_date).localeCompare(String(a.publish_date))).slice(0,100));
}

function renderInsights(){
  if(!EDA)return;
  const d=EDA.descriptive,c=EDA.concentration,q=EDA.quality;
  const cards=[
    ['資料規模',`${fmt(q.rows)} 支影片，${q.date_min} ～ ${q.date_max}；留空欄位 ${fmt(EDA.quality.blank_cells??0)}，重複 ID ${q.duplicate_video_ids}。`],
    ['高度右偏',`觀看中位數 ${fmt(d.views.median)}，平均 ${fmt(d.views.mean)}，P95 ${fmt(d.views.p95)}，最大 ${fmt(d.views.max)}。`],
    ['集中度',`Top 10 支占總觀看 ${fmt(c.top_10_share_pct,2)}%，Top 100 支占 ${fmt(c.top_100_share_pct,2)}%，前 10% 影片占 ${fmt(c.top_10pct_share_pct,2)}%。`],
    ['互動率',`中位按讚率 ${fmt(d.like_rate_pct.median,2)}%，中位留言率 ${fmt(d.comment_rate_pct.median,3)}%。`],
    ['時長',`中位時長 ${fmt(d.duration_sec.median)} 秒（${fmt(d.duration_sec.median/60,1)} 分），P95 ${fmt(d.duration_sec.p95/60,1)} 分。`],
    ['解讀提醒','總觀看受累計時間影響；跨年份與跨類型比較請同時看觀看/天與中位數，相關不代表因果。'],
  ];
  $('insights').innerHTML=cards.map(([t,v])=>`<div class="insight"><b>${esc(t)}</b><p>${esc(v)}</p></div>`).join('');
  $('extractInfo').textContent=`資料擷取時間：${EDA.extraction_start} ～ ${EDA.extraction_end}（Asia/Taipei）`;
  $('subtitle').textContent=`${fmt(q.rows)} 支公開長影片 · ${q.date_min} ～ ${q.date_max} · 不含 Shorts／直播`;
}

async function init(){
  try{
    const [csvText,eda]=await Promise.all([
      fetch('data/lovelive_series_videos.csv').then(r=>{if(!r.ok)throw new Error('CSV 載入失敗');return r.text();}),
      fetch('data/eda_summary.json').then(r=>r.ok?r.json():null).catch(()=>null),
    ]);
    ALL=enrich(parseCSV(csvText)); EDA=eda;
    for(const name of Object.keys(SERIES))$('series').insertAdjacentHTML('beforeend',`<option>${esc(name)}</option>`);
    for(const name of Object.keys(CONTENT))$('content').insertAdjacentHTML('beforeend',`<option>${esc(name)}</option>`);
    const years=[...new Set(ALL.map(r=>r.year))].sort();
    for(const y of years){$('yearFrom').insertAdjacentHTML('beforeend',`<option>${y}</option>`);
      $('yearTo').insertAdjacentHTML('beforeend',`<option>${y}</option>`);}
    $('yearFrom').value=years[0];$('yearTo').value=years[years.length-1];
    renderInsights(); applyFilters();
  }catch(e){$('subtitle').textContent='資料載入失敗：'+e.message;}
}
for(const id of ['q','series','content','yearFrom','yearTo','minViews','maxDur'])
  $(id).addEventListener('input',applyFilters);
$('rankMetric').addEventListener('change',render);
$('reset').addEventListener('click',()=>{location.reload();});
$('download').addEventListener('click',()=>{
  const heads=['video_id','title','publish_date','duration_sec','views','likes','comments','url'];
  const csv=[heads.join(','),...FILTERED.map(r=>heads.map(h=>`"${String(r[h]??'').replace(/"/g,'""')}"`).join(','))].join('\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv'}));
  a.download='lovelive_filtered.csv';a.click();URL.revokeObjectURL(a.href);
});
let deferredInstall=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferredInstall=e;$('installBtn').hidden=false;});
$('installBtn').addEventListener('click',async()=>{if(!deferredInstall)return;deferredInstall.prompt();await deferredInstall.userChoice;deferredInstall=null;$('installBtn').hidden=true;});
if('serviceWorker' in navigator)addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));
init();
