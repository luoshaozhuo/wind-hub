"""独立复算左闭右开计划槽并交叉核对冻结判据。"""
import collections,csv,gzip,math,sys,json
from pathlib import Path
from tests.e2e.reconcile import poll_acceptance
d=Path(sys.argv[1])
o=Path(__file__).parent/d.name
o.mkdir(exist_ok=True)
hz=int(d.name[1:-1]);period=10**9//hz
data=collections.defaultdict(list);keys={};source=collections.Counter();gc=[]
for l in (d/'witness/poll').open():
 a=l.split()
 if a[0]=='WINDOW':
  left,right=map(int,a[1:3])
  assert right-left==60000000000 and a[5]=='True'
  (o/'window').write_text(l)
 if a[0]=='READ':data[a[1]].append(a)
 if a[0]=='GC':gc.append(l)
(o/'gc.tsv').write_text(''.join(gc))
for l in (d/'grab').open():
 if l.startswith('J '):
  _,n,k,*_=l.split();keys[n]=k;source[k]+=1
assert set(data)=={f'WTG_SIM{i:02}' for i in range(1,11)}
result=[];rounds=collections.defaultdict(list)
def report(tag,values):
 good=sorted(x for x in values if isinstance(x,int))
 miss=0;longest=0
 for x in values:
  miss=miss+1 if not isinstance(x,int) or x>=period else 0
  longest=max(longest,miss)
 print(tag,len(values),sum(x>=period for x in good),values.count('skipped'),values.count('failed'),sum(x>=100000000 for x in good),longest,*[round(good[math.ceil(p*len(good))-1]/1e6,6) if good else None for p in (.5,.95,.99,.999,1)])
allrows=[];issues=collections.Counter();warm=0
for dev,arr in sorted(data.items()):
 seen={};skips=set()
 assert len({tuple(x[2:4]) for x in arr})==1
 for x in arr:
  slot=int(x[9])
  if slot in seen:issues['duplicate']+=1
  seen[slot]=x
  skips.update(slot-period*i for i in range(1,int(x[7])+1))
  warm+=slot<left
 base=int(arr[0][9]);start=base+math.ceil((left-base)/period)*period
 plan=list(range(start,right,period))
 assert len(plan)==60*hz
 issues['offphase']+=sum(left<=s<right and s not in plan for s in seen)
 values=[]
 for j,s in enumerate(plan):
  if s in skips and s in seen:issues['collision']+=1
  if s not in seen:
   if s not in skips:issues['missing']+=1
   val='skipped' if s in skips else 'unknown'
   allrows.append([dev,j,s,val])
  else:
   x=seen[s]
   val=int(x[10])-s if int(x[11])==75 else 'failed'
   if source[x[15]]!=1:issues['source']+=1
   if x[13]!=x[14]:issues['timestamp']+=1
   if x[12]!='75':issues['quality']+=1
   allrows.append([dev,j,s,val,*x[2:]])
  rounds[j].append(val);values.append(val)
 result.extend(values);report(dev,values)
with gzip.open(o/'slots.tsv.gz','wt') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(allrows)
report('rounds',[max(v) if all(type(x)==int for x in v) else 'failed' for v in rounds.values()])
report('overall',result)
print('warmup',warm,'issues',issues)
assert not issues['missing']
r=poll_acceptance(hz,600*hz,result)
assert r['timely']==sum(type(x)==int and x<period for x in result)
print(r)
query=[l.split() for l in (d/'queries').open()]
print('rpc',len(query),collections.Counter(x[-1] for x in query),query[0][2],max(int(x[2]) for x in query[1:]))
