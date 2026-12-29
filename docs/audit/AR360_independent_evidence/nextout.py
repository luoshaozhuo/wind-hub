"""分开直接发出的模型步和补算后的下一次实际输出。"""
from pathlib import Path
import sys,csv,bisect,gzip,collections
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
keys={r.split()[3]:r.split()[1] for r in open(d/'pages')}
s={};out={};updates=collections.defaultdict(list)
for l in open(d/'data-generator.clock'):
 t,p,n,ph,k,*_=l.split()
 if n=='_emit' and ph=='start':step=int(k);s[step]=int(t)
 if n=='update' and ph=='start':out[step,k]=int(t)
for l in open(d/'gateway-g2.clock'):
 t,p,n,ph,k,*_=l.split()
 if n=='UpdateVariables' and ph=='end':updates[k].append(int(t))
steps=sorted(s)
with gzip.open(o/'next.tsv.gz','wt') as f:
 for r in csv.reader(gzip.open(o/'chain.tsv.gz','rt'),delimiter='\t'):
  k=int(r[8]);i=bisect.bisect_left(steps,k)
  if not k or i==len(steps):continue
  j=steps[i];key=keys.get(r[1]);t=out.get((j,key),0);v=updates[key];b=bisect.bisect_left(v,t)
  at=v[b] if t and b<len(v) and (i+1==len(steps) or v[b]<s[steps[i+1]]) else 0
  print(r[0],k,j,s[j],t,at,sep='\t',file=f)
with gzip.open(o/'grab.gz','wt',compresslevel=2) as f:
 for line in open(d/'grab'):
  if line.startswith('P '):keep=line.split()[2].startswith('WTG_SIM')
  if line.startswith('A ') or line.startswith('P ') and keep:f.write(line)
