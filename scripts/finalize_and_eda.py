#!/usr/bin/env python3
"""Finalize Love Live! YouTube CSV and run reproducible EDA."""
import csv, json, os, re, math
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(BASE, 'output')
os.makedirs(OUTDIR, exist_ok=True)
CSV_PATH = os.path.join(OUTDIR, 'lovelive_series_videos.csv')
EDA_JSON = os.path.join(OUTDIR, 'eda_summary.json')
EDA_MD = os.path.join(OUTDIR, 'eda_report.md')

flat = [json.loads(l) for l in open(os.path.join(BASE,'flat.jsonl'), encoding='utf-8')]
details = {}
fetched = []
for l in open(os.path.join(BASE,'details.jsonl'), encoding='utf-8'):
    d = json.loads(l)
    details[d['id']] = d
    if d.get('_fetched_at'):
        fetched.append(d['_fetched_at'])

rows = []
missing_detail_ids = []
excluded = []
for i, f in enumerate(flat):
    d = details.get(f['id'])
    if not d:
        missing_detail_ids.append(f['id'])
        # Keep listing-level fields; unknown detail fields stay blank (no guessing).
        rows.append({
            'video_id': f['id'], 'title': f.get('title') or '', 'publish_date': '',
            'duration_sec': f.get('duration') if f.get('duration') is not None else '',
            'views': f.get('view_count') if f.get('view_count') is not None else '',
            'likes': '', 'comments': '',
            'url': f"https://www.youtube.com/watch?v={f['id']}", '_order': i,
        })
        continue
    if d.get('live_status') not in (None, 'not_live'):
        excluded.append({'video_id': f['id'], 'live_status': d.get('live_status'), 'title': d.get('title')})
        continue
    ud = d.get('upload_date') or ''
    publish_date = f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}" if len(ud) == 8 else ''
    rows.append({
        'video_id': f['id'],
        'title': d.get('title') or f.get('title') or '',
        'publish_date': publish_date,
        'duration_sec': d.get('duration') if d.get('duration') is not None else (f.get('duration') if f.get('duration') is not None else ''),
        'views': d.get('view_count') if d.get('view_count') is not None else '',
        'likes': d.get('like_count') if d.get('like_count') is not None else '',
        'comments': d.get('comment_count') if d.get('comment_count') is not None else '',
        'url': d.get('webpage_url') or f"https://www.youtube.com/watch?v={f['id']}",
        '_order': i,
    })

# publish_date desc; stable tie-break = original Videos-tab order. Blank dates last.
rows_sorted = sorted(rows, key=lambda r: (r['publish_date'] == '',), reverse=False)
# Python sort stable: first by order asc, then date desc
rows_sorted = sorted(rows, key=lambda r: r['_order'])
rows_sorted = sorted(rows_sorted, key=lambda r: r['publish_date'], reverse=True)

fields = ['video_id','title','publish_date','duration_sec','views','likes','comments','url']
with open(CSV_PATH, 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=fields, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows_sorted)

blank_cells = sum(1 for r in rows_sorted for k in fields if r[k] == '' or r[k] is None)
blank_by_field = {k: sum(1 for r in rows_sorted if r[k] == '' or r[k] is None) for k in fields}
tz = ZoneInfo('Asia/Taipei')
extract_start = datetime.fromtimestamp(min(fetched), tz).isoformat(timespec='seconds') if fetched else None
extract_end = datetime.fromtimestamp(max(fetched), tz).isoformat(timespec='seconds') if fetched else None
generated_at = datetime.now(tz).isoformat(timespec='seconds')

# ---------------- EDA ----------------
df = pd.read_csv(CSV_PATH, dtype={'video_id':str,'title':str,'url':str})
df['publish_date'] = pd.to_datetime(df['publish_date'], errors='coerce')
for c in ['duration_sec','views','likes','comments']:
    df[c] = pd.to_numeric(df[c], errors='coerce')
extract_dt = pd.to_datetime(extract_end) if extract_end else pd.Timestamp.now(tz='Asia/Taipei')
# age in days at extraction (min 1 to avoid div0 for same-day)
df['age_days'] = ((extract_dt.tz_localize(None) - df['publish_date']).dt.days).clip(lower=1)
df['views_per_day'] = df['views'] / df['age_days']
df['like_rate_pct'] = np.where(df['views']>0, df['likes']/df['views']*100, np.nan)
df['comment_rate_pct'] = np.where(df['views']>0, df['comments']/df['views']*100, np.nan)
df['engagement_per_1000_views'] = np.where(df['views']>0, (df['likes'].fillna(0)+df['comments'].fillna(0))/df['views']*1000, np.nan)
df['title_len'] = df['title'].fillna('').str.len()
df['year'] = df['publish_date'].dt.year
df['month'] = df['publish_date'].dt.to_period('M').astype(str)
df['weekday'] = df['publish_date'].dt.day_name()

def desc(s):
    s = pd.to_numeric(s, errors='coerce').dropna()
    if len(s)==0: return {}
    q = s.quantile([0,.01,.05,.25,.5,.75,.95,.99,1])
    return {
        'count': int(len(s)), 'missing': int(df.shape[0]-len(s)),
        'min': float(q.iloc[0]), 'p1': float(q.iloc[1]), 'p5': float(q.iloc[2]),
        'q1': float(q.iloc[3]), 'median': float(q.iloc[4]), 'mean': float(s.mean()),
        'q3': float(q.iloc[5]), 'p95': float(q.iloc[6]), 'p99': float(q.iloc[7]),
        'max': float(q.iloc[8]), 'std': float(s.std()), 'skew': float(s.skew()),
        'sum': float(s.sum()),
    }

def corr_pair(a,b):
    sub = df[[a,b]].dropna()
    sub = sub[(sub[a]>0)&(sub[b]>0)] if a!='duration_sec' else sub[sub[b]>0]
    if len(sub)<3: return {}
    return {
        'n': int(len(sub)),
        'pearson_raw': float(sub[a].corr(sub[b], method='pearson')),
        'spearman': float(sub[a].corr(sub[b], method='spearman')),
        'pearson_log1p': float(np.log1p(sub[a]).corr(np.log1p(sub[b]), method='pearson')),
    }

# duration bins (minutes-oriented, transparent)
bins = [-1,60,120,180,300,600,1200,1800,3600,10**9]
labels = ['≤1分','1–2分','2–3分','3–5分','5–10分','10–20分','20–30分','30–60分','>60分']
df['duration_bin'] = pd.cut(df['duration_sec'], bins=bins, labels=labels)
duration_bins = []
for lab, g in df.groupby('duration_bin', observed=False):
    duration_bins.append({
        'bin': str(lab), 'count': int(len(g)), 'share_pct': float(len(g)/len(df)*100) if len(df) else 0,
        'median_views': float(g['views'].median()) if g['views'].notna().any() else None,
        'median_views_per_day': float(g['views_per_day'].median()) if g['views_per_day'].notna().any() else None,
        'median_like_rate_pct': float(g['like_rate_pct'].median()) if g['like_rate_pct'].notna().any() else None,
        'median_comment_rate_pct': float(g['comment_rate_pct'].median()) if g['comment_rate_pct'].notna().any() else None,
    })

yearly = []
for y, g in df.dropna(subset=['year']).groupby('year'):
    yearly.append({
        'year': int(y), 'count': int(len(g)), 'total_views': int(g['views'].sum(skipna=True)),
        'median_views': float(g['views'].median()), 'mean_views': float(g['views'].mean()),
        'median_views_per_day': float(g['views_per_day'].median()),
        'median_duration_sec': float(g['duration_sec'].median()),
        'median_like_rate_pct': float(g['like_rate_pct'].median()),
        'median_comment_rate_pct': float(g['comment_rate_pct'].median()),
        'total_likes': int(g['likes'].sum(skipna=True)), 'total_comments': int(g['comments'].sum(skipna=True)),
    })

monthly = []
for m, g in df.dropna(subset=['publish_date']).groupby('month'):
    monthly.append({'month': m, 'count': int(len(g)), 'total_views': int(g['views'].sum(skipna=True)),
                    'median_views': float(g['views'].median())})

weekday_order = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
weekday = []
for wd in weekday_order:
    g = df[df['weekday']==wd]
    if len(g):
        weekday.append({'weekday': wd, 'count': int(len(g)), 'median_views': float(g['views'].median()),
                        'median_views_per_day': float(g['views_per_day'].median()),
                        'median_like_rate_pct': float(g['like_rate_pct'].median())})

# Keyword heuristics (multi-label; a title can match several)
series_rules = {
    "μ's": [r"[μµ]'?s", r"μ’s", r"Printemps", r"BiBi", r"lily white"],
    'Aqours': [r'Aqours', r'サンシャイン', r'Guilty Kiss', r'AZALEA', r'CYaRon'],
    '虹ヶ咲': [r'虹ヶ咲', r'Nijigasaki', r'A・ZU・NA', r'DiverDiva', r'QU4RTZ', r'R3BIRTH'],
    'Liella!': [r'Liella', r'スーパースター', r'CatChu', r'KALEIDOSCOPE', r'5yncri5e'],
    '蓮ノ空': [r'蓮ノ空', r'Hasunosora', r'スリーズブーケ', r'DOLLCHESTRA', r'みらくらぱーく', r'Edel Note'],
    'イキヅライブ': [r'イキヅライブ', r'いきづらい部', r'IKIZULIVE'],
}
content_rules = {
    'MV／Music Video': [r'\bMV\b', r'Music Video', r'3DMV', r'アニメーションMV', r'リリックビデオ'],
    'PV／予告／告知': [r'\bPV\b', r'予告', r'告知', r'特報', r'ティザー'],
    '試聴': [r'試聴'],
    'ラジオ': [r'ラジオ', r'Radio', r'放課後'],
    'ライブ映像': [r'LIVE映像', r'ライブ映像', r'Live Movie', r'ライブダイジェスト'],
    'CM': [r'\bCM\b', r'ＣＭ'],
    'ダンス／振付': [r'ダンス', r'Dance', r'振付', r'踊ってみた'],
    'ゲーム': [r'スクフェス', r'スクスタ', r'リンクラ', r'Link！Like', r'ゲーム'],
}
def group_stats(rules):
    out=[]
    titles = df['title'].fillna('')
    for name, pats in rules.items():
        mask = titles.str.contains('|'.join(pats), case=False, regex=True, na=False)
        g=df[mask]
        out.append({'group': name, 'count': int(mask.sum()),
                    'share_pct': float(mask.mean()*100) if len(df) else 0,
                    'median_views': float(g['views'].median()) if len(g) and g['views'].notna().any() else None,
                    'total_views': int(g['views'].sum(skipna=True)) if len(g) else 0,
                    'median_views_per_day': float(g['views_per_day'].median()) if len(g) and g['views_per_day'].notna().any() else None,
                    'median_like_rate_pct': float(g['like_rate_pct'].median()) if len(g) and g['like_rate_pct'].notna().any() else None,
                    'median_duration_sec': float(g['duration_sec'].median()) if len(g) and g['duration_sec'].notna().any() else None})
    return out

def top_rows(col, n=20, min_views=0):
    g = df[(df['views'].fillna(0)>=min_views)].dropna(subset=[col]).nlargest(n, col)
    cols=['video_id','title','publish_date','duration_sec','views','likes','comments','views_per_day','like_rate_pct','comment_rate_pct','url']
    recs=[]
    for _,r in g[cols].iterrows():
        rec={k:(r[k].strftime('%Y-%m-%d') if k=='publish_date' and pd.notna(r[k]) else (None if pd.isna(r[k]) else r[k])) for k in cols}
        for k,v in rec.items():
            if isinstance(v,(np.integer,)): rec[k]=int(v)
            elif isinstance(v,(np.floating,)): rec[k]=float(v)
        recs.append(rec)
    return recs

# log-views IQR outliers
lv = np.log10(df['views'].replace(0,np.nan))
q1,q3 = lv.quantile(.25), lv.quantile(.75)
iqr=q3-q1
outlier_mask = (lv > q3+1.5*iqr)
# concentration
sorted_views = df['views'].dropna().sort_values(ascending=False)
total_views = sorted_views.sum()
concentration = {f'top_{k}_share_pct': float(sorted_views.head(k).sum()/total_views*100) if total_views else None
                 for k in [10,20,50,100]}
concentration['top_1pct_share_pct'] = float(sorted_views.head(max(1,int(len(sorted_views)*0.01))).sum()/total_views*100) if total_views else None
concentration['top_10pct_share_pct'] = float(sorted_views.head(max(1,int(len(sorted_views)*0.10))).sum()/total_views*100) if total_views else None

summary = {
    'generated_at': generated_at,
    'extraction_start': extract_start, 'extraction_end': extract_end,
    'source': {
        'channel': '(Love Live! series)ラブライブ！シリーズ公式チャンネル',
        'handle': '@lovelive_series', 'channel_id': 'UCTkyJbRhal4voLZxmdRSssQ',
        'tab': 'videos', 'url': 'https://www.youtube.com/@lovelive_series/videos',
        'listing_count': len(flat), 'csv_count': int(len(df)),
        'missing_detail_count': len(missing_detail_ids), 'missing_detail_ids': missing_detail_ids[:50],
        'excluded_live_or_upcoming': excluded,
    },
    'quality': {
        'rows': int(len(df)), 'columns': fields,
        'blank_cells': int(blank_cells), 'blank_by_field': blank_by_field,
        'duplicate_video_ids': int(df['video_id'].duplicated().sum()),
        'duplicate_titles': int(df['title'].duplicated().sum()),
        'date_min': df['publish_date'].min().strftime('%Y-%m-%d') if df['publish_date'].notna().any() else None,
        'date_max': df['publish_date'].max().strftime('%Y-%m-%d') if df['publish_date'].notna().any() else None,
        'zero_views': int((df['views']==0).sum()), 'zero_likes': int((df['likes']==0).sum()),
        'zero_comments': int((df['comments']==0).sum()),
    },
    'descriptive': {c: desc(df[c]) for c in ['duration_sec','views','likes','comments','views_per_day','like_rate_pct','comment_rate_pct','engagement_per_1000_views','title_len','age_days']},
    'correlations': {
        'views__likes': corr_pair('views','likes'),
        'views__comments': corr_pair('views','comments'),
        'likes__comments': corr_pair('likes','comments'),
        'duration_sec__views': corr_pair('duration_sec','views'),
        'duration_sec__views_per_day': corr_pair('duration_sec','views_per_day'),
        'age_days__views': corr_pair('age_days','views'),
        'title_len__views': corr_pair('title_len','views'),
    },
    'concentration': concentration,
    'log_views_outliers': {
        'method': 'log10(views) > Q3 + 1.5*IQR',
        'threshold_views': float(10**(q3+1.5*iqr)) if pd.notna(q3) else None,
        'count': int(outlier_mask.sum()),
    },
    'yearly': yearly, 'monthly': monthly, 'weekday': weekday,
    'duration_bins': duration_bins,
    'series_keyword_groups_multilabel': group_stats(series_rules),
    'content_keyword_groups_multilabel': group_stats(content_rules),
    'top_views': top_rows('views',20),
    'top_views_per_day': top_rows('views_per_day',20),
    'top_like_rate_min_100k_views': top_rows('like_rate_pct',20,min_views=100000),
    'top_comment_rate_min_100k_views': top_rows('comment_rate_pct',20,min_views=100000),
    'caveats': [
        '觀看／按讚／留言為擷取當下累計值，會隨時間增加；跨年份直接比較總觀看數有年齡混雜，因此同時提供 views_per_day。',
        'views_per_day 假設觀看均勻累積，實際多為發布初期集中，僅作粗略年齡校正，不等同近期熱度。',
        '系列與內容分類為標題關鍵字啟發式、多標籤，同一影片可重複計入；未命中不代表不屬於該系列。',
        '相關係數不代表因果；原始分布高度右偏，應優先看中位數、Spearman 與 log 尺度。',
    ],
}
with open(EDA_JSON,'w',encoding='utf-8') as fh:
    json.dump(summary,fh,ensure_ascii=False,indent=2)

# Markdown report (key numbers only; full tables in JSON / dashboard)
def fmt(x, nd=0):
    if x is None or (isinstance(x,float) and math.isnan(x)): return '—'
    return f"{x:,.{nd}f}"
d=summary['descriptive']; q=summary['quality']
lines=[]
lines.append('# Love Live! 系列官方 YouTube 頻道影片 EDA 報告\n')
lines.append(f"- 資料來源：[@lovelive_series 影片分頁](https://www.youtube.com/@lovelive_series/videos)（不含 Shorts／直播分頁）")
lines.append(f"- 擷取時間：{extract_start} ～ {extract_end}（Asia/Taipei）")
lines.append(f"- CSV 筆數：**{q['rows']:,}**；留空欄位數：**{blank_cells:,}**；重複 video_id：**{q['duplicate_video_ids']}**")
lines.append(f"- 發布日期範圍：{q['date_min']} ～ {q['date_max']}\n")
lines.append('## 核心分布（中位數優先，分布高度右偏）\n')
lines.append('| 指標 | 中位數 | 平均 | P95 | 最大 | 總和 |')
lines.append('|---|---:|---:|---:|---:|---:|')
for label,key,nd in [('時長（秒）','duration_sec',0),('觀看','views',0),('按讚','likes',0),('留言','comments',0),('觀看／天（粗略年齡校正）','views_per_day',1),('按讚率 %','like_rate_pct',2),('留言率 %','comment_rate_pct',3)]:
    s=d[key]; lines.append(f"| {label} | {fmt(s.get('median'),nd)} | {fmt(s.get('mean'),nd)} | {fmt(s.get('p95'),nd)} | {fmt(s.get('max'),nd)} | {fmt(s.get('sum'),nd)} |")
lines.append('\n## 相關性（Spearman；log Pearson 供對照）\n')
lines.append('| 配對 | n | Spearman | log Pearson |')
lines.append('|---|---:|---:|---:|')
for k,v in summary['correlations'].items():
    if v: lines.append(f"| {k.replace('__',' × ')} | {v['n']:,} | {v['spearman']:.3f} | {v['pearson_log1p']:.3f} |")
lines.append('\n## 集中度\n')
for k,v in concentration.items(): lines.append(f"- {k}: {v:.2f}%")
lines.append(f"- log10(views) IQR 高端離群門檻約 {fmt(summary['log_views_outliers']['threshold_views'])} 觀看，共 {summary['log_views_outliers']['count']} 支。")
lines.append('\n## 年度概覽\n')
lines.append('| 年 | 支數 | 總觀看 | 中位觀看 | 中位觀看/天 | 中位時長(秒) | 中位按讚率% |')
lines.append('|---:|---:|---:|---:|---:|---:|---:|')
for y in yearly:
    lines.append(f"| {y['year']} | {y['count']:,} | {y['total_views']:,} | {fmt(y['median_views'])} | {fmt(y['median_views_per_day'],1)} | {fmt(y['median_duration_sec'])} | {fmt(y['median_like_rate_pct'],2)} |")
lines.append('\n## 時長區間\n')
lines.append('| 區間 | 支數 | 占比% | 中位觀看 | 中位觀看/天 | 中位按讚率% |')
lines.append('|---|---:|---:|---:|---:|---:|')
for b in duration_bins:
    lines.append(f"| {b['bin']} | {b['count']:,} | {b['share_pct']:.1f} | {fmt(b['median_views'])} | {fmt(b['median_views_per_day'],1)} | {fmt(b['median_like_rate_pct'],2)} |")
lines.append('\n## 標題關鍵字分組（多標籤啟發式）\n')
lines.append('### 系列\n| 群組 | 支數 | 中位觀看 | 中位觀看/天 | 中位按讚率% |\n|---|---:|---:|---:|---:|')
for g in summary['series_keyword_groups_multilabel']:
    lines.append(f"| {g['group']} | {g['count']:,} | {fmt(g['median_views'])} | {fmt(g['median_views_per_day'],1)} | {fmt(g['median_like_rate_pct'],2)} |")
lines.append('\n### 內容類型\n| 群組 | 支數 | 中位觀看 | 中位觀看/天 | 中位按讚率% |\n|---|---:|---:|---:|---:|')
for g in summary['content_keyword_groups_multilabel']:
    lines.append(f"| {g['group']} | {g['count']:,} | {fmt(g['median_views'])} | {fmt(g['median_views_per_day'],1)} | {fmt(g['median_like_rate_pct'],2)} |")
lines.append('\n## 觀看數 Top 10\n')
for i,r in enumerate(summary['top_views'][:10],1):
    lines.append(f"{i}. [{r['title']}]({r['url']}) — {int(r['views']):,} 觀看，{r['publish_date']}")
lines.append('\n## 注意事項\n')
for c in summary['caveats']: lines.append(f"- {c}")
with open(EDA_MD,'w',encoding='utf-8') as fh: fh.write('\n'.join(lines)+'\n')

print(json.dumps({'csv':CSV_PATH,'rows':len(df),'blank_cells':blank_cells,'blank_by_field':blank_by_field,
                  'missing_detail':len(missing_detail_ids),'excluded':len(excluded),
                  'extract_start':extract_start,'extract_end':extract_end,
                  'eda_json':EDA_JSON,'eda_md':EDA_MD},ensure_ascii=False,indent=2))
