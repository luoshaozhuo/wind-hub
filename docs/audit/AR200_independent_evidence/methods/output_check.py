import json,collections,sys,datetime,bisect
from pathlib import Path
d=Path(sys.argv[1])
events=[]
for l in open(d/'drain.t'):
 if 'em_timing' in l and 'decision' in l:
  a=json.loads(l);x=json.loads(a['value']['value_text']);events.append((int(a['source_ns']),x))
events.sort(key=lambda r:r[0]);ts=[x for x,y in events]
for name in ['agc1','agc2','avc','pfr','inr']:
 logs=[json.loads(l) for l in open(d/name)]
 alloc=[x['data']['data']['allocation'] for x in logs if x['kind']=='device_control' and 'allocation' in x['data']['data']]
 s={x['data']['data']['cycle_id'] for x in logs if x['kind']=='control_execution'}
 orders=[x for x in logs if x['kind']=='receipt']
 print(name,'receipts',len(orders),'accepted',sum(r['data'].get('accepted',False) for r in orders),'allocation',len(alloc),'sent',len(s))
 for a in alloc:
  if a['cycle_id'] in s:continue
  t=int(datetime.datetime.fromisoformat(a['snapshot_at']).timestamp()*1e9)
  nearby=events[bisect.bisect_left(ts,t-100000000):bisect.bisect_left(ts,t+2000000000)]
  print(a['snapshot_at'],a['cycle_id'],[(round((u-t)/1e6),y['decision'],y['errors']) for u,y in nearby if y.get('decision') or y.get('errors')])
for u,x in events:
 if x.get('decision')=='CANDIDATE_SUPERSEDED':
  b=x['boundaries']
  print(u,x['decision'],x['failure_stage'],'rpc_started',x['rpc_started'],b.get('q_cycle'),b.get('q_calculated_input'),b.get('q_current_input'))
