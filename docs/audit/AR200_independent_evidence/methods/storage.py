"""Recompute official steady rates separately from diagnostic producer-to-ack timings."""
import json, math, sys, statistics
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parents[1]
j=json.loads((root/'baseline.json').read_text())
a,b=j['samples'][1],j['samples'][-3]
assert j['target']==dict(devices=30,points=500,hz=10,seconds=600)
for k in ('persisted','backlog','buffer'):
 rate=(b[k]-a[k])/(b['t']-a['t'])
 assert abs(j['steady_rates'][k]-rate)<1e-7
 print('formal',k,rate,sep='\t')
print('formal','ack',j['final_committed'],j['final'],j['drain_seconds'],sep='\t')
if len(sys.argv)==1: sys.exit()
d=Path(sys.argv[1])
sends,samples,final,committed=json.loads((d/'sends.json').read_text())
s=json.loads((d/'stages.json').read_text())
start={(t,device):stamp for t,device,stamp,_ in sends}
sizes={(t,device):size for t,device,_,size in sends}
def line(name,x):
 if not x:return
 x=sorted(x)
 print(name,len(x),*(round(v,5) for v in [sum(x),statistics.mean(x),*[x[math.ceil(len(x)*q)-1] for q in (.5,.95,.99,1)]]),sep='\t')
print('diagnostic','N','sum','mean','P50','P95','P99','max',sep='\t')
for key,events in sorted(s.items()):
 if key not in ('writes','resources'):line(key+'_ms',[(b-a)/1e6 for a,b in events])
line('records',[len(w) for a,b,w in s['writes']])
line('wire_bytes',[sum(sizes[tuple(i)] for i in w) for a,b,w in s['writes']])
line('send_to_write_start_ms',[(a-start[tuple(i)])/1e6 for a,b,w in s['writes'] for i in w])
line('send_to_write_return_ms',[(b-start[tuple(i)])/1e6 for a,b,w in s['writes'] for i in w])
observed=Counter(tuple(i) for a,b,w in s['writes'] for i in w)
print('diag coverage',len(start),len(observed),sum(observed.values()),final,committed,sep='\t')
concurrency=peak=0
for t,inc in sorted((t,inc) for a,b,w in s['writes'] for t,inc in [(a,1),(b,-1)]):
 concurrency+=inc
 peak=max(peak,concurrency)
print('peak adapter concurrency',peak,sep='\t')
cpu=[];busy=[]
for (a,hz,c0,_,t0),(b,_,c1,_,t1) in zip(s['resources'],s['resources'][1:]):
 cpu.append((c1-c0)*100/(b-a))
 busy.append(max((ticks-dict(t0).get(k,ticks))*1e11/hz/(b-a) for k,ticks in t1))
line('CPU_percent_of_one_core',cpu)
line('busiest_thread_percent',busy)
line('process_RSS_MiB',[r[3]/1048576 for r in s['resources']])
