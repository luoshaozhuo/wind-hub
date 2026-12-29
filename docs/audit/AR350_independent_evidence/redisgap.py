import os,sys,ast,re,json,csv,collections
from pathlib import Path
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
gaps={int(x[0]):int(x[1]) for x in csv.reader(open(o/'missing.tsv'),delimiter='\t')}
reads={};slots={}
for l in open(d/'diagnostic'):
 if l.startswith("('redis'"):
  reads[int(l.split(', ',2)[1])]=l
  continue
 k=re.search("'slot_index': ([0-9]+)",l)
 if k and int(k[1]) in gaps:
  slots[int(k[1])]=set(map(int,re.findall(r'read_ns=(\d+)',l)))
with open(o/'redisgap.tsv','w') as f:
 for k,times in slots.items():
  for t in times:
   _,a,b,rows=ast.literal_eval(reads[t])
   c=collections.Counter()
   for key,v in rows:
    x=json.loads(v) if v else {}
    dev,role=key.split(':')[-2:]
    state=x.get('quality','NIL');c[state]+=1
    print(k,gaps[k],a,b,dev,role,state,x.get('value'),x.get('sample_time'),x.get('publish_time'),x.get('sample_id'),sep='\t',file=f)
   print(k,gaps[k],c)
