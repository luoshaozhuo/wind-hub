"""逐台冻结采集槽，时间来自同主机 monotonic_ns 和 time_ns。"""
import json,sys,statistics,math
from pathlib import Path
from collections import Counter
d=Path(sys.argv[1]);out=Path(sys.argv[2])
def pct(a):
 a.sort();return [round(a[math.ceil(len(a)*p)-1],6) for p in (.5,.95,.99,.999,1)] if a else ['-']*5
with open(out/'poll.tsv','w') as stats,open(out/'slots.tsv','w') as details:
 def tab(f,*row):print(*row,file=f,sep='\t')
 tab(stats,'Hz','dev','plan','timely','late','skipped','missing','p50_ms','p95_ms','p99_ms','p999_ms','max_ms')
 tab(details,'Hz','dev','ordinal','slot_mono_ns','deadline_ns','completed_mono_ns','class')
 for hz in [5,10]:
  z=d/('ar480hz'+str(hz))
  if not (z/'collector.slots').exists():continue
  lo,hi=map(int,(z/'b3/window').read_text().split());period=10**9//hz
  rows=[];diffs=[];finished={};skips=set();phase={};all_ok=Counter();sample=[]
  for r in map(json.loads,open(z/'collector.slots')):
   if r[0]=='error':raise RuntimeError(r)
   event,dev,x,y,s,t,n=r
   if not dev.startswith('WTG_SIM'):continue
   if event=='scheduled':
    assert n==period
    phase.setdefault(dev,s)
    diffs.append(x-y)
    for j in range(t):skips.add((dev,s-period*(j+1)))
   elif event=='done':
    assert (dev,s) not in finished
    finished[dev,s]=t
  shift=statistics.median_low(diffs);print(hz,'offset_ns',shift,min(diffs),max(diffs))
  assert len(phase)==10
  for dev,base in sorted(phase.items()):
   initial=base+math.ceil((lo-shift-base)/period)*period
   counts=Counter();times=[]
   for j in range(600*hz):
    s=initial+j*period;assert lo<=s+shift<hi
    v=finished.get((dev,s))
    if v is None:status='skipped' if (dev,s) in skips else 'missing'
    else:
     status='timely' if v<s+period else 'late'
     times.append((v-s)/1e6);sample.append((v-s)/1e6)
    counts[status]+=1;all_ok[j]+=int(status=='timely')
    tab(details,hz,dev,j,s,s+period,v or '-',status)
   tab(stats,hz,dev,600*hz,*(counts[k] for k in ('timely','late','skipped','missing')),*pct(times))
  print(hz,'plan',6000*hz,'timely',sum(all_ok.values()),'rounds',sum(x==10 for x in all_ok.values()),'ms',pct(sample))
  missing=total=reads=0;duration=[];start=None
  for r in map(json.loads,open(z/'energy-manager.slots')):
   if r[0] in ("decision","wait"):continue
   if r[0]=='begin':start=r[1];keys=r[2]
   elif r[0]=='end':
    assert start and len(keys)==len(r[4])
    if lo<=start<hi:
     reads+=1;missing+=r[4].count(None);total+=len(keys);duration.append((r[1]-start)/1e6)
    start=None
   else:raise RuntimeError(r)
  print(hz,'EM reads',reads,'keys',total,'nil',missing,'duration_ms',pct(duration))
