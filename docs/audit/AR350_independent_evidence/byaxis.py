import gzip,json,csv,collections
from pathlib import Path
p=Path(__file__).parent;s=collections.Counter()
with (p/'axis.tsv').open('w') as f:
 for d in sorted(p.iterdir()):
  if not d.name.startswith(('healthy','cold','blocked','reentry')) or not d.is_dir():continue
  req=collections.defaultdict(list)
  for r in csv.reader(open(d/'commands.tsv'),delimiter='\t'):
   req[r[1]].append((r[3],'Q' if 'reactive' in r[4] else 'P'))
  nil={(r[0],r[4]) for r in csv.reader(open(d/'redisgap.tsv'),delimiter='\t') if r[6]=='NIL'} if (d/'redisgap.tsv').exists() else set()
  trace={(r[0],r[3]):r[5] for r in csv.reader(open(d/'missing.tsv'),delimiter='\t')}
  for row in csv.reader(gzip.open(d/'internal.tsv.gz','rt'),delimiter='\t'):
   k=row[1]; ix=int(row[3]); expected=collections.Counter((f'WTG_SIM{i:02d}',ch) for i in range(1,1+int(row[4])//2) for ch in 'PQ')
   actual=collections.Counter(x for rid in {r[0] for r in json.loads(row[6])} for x in req[rid])
   assert sum(actual.values())==int(row[5])
   for tag,diff in [('missing',expected-actual),('extra',actual-expected)]:
    for dev,ch in diff.elements():
     state='NIL' if (k,dev) in nil else trace.get((k,dev),'') or 'OTHER'
     s[tag,'NIL' if state=='NIL' else 'NO_TRACE' if state=='NO_TRACE' else 'other']+=1
     print(d.name,k,ix,row[2],tag,dev,ch,state,sep='\t',file=f)
print(s)
