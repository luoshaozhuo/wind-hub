"""原始帧不充当回读。将安装步、实际提交、同一批变量版本和 FC04 分开。"""
import sys,gzip,csv,collections,json,re,struct
from pathlib import Path
from datetime import datetime
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
def ns(x):return round(datetime.fromisoformat(x).timestamp()*1e6)*1000
def read(path):
 with (gzip.open(path,'rt') if path.suffix=='.gz' else open(path)) as f:yield from csv.reader(f,delimiter='\t')
plan={r[6] for r in read(o/'plan.tsv.gz') if r[6]!='-'}
cmd={r[2]:r for r in read(o/'commands.tsv')}
strict={r[1]:r for r in read(o/'strict.tsv.gz')}
permit=collections.defaultdict(list)
if (d/'cm390').exists():
 for l in open(d/'cm390'):
  t,m,k,ph,i,result=l.split();permit[i].append((int(t),k,ph,result))
steps={};installs={};byport={};sent={};finish={};snap={}
current=None
for l in open(d/'data-generator.clock'):
 t,p,n,ph,*x=l.split();t=int(t)
 if n=='_install_inputs' and ph=='end':installs[int(x[0])]=t
 if n=='_deliver':
  if ph=='start':current=int(x[0]);steps[current]=t
  else:finish[int(x[0])]=t
 if n=='_snapshot' and ph=='end':snap[int(x[0])]=t
 if n=='update':
  key=current,x[0]
  if ph=='start':sent[key]=t
  else:byport[key]=t
versions=collections.defaultdict(list);enc={}
for l in open(d/'g2390'):
 t,n,*x=l.split(maxsplit=2)
 if n=='version':
  k,pt,v,rev,z=x[0].split()
  if pt in ('readback_active','readback_reactive'):versions[k,pt].append((int(t),ns(z),int(rev),float(v)))
 if n=='fc04':
  dev,ready,block=x[0].split(' ',2)
  for addr,rev,z in re.findall(r"\((100|102), (\d+), '([^']+)'\)",block):
   enc[dev,'readback_active' if addr=='100' else 'readback_reactive',int(rev),ns(z)]=int(ready)
import bisect
seq={k:[x[0] for x in v] for k,v in versions.items()}
keys={r.split()[3]:r.split()[1] for r in open(d/'pages')}
c=collections.Counter()
with gzip.open(o/'versions.tsv.gz','wt') as f:
 for r in read(o/'match.tsv'):
  cid=r[0]
  if cid not in plan:continue
  x=cmd[cid];dev=x[3];axis=strict[cid][3];step=int(x[11]);k=keys.get(r[2]);q=step,k
  a=sent.get(q,0);b=byport.get(q,0);s=0;z=0;rev=0;ready=0;v=None
  hits=versions[k,axis][bisect.bisect_left(seq.get((k,axis),[]),a):bisect.bisect_right(seq.get((k,axis),[]),b)] if a and b else []
  if len(hits)==1:
   s,z,rev,v=hits[0];ready=enc.get((dev,axis,rev,z),0)
   c['linked_version']+=1;c['encoded']+=bool(ready)
   c['different']+=struct.pack('>f',v)!=struct.pack('>f',float(x[5]))
  c['permit']+=any(p[1:]==('acquire','end','True') for p in permit[cid])
  c['plan']+=1
  print(cid,step,installs.get(step,0),snap.get(step,0),steps.get(step,0),a,b,z,s,rev,v,ready,strict[cid][7],json.dumps(permit[cid],separators=(',',':')),file=f,sep='\t')
print(d.name,dict(c),'previous_unfinished',sum(finish.get(i-1,0)>t for i,t in steps.items()),'precomputed',sum(finish.get(i-1,0)>t for i,t in snap.items()))
