import ast,re,sys,json,csv,sqlite3,collections,bisect
from datetime import datetime
from pathlib import Path
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
db=sqlite3.connect(next(d.glob('ar360*.db')).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
assert db.execute('select distinct max_staleness_ms from serv_collector').fetchall()==[(500,)]
nil=collections.defaultdict(set)
for x in csv.reader(open(o/'redisgap.tsv'),delimiter='\t'):
 if x[6]=='NIL':nil[int(x[2])].add(tuple(x[4:6]))
data={}
for l in open(d/'diagnostic'):
 if not l.startswith("('redis'"):continue
 t=int(l.split(', ',2)[1])
 if any(abs(t-z)<1800000000 for z in nil):data[t]=l
times=sorted(data);cache={};counts=collections.Counter()
def get(i):
 if i not in cache:
  _,_,_,q=ast.literal_eval(data[times[i]])
  cache[i]={tuple(k.split(':')[-2:]):json.loads(v) for k,v in q if v}
 return cache[i]
with open(o/'expiry.tsv','w') as out:
 for t,roles in nil.items():
  i=times.index(t)
  for k in sorted(roles):
   a=next((get(j)[k] for j in range(i-1,-1,-1) if k in get(j)),{})
   b=next((get(j)[k] for j in range(i+1,len(times)) if k in get(j)),{})
   if not a:counts['no_previous']+=1;continue
   exp=int(datetime.fromisoformat(a['sample_time']).timestamp()*1000)+500
   delta=t//1000000-exp
   counts['expired' if delta>=0 else 'early']+=1
   print(t,*k,a['sample_time'],exp,delta,b.get('sample_time'),sep='\t',file=out)
print(counts)
