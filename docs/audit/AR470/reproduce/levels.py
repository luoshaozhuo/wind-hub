import datetime,json,sys,math
from pathlib import Path
def stamp(s):return round(datetime.datetime.fromisoformat(s).timestamp()*1e6)
for p in sorted((Path(sys.argv[1])/'levels').glob('*/*failure.json')):
 d=json.loads(p.read_text());r=d['last_comparison']
 tag=r['tag'].rsplit('-',1)[0]
 originals=json.loads((p.parent/(tag+'-source.json')).read_text())
 source=[(stamp(o['time']),o['value']) for o in originals if o['device_id']==d['source_device'] and o['point_id']==d['source_point'] and o['quality']=='GOOD']
 for endpoint in ['sql','rpc']:
  observed=r[endpoint]['slot_samples'];used=set();hits=0
  for ideal,t,v,q in observed:
   a=stamp(t)
   choices=sorted((abs(a-s),i,a-s) for i,(s,value) in enumerate(source) if i not in used and math.isclose(v,value,rel_tol=.005,abs_tol=.001))
   delta='-';match=False
   if choices:
    err,i,delta=choices[0]
    if q=='GOOD' and err<=20000:used.add(i);hits+=1;match=True
   print(p.parent.name,d['level'],endpoint,ideal,t,v,q,delta,int(match))
  print('sum',p.parent.name,d['level'],endpoint,len(observed),hits,r[endpoint]['matched'])
  assert hits==r[endpoint]['matched']
