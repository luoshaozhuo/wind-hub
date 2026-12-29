from pathlib import Path
from datetime import datetime
import collections,csv,sys,gzip,math,json,bisect
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
def read(f):
 with (gzip.open(o/f,'rt') if f.endswith('.gz') else open(o/f)) as h:yield from csv.reader(h,delimiter='\t')
def ns(t):return round(datetime.fromisoformat(t).timestamp()*1000000)*1000
def dist(a):
 a.sort();return [len(a)]+[round(a[math.ceil(len(a)*p)-1],4) for p in (.5,.95,.99,1)]
s=collections.defaultdict(list);tot=collections.Counter();devs=collections.Counter();axes=collections.Counter()
def diff(k,a,b):
 if a and b:s[k].append((a-b)/1e6)
cmd={r[2]:r for r in read('commands.tsv')}
plan={r[6] for r in read('plan.tsv.gz') if r[6]!='-'}
strict={r[1]:r for r in read('strict.tsv.gz')}
samples=collections.defaultdict(list)
for i,dev,t,u,q in read('quality.tsv'):
 samples[dev].append(ns(t))
for v in samples.values():
 v.sort()
 for a,b in zip(v,v[1:]):
  diff('interval',b,a)
  for j in (150,200):tot['interval_ge'+str(j)]+=b-a>=j*1000000
a,b=[int((d/k).read_text()) for k in ('BEGIN','END')]
for role in ['energy-manager','commander']:
 for t,mono,cpu,ph,g in read(role+'.gc.gz'):
  if ph=='start':first=int(t)
  if ph=='stop' and a<=int(t)<b:diff(role+'GC',int(t),first)
for r in read('internal.tsv.gz'):
 x=json.loads(r[6])[0][1];diff('claim',x['claimed_monotonic']*1e9,x['due_monotonic']*1e9)
 tot['errors']+=len(x.get('errors',[]))
for r in read('chain.tsv.gz'):
 cid=r[0]
 if cid not in plan:continue
 c=cmd[cid];f=strict[cid];axis='Q' if 'reactive' in c[4] else 'P'
 w,h,g,rx,res,exp,k,install,emit,send,ret=map(int,r[2:13])
 final=ns(c[7])
 diff('wire',h,w);diff('accept_final',final,ns(c[6]));diff('wire_gateway',g,w);diff('gateway_dg',rx,g);diff('reserve_install',install,res);diff('install_emit',emit,install);diff('emit_send',send,emit);diff('send_update',ret,send);diff('response_final_'+axis,final,h);diff('window_'+axis,int(f[6])*1000,final)
 if f[7]=='linked':diff('feedback',int(f[9])*1000,final)
 else:
  devs[c[3]]+=1;axes[axis]+=1
  tot['short_window']+=int(f[6])*1000-final<100000000
  tot['unmatched_no_emit']+=not emit
  tot['unmatched_update_ge_upper']+=ret>=int(f[6])*1000
 tot['no_emit']+=not emit;tot['no_update']+=not ret;tot['no_install']+=not install;tot['late']+=bool(exp and install>=exp)
for e in map(json.loads,open(o/'exceptions.jsonl')):
 tot[e['reason']]+=1
out=dict(counts=tot,devices=devs,axes=axes,ms={k:dist(v) for k,v in s.items()})
(o/'path.json').write_text(json.dumps(out,indent=1)+'\n');print(d.name,tot,axes)
