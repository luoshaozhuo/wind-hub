from pathlib import Path
from collections import Counter,defaultdict
from math import ceil
import sys,re
d=Path(sys.argv[1])
def lines(name):
 for r in open(d/name):
  if r.strip():yield r.split()
def pct(a):
 a=sorted(a);return [len(a)]+([round(a[ceil(p*len(a))-1],4) for p in (.5,.95,.99,1)] if a else [])
def diff(label,a,b):
 x=a-b;y=b-a
 print(label,'left',a.total(),'right',b.total(),'missing',x.total(),'extra',y.total(),'distinct',len(a),len(b))
 for name,z in [('missing',x),('extra',y)]:
  for row,k in list(z.items())[:2]:print(name,row,k)
for f in ['lagstop','prestop1','restartlag','prestop2','lastlag']:
 if not (d/f).exists():continue
 a=Counter()
 for t,g,topic,p,c,h,l in lines(f):a[g]+=int(l)
 print(f,sorted(a.items()))
series=defaultdict(list)
for f in ['lagseries','prestop1','restartlag','drain','lastlag']:
 if not (d/f).exists():continue
 for t,g,topic,p,c,h,l in lines(f):
  series[topic,p].append((int(t)/1e9,int(c) if c!='None' else 0,int(h),int(l),f))
for k,a in sorted(series.items()):
 for segment in ['lagseries','drain']:
  b=[x for x in a if x[-1]==segment]
  if len(b)<2:continue
  t=b[-1][0]-b[0][0]
  print(*k,segment,'seconds,commit/s,input/s,lag/s',round(t,2),*[round((b[-1][i]-b[0][i])/t,3) for i in (1,2,3)],'peak',max(x[3] for x in b))
for i in [1,2]:
 if not (d/f'storage{i}.log').exists():continue
 log=(d/f'storage{i}.log').read_text(errors='replace')
 print(i,'heartbeat_expired',log.count('Heartbeat session expired'),'failed_commit',log.count('OffsetCommit failed'))
 for k in ['write_ms','commit_ms']:
  print(i,k,pct(map(float,re.findall(k+r'=([0-9.]+)',log))))
if not (d/'nats.rows').exists():sys.exit()
a=Counter();n=Counter();b=Counter();orig=Counter()
for num,i in lines('nats.rows'):n[i]+=1
for r in lines('windhub-history.rows'):
 if r[0]=='K':
  orig[r[4]]+=1;a[tuple(r[5:10])]+=1
for r in lines('td.rows'):
 if r[0]=='T':b[tuple(r[1:])]+=1
diff('NATS_history_origin',Counter({k:1 for k in n}),Counter({k:1 for k in orig}))
print('batch_multiplicity',Counter(orig.values()),Counter(n.values()))
for level in ('protocol','business'):
 diff(level,Counter({k:v for k,v in a.items() if k[1]==level}),Counter({k:v for k,v in b.items() if k[1]==level}))
del a,b,n,orig
a=Counter();b=Counter();parts=Counter();age=defaultdict(list);ends={}
for r in lines('control_trace.rows'):
 if r[0]=='E':ends[int(r[1])]=int(r[2])
 if r[0]=='K':
  p=int(r[1]);parts[p]+=1;a[bytes.fromhex(r[4]+r[5])]+=1
  if int(r[6])>0:age[p].append(int(r[3])-int(r[6])/1e6)
for tb,t,i,h in lines('trace.rows'):b[bytes.fromhex(i+h)]+=1
print('trace partitions',ends,parts)
for p in age:print('source_to_kafka_ms',p,pct(age[p]))
diff('trace',a,b)
del a,b
if (d/'recordscan.rows').exists():
 a=defaultdict(Counter);b=defaultdict(Counter)
 for r in lines('recordscan.rows'):
  if r[0] in ['K','T']:(a if r[0]=='K' else b)[r[1]][r[-1]]+=1
 for k in sorted(set(a)|set(b)):diff('records_including_store_off_'+k,a[k],b[k])
