import json,sys,csv,collections,bisect,statistics,math
from pathlib import Path
d,o=map(Path,sys.argv[1:])
ports={int(p):dev for dev,p in map(str.split,open(Path(__file__).resolve().parents[1]/'baseline/ports'))}
with open(o/'pollwire.tsv','w') as f:
 print('Hz dev slot status start_deviation_ms duration_ms read_start read_end src_port tx fn send response rtt_ms',file=f)
 for hz in ('5','10'):
  z=d/('ar480hz'+hz);bounds={};diff=[]
  for row in map(json.loads,open(z/'collector.slots')):
   if row[0]=='scheduled':diff.append(row[2]-row[3])
   if row[0]=='done':bounds[row[1],row[4]]=row[2:4]
  shift=statistics.median_low(diff);calls=collections.defaultdict(list);responses=collections.defaultdict(list)
  for l in open(z/'b3/collector.frames'):
   if l.startswith('ready'):continue
   t,ip,a,b,seq,h=l.split();a,b,t=int(a),int(b),int(t)
   if max(a in ports,b in ports)==0 or len(h)<16:continue
   req=b in ports;dev=ports[b if req else a];k=(dev,a if req else b,h[:4],h[14:16])
   if req:calls[dev].append((t,k))
   else:responses[k].append(t)
  c=collections.Counter();v=collections.defaultdict(list)
  for dev in calls:calls[dev].sort()
  for row in csv.DictReader(open(o/'slots.tsv'),delimiter='\t'):
   if row['Hz']!=hz:continue
   dev=row['dev'];s=int(row['slot_mono_ns']);a,b=bounds.get((dev,s),(0,0));x=calls[dev]
   lo=bisect.bisect_left(x,(a,));hi=bisect.bisect_left(x,(b+1,))
   state=row['class'];c[state]+=1
   if lo==hi:print(hz,dev,s,state,'- -',a,b,'- - - - - -',file=f);c['no_call']+=1
   for t,k in x[lo:hi]:
    y=responses[k];i=bisect.bisect_left(y,t);end=y[i] if i<len(y) and y[i]<=b else 0
    rtt=(end-t)/1e6 if end else '-'
    c['no_end']+=not end
    if end:v[state,k[-1]].append(rtt)
    print(hz,dev,s,state,(a-shift-s)/1e6,(b-a)/1e6,a,b,*k[1:],t,end,rtt,file=f)
  print(hz,sorted(c.items()))
  for key,times in sorted(v.items()):
   times.sort();print(hz,*key,len(times),*[times[math.ceil(len(times)*p)-1] for p in [.5,.95,.99,1]])
