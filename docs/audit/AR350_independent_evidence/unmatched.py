"""同设备同轴每个回读仅能归属一次，取终态后且下笔写入前的首个有效同值。"""
import sys,csv,struct,json,bisect,collections,gzip
from pathlib import Path
from datetime import datetime
def us(t):return int(datetime.fromisoformat(t).timestamp()*1e6)
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
points={};fb=collections.defaultdict(list)
for line in open(d/'grab'):
 if line.startswith('P '):
  _,n,dev,t,_,ids,q,*_=line.split()
  if dev.startswith('WTG_SIM'):points[n]=dev,us(t),ids.split(','),q
 if line.startswith('A '):
  _,n,s=line.split(' ',2);dev,t,ids,q=points[n]
  for i,v in enumerate(json.loads(s)):
   if ids[i].startswith('readback_'):fb[dev,ids[i]].append((t,n,v,q[i]))
for values in fb.values():values.sort()
def read(name):return list(csv.reader(open(o/name),delimiter='\t'))
stats=collections.Counter()
with gzip.open(o/'strict.tsv.gz','rt') as f,open(o/'unmatched.tsv','w') as out:
 for phase,cid,dev,axis,val,t,stop,state,*_ in csv.reader(f,delimiter='\t'):
  if phase!='main' or state!='no_independent_match':continue
  t,stop=int(t),int(stop);v=fb[dev,axis]
  i=bisect.bisect_left(v,(t+1,));j=bisect.bisect_left(v,(stop,))
  eq=lambda r:r[2]!=None and r[3]=='g' and struct.pack('>f',r[2])==struct.pack('>f',float(val))
  before=next((r[0]-t for r in reversed(v[max(0,i-2):i]) if eq(r)),None)
  after=next((r[0]-stop for r in v[j:j+3] if eq(r)),None)
  key=('empty' if i>=j else 'bad' if not any(r[3]=='g' for r in v[i:j]) else 'different',before is not None,after is not None)
  stats[key]+=1
  print(cid,dev,axis,val,t,stop,*key,before,after,v[i:j],file=out,sep='\t')
print(d.name,stats)
