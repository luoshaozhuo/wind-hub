from pathlib import Path
import collections,bisect,datetime,sys,struct
d=Path(sys.argv[1])
for name in ('b3','b4','C1','D1','D2','C2','B2','A2'):
 z=d/name;acks=collections.defaultdict(list);requests={};samples=collections.defaultdict(list)
 lo,hi=map(int,(z/'window').read_text().split())
 used={(r[20],r[4]) for r in map(str.split,open(z/'joined.tsv')) if len(r)==21 and r[19].isdigit() and int(r[19])}
 for line in open(z/'collector.frames'):
  if line.startswith('ready'):continue
  t,ip,s,p,seq,b=line.split()
  if b[12:16]!='0104':continue
  if b[16:]=='00460028':requests[s,p,b[:4]]=int(t)
  if len(b)!=178 or b[16:18]!='50':continue
  port=int(s)
  if port!=15321 and not 15402<=port<=15410:continue
  dev='WTG_SIM%02d'%(1 if port==15321 else port-15400)
  if (p,s,b[:4]) in requests:acks[dev].append((int(t),requests.pop((p,s,b[:4])),b[138:146],b[146:154]))
 for line in open(z/'fb.tsv'):
  seq,dev,pt,t,q,val=line.split()
  ns=round(datetime.datetime.fromisoformat(t).timestamp()*1e6)*1000
  if q=='good':samples[dev,pt].append((ns,seq,struct.pack('>f',float(val)).hex()))
 c=collections.Counter()
 for (dev,pt),lst in samples.items():
  lst.sort();a=acks[dev];axis='p' if pt=='readback_active' else 'q'
  for i,(ns,seq,bits) in enumerate(lst[:-1]):
   if not lo<=ns<hi and (seq,axis) not in used:continue
   j=bisect.bisect_left(a,(ns,));k=bisect.bisect_left(a,(lst[i+1][0],))
   status='match' if k-j==1 and a[j][1]>=ns and a[j][2+(axis=='q')]==bits else 'unverified'
   c[status]+=1
   if (seq,axis) in used:c['used_'+status]+=1
 print(name,len(used),dict(c))
