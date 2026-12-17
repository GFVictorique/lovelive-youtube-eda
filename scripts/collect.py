#!/usr/bin/env python3
import json, os, sys, time, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.pylibs'))
from yt_dlp import YoutubeDL

BASE = os.path.dirname(os.path.abspath(__file__))
FLAT = os.path.join(BASE, 'flat.jsonl')
OUT = os.path.join(BASE, 'details.jsonl')
ERR = os.path.join(BASE, 'details_errors.jsonl')

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
workers = int(sys.argv[2]) if len(sys.argv) > 2 else 6

rows = [json.loads(l) for l in open(FLAT, encoding='utf-8')]
if limit:
    rows = rows[:limit]

done = set()
if os.path.exists(OUT):
    for l in open(OUT, encoding='utf-8'):
        try:
            done.add(json.loads(l)['id'])
        except Exception:
            pass
todo = [r for r in rows if r['id'] not in done]
print(f'total={len(rows)} done={len(done)} todo={len(todo)} workers={workers}', flush=True)

lock = threading.Lock()
out_f = open(OUT, 'a', encoding='utf-8')
err_f = open(ERR, 'a', encoding='utf-8')
counter = {'ok':0,'err':0}
start=time.time()

def fetch(r):
    vid=r['id']
    opts={
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'ignoreerrors': False,
        'socket_timeout': 30,
        'retries': 2,
        'extractor_retries': 2,
        # metadata only; avoid format selection work where possible
        'simulate': True,
    }
    with YoutubeDL(opts) as ydl:
        d=ydl.extract_info(f'https://www.youtube.com/watch?v={vid}', download=False)
    rec={k:d.get(k) for k in ['id','title','upload_date','timestamp','duration','view_count','like_count','comment_count','live_status','availability','webpage_url','channel_id']}
    rec['_fetched_at']=int(time.time())
    return rec

def work(r):
    try:
        rec=fetch(r)
        with lock:
            out_f.write(json.dumps(rec,ensure_ascii=False)+'\n'); out_f.flush()
            counter['ok']+=1
            n=counter['ok']+counter['err']
            if n%50==0 or n==len(todo):
                print(f"{n}/{len(todo)} ok={counter['ok']} err={counter['err']} elapsed={time.time()-start:.0f}s",flush=True)
        return True
    except Exception as e:
        with lock:
            err_f.write(json.dumps({'id':r['id'],'error':str(e)[:1000],'at':int(time.time())},ensure_ascii=False)+'\n'); err_f.flush()
            counter['err']+=1
            n=counter['ok']+counter['err']
            if n%50==0 or n==len(todo):
                print(f"{n}/{len(todo)} ok={counter['ok']} err={counter['err']} elapsed={time.time()-start:.0f}s",flush=True)
        return False

with ThreadPoolExecutor(max_workers=workers) as ex:
    futs=[ex.submit(work,r) for r in todo]
    for f in as_completed(futs):
        f.result()
print(f"DONE ok={counter['ok']} err={counter['err']} elapsed={time.time()-start:.0f}s",flush=True)
