import sys,math,collections,json
from pathlib import Path
d=Path(sys.argv[1]);out=Path(sys.argv[2])
def q(v):
 a=sorted(v);return [len(a),*(round(a[math.ceil(p*len(a))-1],6) for p in (.5,.95,.99,1))] if a else [0]
with open(out/'rate.tsv','w') as f:
 print('hz','measurement','n','p50','p95','p99','max',sep='\t',file=f)
 rates=collections.defaultdict(list)
 for l in open(d/'rate.log'):
  r=l.split()
  if r[1]=='batch':
   rates[r[0],'write_ms'].append((int(r[3])-int(r[2]))/1e6)
   rates[r[0],'size'].append(int(r[4]))
   rates[r[0],'undelivered'].append(int(r[4])-int(r[5]))
  elif r[1]=='read':
   rates[r[0],'read_ms'].append((int(r[4])-int(r[3]))/1e6)
   rates[r[0],'NIL_count'].append(int(r[5]))
 for k,x in sorted(rates.items()):print(*k,*q(x),sep='\t',file=f)
with open(out/'trials.tsv','w') as f:
 for l in open(d/'out/redis_trial'):
  if ' probe ' in l or ' recovery ' in l:print(l.strip().replace(' ','\t'),file=f)
with open(out/'queue.tsv','w') as f:
 print('window','instance','observations','max_backlog','max_overflow','max_evicted','max_dropped','max_expired','max_retry',sep='\t',file=f)
 for w in 'b3 b4 C1 D1 D2 C2 B2 A2'.split():
  lo,hi=map(int,(d/w/'window').read_text().split())
  counter=collections.defaultdict(dict)
  for l in open(d/'metrics'):
   if not l.startswith('/run/') or '{' not in l:continue
   ident,s=l.split(' ',1);z=json.loads(s)
   if lo<=z['observed']*10**9<hi:counter[ident][z['observed']]=z['counts']
  for name,vals in sorted(counter.items()):
   print(w,name,len(vals),*(max(c.get(k,-1) for c in vals.values()) for k in ['backlog','overflow','evicted','dropped','expired','retry']),sep='\t',file=f)
from collections import Counter
import ast
with open(out/'rate-gaps.tsv','w') as f,open(out/'rate-total.tsv','w') as a:
 print('Hz','read','device','point','start_ns','end_ns','prev_non_nil_end_ns','next_non_nil_end_ns',sep='\t',file=f)
 print('Hz','publish_rounds','write_attempted','write_delivered','read_rounds','nil_rounds','nil_points','max_read_ms',sep='\t',file=a)
 for hz in ('5','10'):
  rows=[];attempted=delivered=published=0
  for l in open(d/'rate.log'):
   r=l.split(maxsplit=6)
   if r[0]!=hz:continue
   if r[1]=='read':
    idx=set(ast.literal_eval(r[6]));assert len(idx)==int(r[5])
    rows.append((int(r[2]),int(r[3]),int(r[4]),idx))
   if r[1]=='batch':attempted+=int(r[4]);delivered+=int(r[5])
   if r[1]=='publish':published+=1
  for i,t,u,idx in rows:
   for j in sorted(idx):
    prev=next((rows[k][2] for k in range(i-1,-1,-1) if j not in rows[k][3]),'-')
    later=next((rows[k][2] for k in range(i+1,len(rows)) if j not in rows[k][3]),'-')
    print(hz,i,'t%02d'%(j//75),'p%02d'%(j%75),t,u,prev,later,sep='\t',file=f)
  print(hz,published,attempted,delivered,len(rows),sum(bool(r[3]) for r in rows),sum(len(r[3]) for r in rows),max((r[2]-r[1])/1e6 for r in rows),sep='\t',file=a)
