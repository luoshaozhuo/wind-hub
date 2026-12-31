from collections import defaultdict,Counter
from datetime import datetime
from pathlib import Path
from bisect import bisect_right
import sys,struct,math
d=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
single=len(sys.argv)>3
hz=int(sys.argv[3]) if single else 10
def tab(f,*args):print(*args,sep='\t',file=f)
def ts(text):return round(datetime.fromisoformat(text).timestamp()*1e6)
def fp(v):return struct.pack('>f',float(v))
def key(dev,pt):return (dev,'q' if 'reactive' in pt else 'p')
def data(f):return map(str.split,open(f))
pages=defaultdict(dict);states={}
for t,g,pt,i,e in data(d/'pages'):
 pages[key('WTG_SIM01' if 'sim01' in g else g[3:],pt)][i]=ts(t)*1000
for r in data(d/'dgcheck'):
 if len(r)==6:states[r[3]]=r[4]
if (d/'events').exists():
 for t,s,i,*a in data(d/'events'):
  if s=='replace':states[i]='OVERWRITTEN'
  if s=='expired':states[i]='EXPIRED'
tot=Counter();bad=open(out/'exceptions.tsv','w');m=open(out/'axes.tsv','w');pct=open(out/'latency.tsv','w')
tab(m,'scene','Hz','device','axis','nominal','allocation_rows','missing','not_admitted','accepted','ack','installed','explicit_replace','unknown','unsent','strict','GOOD','lag_ok','unmatched','stable','stable_ok')
tab(pct,'scene','Hz','device','axis','ms','n','p50','p95','p99','max')
tab(bad,'scene','cycle','device','axis','command','reason','DG','send_ns','g2_ns','ack_ns','deadline_us','install_ns','P_ack_minus_Q_deadline_ms')
allmax=Counter()
for name,label in zip('b3 b4 C1 D1 D2 C2 B2 A2'.split(),'A1 B1 C1 D1 D2 C2 B2 A2'.split()):
 z=d/name
 if not (z/'joined.tsv').exists():continue
 lo,hi=map(int,(z/'window').read_text().split())
 targets=defaultdict(list);samples=defaultdict(list);cnt=defaultdict(Counter);meas=defaultdict(lambda:defaultdict(list))
 for cycle,t,dev,a,v,inside in data(z/'plan.tsv'):cnt[dev,a]['planned']+=int(inside)
 for r in data(z/'commander.tsv'):
  if r[-1]=='ACCEPTED':targets[key(*r[2:4])].append((int(r[5]),fp(r[4])))
 for seq,dev,pt,t,q,v in data(z/'fb.tsv'):
  if q=='good' and v!='None' and lo<=ts(t)*1000<hi:samples[key(dev,pt)].append((ts(t),fp(v)))
 pa={};seen=set()
 for r in list(data(z/'joined.tsv'))[1:]:
  if 'NO_ADMISSION' in r:
   if int(r[5]):cnt[r[1],r[2]]['not_admitted']+=1
   continue
  cyc,rid,cid,dev,a=r[:5];num=cyc.split('-')[-1];a=a if a in ('p','q') else key(dev,a)[1]
  k=(dev,a);c=cnt[k];c['accepted']+=1;v=meas[k];dl=int(r[7]);diag=[];i='-';send=g=ack=y=0;delta='-'
  if r[-1]=='unsent':
   diag.append(r[-2]);c['unsent']+=1
   if (dev,num) in pa:delta=(pa[dev,num]-dl*1000)/1e6
  else:
   send,g,ack,u,x,y=map(int,r[10:16]);i=r[17];hit=bool(int(r[19]));c['strict']+=hit;c['ack']+=1
   if a=='p':pa[dev,num]=ack
   v['wire'].append((ack-send)/1e6);v['admit_send'].append((send-int(r[6])*1000)/1e6);v['send_g2'].append((g-send)/1e6)
   if send>=dl*1000:c['late_send']+=1;diag.append('late_send')
   if ack>=dl*1000:c['late_ack']+=1;diag.append('late_ack')
   if y:
    c['installed']+=1;c['installed_hit' if hit else 'installed_miss']+=1
    v['dg'].append((y-u)/1e6)
    if y>=dl*1000:c['cross_'+a]+=1;diag.append('cross')
    if y>=x:c['expired']+=1;diag.append('expired')
   else:
    ids=[q for q,t in pages[k].items() if g<=t<=ack]
    if len(ids)==1:i=ids[0]
    if states.get(i)=='OVERWRITTEN':
     c['replace']+=1;c['replace_hit' if hit else 'replace_miss']+=1;diag.append('replaced')
    else:c['unknown']+=1;diag.append('unknown')
   if i!='-':
    assert i not in seen;seen.add(i)
    if i not in pages[k] and (d/'events').exists():c['missing_page']+=1
   if not hit:diag.append('miss')
  if diag:tab(bad,label,cyc,*k,cid,','.join(diag),i,send,g,ack,dl,y,delta)
 for k,c in sorted(cnt.items()):
  v=meas[k];obs=sorted(samples[k]);ref=[]
  for t,b in sorted(targets[k]):
   if not ref or ref[-1][1]!=b:ref.append((t,b))
  last={};j=0;c['good']=len(obs)
  for ix,(t,b) in enumerate(obs):
   if ix:v['gap'].append((t-obs[ix-1][0])/1000)
   while j<len(ref) and ref[j][0]<=t:last[ref[j][1]]=j;j+=1
   if b not in last:c['unmatched']+=1;continue
   n=last[b]+1;lag=0 if n>=j else (t-ref[n][0])/1000
   v['lag'].append(lag);c['ok']+=lag<=300
  for (t,b),(end,_) in zip(ref,ref[1:]+[(hi//1000,None)]):
   if lo<=t*1000 and t+500000<=min(end,hi//1000):
    c['stable']+=1
    first=next((s-t for s,val in obs if t<=s<end and val==b),10**12)
    c['stable_ok']+=first<=(400000 if hz==5 else 300000)
    if first<10**12:v['first'].append(first/1000)
  c['nominal']=(hi-lo)//200000000;c['missing']=c['nominal']-c['planned']
  tab(m,label,hz,*k,*(c[x] for x in 'nominal planned missing not_admitted accepted ack installed replace unknown unsent strict good ok unmatched stable stable_ok'.split()))
  for n,vec in sorted(v.items()):
   vec.sort();allmax[n]=max(allmax[n],vec[-1]);tab(pct,label,hz,*k,n,len(vec),*(vec[math.ceil(q*len(vec))-1] for q in (.5,.95,.99,1)))
  tot.update(c)
assert tot['nominal']==(60000 if single else 48000)
for x in ['late_send','expired','unknown','missing_page']:print('observed',x,tot[x])
for x,n in sorted(tot.items()):print(x,n)
for x,n in sorted(allmax.items()):print('max_ms',x,n)
for f in ['lagstop','lastlag']:
 if (d/f).exists():
  r=[x for x in data(d/f) if x[2]=='control_trace'];print(f,r[0][0],[x[5] for x in r],sum(int(x[6]) for x in r))
