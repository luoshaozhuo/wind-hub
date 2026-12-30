"""按 EM 内部代次及计划时刻关联受理；分别保留旧回执和当槽决策。"""
import sys,csv,json,collections,gzip
from pathlib import Path
from datetime import datetime
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
a,b,c=map(int,(d/'clock').read_text().split());offset=(a+c)//2-b
start,end=(int((d/f).read_text()) for f in ['BEGIN','END'])
by=collections.defaultdict(list);cm=collections.defaultdict(list)
for line in (d/'timing').open():
 if not line.startswith('ready'):
  seq,at,sig,cycle,req,dev,payload=line.strip('\n').split('\t',6)
  x=json.loads(payload)
  if sig=='decision' and 'slot_index' in x:
   by[x['generation'],x['slot_index']].append((req,x))
for l in open(o/"resolved"):
 req,payload=l.split("\t");x=json.loads(payload);by[x["generation"],x["slot_index"]].append((req,x))
for row in csv.reader((o/'commands.tsv').open(),delimiter='\t'):cm[row[1]].append(row)
counts=collections.Counter();seen=set()
with gzip.open(o/'internal.tsv.gz','wt') as f:
 for key,v in sorted(by.items()):
  x=v[0][1];ts=round(x['due_monotonic']*1e9)+offset
  if not start<=ts<end:continue
  ix=(ts-start)//200000000
  want=2 if d.name.startswith('nine') else 6 if d.name in ['stepb','stationb'] else 18 if d.name.startswith('blocked') or d.name.startswith('reentry') and 30<=ix<60 else 20
  ids={r for r,_ in v if r!='-'}
  commands=[z for r in ids for z in cm[r]]
  counts['slots']+=1;counts['want']+=want;counts['accepted']+=len(commands)
  counts['skip']+=x['skipped_before'];counts['outside']+=sum(z[0]!='main' for z in commands)
  counts['decision-'+','.join(s['decision'] for _,s in v)]+=1
  counts['gap']+=want-len(commands)
  counts['expired']+=x['claimed_monotonic']>=x['deadline_monotonic']
  seen.update(ids)
  print(*key,ts,ix,want,len(commands),json.dumps(v,separators=(',',':')),','.join(z[2] for z in commands),sep='\t',file=f)
 counts['wall_only']=sum(z[0]=='main' for r,zs in cm.items() if r not in seen for z in zs)
print(d.name,dict(counts))
