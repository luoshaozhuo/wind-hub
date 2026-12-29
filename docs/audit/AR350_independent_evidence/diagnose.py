import re,sys,json,csv,gzip,collections
from pathlib import Path
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
by=collections.defaultdict(list)
for r in csv.reader(open(o/'commands.tsv'),delimiter='\t'):by[r[1]].append((r[3],r[4]))
typical=collections.Counter();look={}
for r in csv.reader(gzip.open(o/'internal.tsv.gz','rt'),delimiter='\t'):
 records=json.loads(r[6]); k=int(r[1])
 plan=[pair for req in set(q for q,v in records) for pair in by[req]]
 if len(plan)==int(r[4]):typical.update(plan)
 look[k]=(r,plan)
inputs={};modes=collections.Counter()
for line in open(d/'diagnostic'):
 key=re.search("'slot_index': ([0-9]+)",line)
 if not key or int(key[1]) not in look:continue
 k=int(key[1])
 roles=set(re.findall(r"\('([^']*)', '([^']+)'\): Sample\(",line))
 if not roles:continue
 modes.update(roles);inputs[k]=(roles,line)
with open(o/'missing.tsv','w') as out:
 for k,(r,pairs) in sorted(look.items()):
  if int(r[4])==len(pairs):continue
  roles,line=inputs.get(k,(set(),''))
  for dev,point in sorted(set(typical)-set(pairs)):
   missing=sorted(j for i,j in modes if i==dev and (i,j) not in roles)
   print(k,r[3],r[2],dev,point,','.join(missing) if line else 'NO_TRACE',sep='\t',file=out)
print(len(inputs),len(look))
