import sys,json
from pathlib import Path
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from energy_evaluator.infrastructure.bindings import Snapshot,prepare_tracking
from energy_evaluator.application.use_cases.replay import calculate,bounds
d=Path(sys.argv[1])
c=ConfigurationReader(next(d.glob('ar3*'+d.name+'.db'))).get_runtime_config(pb.SERVICE_ENERGY_EVALUATOR,'ee-main')
c=c.energy_evaluator
def snap(dev):
 t=next(t for t in c.tasks if t.enabled and dev in t.options.target_ids)
 r=next(i for i in c.rules if i.id==t.rule_id)
 s=Snapshot(next(i for i in c.bases if i.id==r.basis_id),r,t,r.algorithm_id)
 return s
from datetime import datetime
import gzip,ast,collections,bisect
o=Path(sys.argv[2]); rows=collections.defaultdict(list)
with gzip.open(o/'physical-ee.tsv.gz','rt') as f:
 for line in f:
  dev,ts,q,data=line.split('\t')
  rows[dev].append((int(ts),ast.literal_eval(data)))
events={(x[0],int(x[1])):x[4] for x in [z.split() for z in open(o/'online.tsv')]}
for dev,rec in sorted(rows.items()):
 p=prepare_tracking(snap(dev),dev)
 times=[t for t,v in rec]
 for (before,w),(t,v) in zip(rec,rec[1:]):
  if None in (w['target'],v['target']) or abs(v['target']-w['target'])<=p.limits.step_min:continue
  l=t-p.limits.pre_ms*1000;r=t+p.limits.observe_ms*1000
  a,b=bisect.bisect_left(times,l),bisect.bisect_right(times,r)
  verdict=events.pop((dev,t),'ABSENT')
  status='PRE' if l<times[0] else 'TAIL' if r+p.timing.late_ms*1000>times[-1] else 'LOCAL'
  window=rec[a:b];gaps=[u[0]-z[0] for z,u in zip(window,window[1:])]
  i,j=bounds(p,t,t+1)
  try:
   candidate,=calculate(p,t,t+1,[(at,vv,dev+"/"+str(at)) for at,vv in rec if i<=at<=j])
   import statistics,math
   second,=calculate(p,t,t+1,[(at,vv,dev+"/"+str(at)) for at,vv in rec if i<=at<=j])
   assert candidate.detail==second.detail
   valid=[n for n,x in window if len(x)==3 and None not in x.values()]
   gaps2=sorted(y-x for x,y in zip(valid,valid[1:]))
   actual={z.name:z.value for z in candidate.detail.metrics}
   observed=[candidate.detail.sample_count]+[actual['sample_interval_'+name+'_ms'] for name in ('median','max','p99')]
   expected=[len(valid)]+([statistics.median(gaps2)/1000,gaps2[-1]/1000,gaps2[math.ceil(.99*len(gaps2))-1]/1000] if gaps2 else [None]*3)
   print(dev,t,observed,expected,observed==expected,sep='\t',file=sys.stderr)
   hist=candidate.detail.original_verdict+"."+candidate.detail.reason
  except ValueError as error:hist=type(error).__name__+"."+str(error)[:48]
  print(dev,t,before,w['target'],v['target'],status,verdict,b-a,max(gaps,default=0),sum(None in x.values() for _,x in window),hist,sep='\t')
for k,v in events.items():print(*k,'ONLINE_ONLY',v,sep='\t')
