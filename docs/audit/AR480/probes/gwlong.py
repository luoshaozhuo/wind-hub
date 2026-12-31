import os,time,math,random,sys
from pathlib import Path
from unittest.mock import patch
from industrial_gateway.infrastructure import observability as o
for w in (60,300):
 with patch.object(o,'monotonic',lambda:now):
  now=0;g=o.GatewayObservability(window_seconds=w,interval_ms=1000)
  ids=[f'g{n}' for n in range(17)];g._gateways=lambda:tuple(ids)
  rng=random.Random(480)
  with open(Path(os.environ['D'])/'out'/('gateway'+str(w)),'w') as f:
   for tick in range(1,w*20+301):
    now=tick/20
    for dev in ids:
     v=1.25 if tick%3==0 else rng.randrange(1000)/10
     begin=time.perf_counter_ns();g.record(dev,'updated_variables_total',76);g.latency(dev,v)
     print('W',tick,dev,v,time.perf_counter_ns()-begin,file=f)
    if tick%200==0 or tick==w*20+1:
     begin=time.perf_counter_ns();snap=g._snapshot();t=time.perf_counter_ns()-begin
     for k,v in snap.items():print('S',tick,k or 'global',next(a.value for a in v if a.name=='update_latency_ms_p99'),t,file=f)
   now+=w+1;g._snapshot();assert not g.samples and not g._latencies and not g._updates
