from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
import json,sys,math,re
d=Path(sys.argv[1]);m=Path(sys.argv[2])
def quant(v):
 a=sorted(v)
 return [len(v),*(round(a[math.ceil(p*len(v))-1],6) for p in (.5,.95,.99,1))] if a else [0]
def tab(f,*args):print(*args,sep='\t',file=f)
if (d/"reads").exists():
 with open(m/'redis.tsv','w') as f:
  tab(f,'observation','ms','count','p50','p95','p99','max')
  times=defaultdict(list);miss=Counter();prev={};samples=0;values=Counter()
  with open(d/'reads') as inp:
   keys=next(inp).split()[1:]
   for n,line in enumerate(inp):
    no,t,end,a,b,c,h,meta,data=line.split()
    assert int(no)==n
    t,end=int(t),int(end);clock=int(a)*10**9+int(b)*1000;after=int(c)*10**9+int(h)*1000
    times['read'].append((end-t)/1e6);times['clock_lower'].append((clock-end)/1e6);times['clock_upper'].append((after-t)/1e6)
    stamps={}
    for bid,(j,s,p) in json.loads(meta).items():
     src=round(datetime.fromisoformat(s).timestamp()*1e6);pub=round(datetime.fromisoformat(p).timestamp()*1e6)
     stamps[j]=(src,pub,bid);times['sample_publish'].append((pub-src)/1e3);times['sample_read_end'].append((end-src*1000)/1e6)
    points=data.split(',');assert len(points)==len(keys)
    for key,r in zip(keys,points):
     samples+=1
     if r.startswith('nil'):miss[key]+=1;continue
     j,ttl,q=r.split(':');values[q]+=1
     if int(ttl)<0:values[ttl]+=1
     prev[key]=stamps[int(j)]
  for key,v in times.items():tab(f,'independent',key,*quant(v))
  print('independent reads',n+1,'keys',len(keys),'samples',samples,'nil',sum(miss.values()),'quality initial',sorted(values.items()))
  for key,count in miss.items():print('nil',key,count)
groups=defaultdict(list)
for file in ['lagseries','lagstop','restartlag','lastlag']:
 if not (d/file).exists():continue
 for row in map(str.split,open(d/file)):
  t,g,topic,p,off,end,n=row
  groups[topic,int(p)].append((int(t),int(off if off!='None' else 0),int(end),int(n)))
with open(m/'offsets.tsv','w') as f:
 tab(f,'topic','partition','from_ns','to_ns','commit','end','backlog','committed_per_s','growth_per_s')
 for (topic,p),rows in sorted(groups.items()):
  rows.sort()
  for (t0,o0,e0,n0),(t,o,e,n) in zip(rows,rows[1:]):
   if t==t0:continue
   tab(f,topic,p,t0,t,o,e,n,round((o-o0)*1e9/(t-t0),3),round((n-n0)*1e9/(t-t0),3))
for file in ['lagstop','restartlag','lastlag']:
 if (d/file).exists():
  totals=Counter()
  for t,g,topic,p,off,end,n in map(str.split,open(d/file)):totals[topic]+=int(n)
  print(file,sorted(totals.items()))
if (d/'storage.log').exists():
 logs=(d/'storage.log').read_text()
 for key in ('write_ms','commit_ms'):
  print('partition reports',key,*quant(list(map(float,re.findall(key+r'=([\d.]+)',logs)))))
 for s in ('Heartbeat session expired','Timing consumer unavailable','IllegalGenerationError','Traceback (most recent call last)'):print(s,logs.count(s))
for name in ('b3','b4','C1','D1','D2','C2','B2','A2'):
 if not (d/name/'window').exists():continue
 lo,hi=map(int,(d/name/'window').read_text().split())
 rows=[a for a in groups['control_trace',0] if lo<=a[0]<hi]
 if rows:
  def total(t):return sum(min(groups['control_trace',j],key=lambda x:abs(x[0]-t))[3] for j in range(3))
  print(name,'trace lag first,last',total(rows[0][0]),total(rows[-1][0]))
