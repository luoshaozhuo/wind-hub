import sys,json,statistics
from pathlib import Path
r=Path(sys.argv[1])
for d in sorted(r.glob('*')):
 if not (d/'sink.schedule').exists():continue
 a,b=[int((d/k).read_text()) for k in ('BEGIN','END')]
 s=[list(map(int,x.split())) for x in (d/'sink.schedule').open() if len(x.split())>=8 and a<=int(x.split()[0])<b]
 m=[json.loads(x.split(' ',1)[1]) for x in (d/'realtime').open() if a<=int(x.split()[0])<b]
 if not s or not m:continue
 key='delivery.station-wtg_sim_physical-redis.'
 print(d.name,s[-1][6]-s[0][6],(s[-1][7]-s[0][7])/1e6,len(m),*[round(m[-1][key+k]-m[0][key+k]) for k in ['received_total','delivered_total','dropped_total','failed_total']],round(max(v[key+'write_latency_ms_p99'] for v in m),3))
