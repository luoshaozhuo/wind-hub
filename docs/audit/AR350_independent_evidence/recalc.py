import sys,json
from pathlib import Path
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from energy_evaluator.infrastructure.bindings import Snapshot,prepare_tracking
from energy_evaluator.application.use_cases.replay import calculate,bounds
d=Path(sys.argv[1])
c=ConfigurationReader(d/f'ar350{d.name}.db').get_runtime_config(pb.SERVICE_ENERGY_EVALUATOR,'ee-main')
c=c.energy_evaluator
def snap(dev):
 t=next(t for t in c.tasks if t.enabled and dev in t.options.target_ids)
 r=next(i for i in c.rules if i.id==t.rule_id)
 s=Snapshot(next(i for i in c.bases if i.id==r.basis_id),r,t,r.algorithm_id)
 return s
from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact
from google.protobuf.json_format import MessageToDict
from datetime import datetime
import gzip
out=Path(__file__).parent/d.name
rows={}
with gzip.open(out/'physical-ee.tsv.gz','wt') as f:
 for line in open(d/'fields.out'):
  x=line.split()
  if x[0]=='columns':
   dev=x[1];s=snap(dev);p=prepare_tracking(s,dev)
   idx={v:next(i for i,k in enumerate(x[2:],3) if k.startswith('p_'+a+'_') and not k.startswith('p_'+a+'_setpoint')) for a,v in p.signals.items()}
   rows[dev]=[]
  elif x[0] in rows:
   assert x[0]==dev
   q=x[2];values={a:float(x[i]) if q=='55'*18+'15' else None for a,i in idx.items()}
   rows[dev].append((int(x[1]),values,dev+'/'+x[1]))
   print(dev,x[1],q,values,sep='\t',file=f)
for line in open(d/'detail.jsonl'):
 h=json.loads(line)['detail'];a=h['summary'];dev=a['target_id'];s=snap(dev);p=prepare_tracking(s,dev)
 l=round(datetime.fromisoformat(a['window']['start']).timestamp()*1e6);u=l+1
 i,j=bounds(p,l,u)
 print(dev,l,a['sample_count'],a['original_verdict'],end=' ')
 try:
  e,=calculate(p,l,u,[z for z in rows[dev] if i<=z[0]<=j])
  b=MessageToDict(Fact.from_event(s,e).detail,preserving_proto_field_name=True)
  print([k for k in ('target_id','window','sample_count','reason','original_verdict','metrics','event_type','observed_end') if a.get(k)!=b['summary'].get(k)],h.get('conditions')==b.get('conditions') if 'conditions' in h else 'UNOBSERVED')
 except ValueError as err:print(err)
