import json,sys,datetime,collections
from pathlib import Path
z=Path(sys.argv[1])
lo,hi=map(int,(z/'window').read_text().split())
c=collections.Counter()
with open(z/'plan.tsv','w') as f:
 for line in open(z/'watch'):
  if not line.startswith('{'):continue
  msg=json.loads(line);d=msg['data']
  a=d.get('allocation')
  if a:
   t=int(datetime.datetime.fromisoformat(a['snapshot_at']).timestamp()*1e6)
   axis=a['channel'][-1].lower()
   if 'allocations' not in a:print('empty',a['cycle_id'],t,inside)
   for x in a.get('allocations',[]):
    value=x.get(axis+'_set_'+('kw' if axis=='p' else 'kvar'),0)
    inside=lo<=t*1000<hi
    c[axis,inside,x.get('reason')]+=1
    print(a['cycle_id'],t,x['device_id'],axis,value,int(inside),sep='\t',file=f)
print(c)
