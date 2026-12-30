"""逐命令联结安装、输出批次与网关实际更新，保留未配对项。"""
from pathlib import Path
import csv,collections,json,sys,gzip,struct,bisect
from datetime import datetime
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
def read(f):
 with (gzip.open(o/f,'rt') if f.endswith('.gz') else open(o/f)) as s:yield from csv.reader(s,delimiter='\t')
def us(t):return round(datetime.fromisoformat(t).timestamp()*1000000)
calls={};installed={};emits={};back={};gw=collections.defaultdict(list);reuse=collections.defaultdict(set);steps=[];accept={}
for file in ('data-generator','gateway-g2'):
 for line in open(d/(file+'.clock')):
  t,p,fn,phase,*x=line.split();t=int(t)
  if fn in ('stub','_stub') and phase=='end':reuse[file].add(x[0])
  if fn=='update_inputs' and phase=='end':calls[x[0]]=list(map(int,[x[1],t,x[2],x[3]]))
  if fn=='submit' and phase=='start':accept[x[0]]=t
  if fn=='_install_inputs' and phase=='end':installed[int(x[0])]=t
  if fn=='_deliver' and phase=='start':
   step=int(x[0]);emits[step]=t;steps.append(step)
  if fn=='update' and phase=='start' and steps:back[step,x[0]]=t
  if fn=='UpdateVariables' and phase=='end':gw[x[0]].append(t)
plan={r[6] for r in read('plan.tsv.gz') if r[6]!='-'}
wire={r[0]:list(map(int,r[-2:])) for r in read('paired.tsv')}
match={r[0]:r for r in read('match.tsv')}
strict={r[1]:r for r in read('strict.tsv.gz')}
keys={r.split()[3]:r.split()[1] for r in open(d/'pages')}
series=collections.defaultdict(list);points={}
for line in open(d/'grab'):
 if line.startswith('P '):
  _,i,dev,t,finished,ids,q,*_=line.split()
  if dev.startswith('WTG_SIM'):points[i]=dev,us(t),ids.split(','),q,finished
 if line.startswith('A '):
  _,i,a=line.split(' ',2)
  if i not in points:continue
  dev,t,ids,q,u=points[i]
  for k,v in enumerate(json.loads(a)):
   if ids[k].startswith('readback_'):series[dev,ids[k]].append((t,i,v,q[k],u))
for v in series.values():v.sort()
cmd=collections.defaultdict(list)
for r in read('commands.tsv'):cmd[r[3],strict[r[2]][3]].append(r)
s=collections.Counter()
with gzip.open(o/'chain.tsv.gz','wt') as f,open(o/'exceptions.jsonl','w') as out:
 for key,rows in cmd.items():
  rows.sort(key=lambda x:us(x[6]));data=series[key]
  for j,r in enumerate(rows):
   cid=r[2];x=strict[cid];trace=match[cid][2];name=keys.get(trace)
   received,reserved,expiry,k=calls.get(trace,[0]*4);install=installed.get(k,0)
   sent=back.get((k,name),0);arr=gw.get(name,[]);l=bisect.bisect_left(arr,sent)
   returned=arr[l] if sent and l<len(arr) and arr[l]<emits.get(k+1,10**20) else 0
   if cid in plan:
    s['no_install']+=not install;s['expired_at_install']+=bool(expiry and install>expiry)
    s['no_output_link']+=not returned;s['step_diff']+=str(k)!=r[11]
   print(cid,trace,*wire.get(cid,[0,0]),accept.get(trace,0),received,reserved,expiry,k,install,emits.get(k,0),sent,returned,x[7],*x[8:],sep='\t',file=f)
   if cid not in plan or x[7]=='linked':continue
   t,u=map(int,x[5:7]);a=bisect.bisect_left(data,(t+1,));b=bisect.bisect_left(data,(u,))
   def same(q):return q[3]=='g' and q[2]!=None and struct.pack('>f',q[2])==struct.pack('>f',float(x[4]))
   before=data[max(0,a-3):a];after=data[b:b+3]
   reason='A' if cid not in wire else 'B' if trace not in accept else 'C' if not install or r[10]!='APPLIED' else 'G' if any(map(same,before)) else 'I' if any(map(same,after)) else 'H' if b>a else 'F' if before and after and after[0][0]-before[-1][0]>=150000 else 'K'
   s[reason]+=1
   print(json.dumps(dict(reason=reason,command=r,window=[t,u],before=before,within=data[a:b],after=after,neighbors=rows[max(j-2,0):j]+rows[j+1:j+3])),file=out)
print(s,'stubs',{k:len(v) for k,v in reuse.items()},'emits',len(steps),'missing_steps',sum(max(0,b-a-1) for a,b in zip(steps,steps[1:])))
