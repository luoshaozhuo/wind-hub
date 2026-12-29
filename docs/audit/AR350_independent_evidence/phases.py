import sys,json,struct
from pathlib import Path
from datetime import datetime,timedelta
p=Path(sys.argv[1])
read=lambda f:json.loads(f.read_text())
dt=datetime.fromisoformat
period=timedelta(milliseconds=100)
for base in [p.parent,p]:
 for f in sorted(base.glob('storage-*.json')):
  j=read(f)
  rows=j['formal_rpc']['slot_samples']
  assert j['formal_rpc']['matched']==100 and rows==j['independent_tdengine']['slot_samples']
  print(base.name,j['generation_id'],j['level'],len(rows))
  if j['level']!='RAW':continue
  sql=read(base/(j['tag']+'-sql.json'))['response']['data']
  seen={dt(t):struct.unpack('>f',bytes.fromhex(b))[0] for d,k,t,b,q in sql if d==j['source_device'] and k==j['storage_point'] and q.startswith('55')}
  assert all(seen[dt(t)]==v for _,t,v,_ in rows)
  for us in [127,500,1000,5000,20000,50000,90000,99000]:
   left=dt(rows[0][0])-timedelta(microseconds=us)
   old=new=0
   for s,t,v,q in rows:
    s,t=dt(s),dt(t)
    assert abs(t-s)<=timedelta(milliseconds=20) and left<=s<left+period*100
    old+=left<=t<left+100*period
    new+=1
   print(us,old,new)
