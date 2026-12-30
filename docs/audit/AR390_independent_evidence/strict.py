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
pairs={r[0]:int(r[-2])//1000 for r in read('paired.tsv')}
nexttime={};stat=collections.Counter();used=set()
with gzip.open(o/'strict.tsv.gz','wt') as f:
 for row in sorted(read('commands.tsv'),key=lambda x:us(x[6]),reverse=True):
  phase,rid,cid,dev,pt,val,start,end,terminal,_,applied,*_=row
  k=dev,'readback_'+('reactive' if 'reactive' in pt else 'active' if 'active' in pt else pt.removeprefix('wtg_'))
  t=us(end or start);stop=min(nexttime.get(k,t+2000000),t+2000000)
  nexttime[k]=pairs.get(cid,us(start))
  found=None;values=fb[k]
  pos=bisect.bisect_left(values,(t+1,))
  for at,n,v,q in values[pos:]:
   if at>=stop:break
   if q=='g' and v is not None and struct.pack('>f',v)==struct.pack('>f',float(val)):
    assert (n,k) not in used;used.add((n,k));found=(n,at,v);break
  state='no_wire' if cid not in pairs else 'execution_'+applied if applied!='APPLIED' else 'terminal_'+terminal if terminal!='SUCCEEDED' else 'no_independent_match' if not found else 'linked'
  stat[phase,state]+=1
  print(phase,cid,*k,val,t,stop,state,*(found or ['-']),sep='\t',file=f)
print(d.name,stat)
