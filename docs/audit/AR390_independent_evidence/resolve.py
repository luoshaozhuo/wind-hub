"""仅在 EM 实测执行区间内有唯一新建请求且两侧均无重复归属时补证。"""
import ast,csv,sys,json,collections,bisect
from pathlib import Path
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
a,b,c=map(int,(d/'clock').read_text().split());offset=(a+c)//2-b
start,end=(int((d/f).read_text()) for f in ['BEGIN','END'])
keys={r[1] for r in csv.reader(open(o/'commands.tsv'),delimiter='\t')}
times=sorted((int(k.split('-')[1]),k) for k in keys)
seen=collections.defaultdict(set)
for l in open(d/'timing'):
 if '\tdecision\t' not in l:continue
 _,_,_,_,k,_,p=l.split('\t',6);x=json.loads(p)
 if 'slot_index' in x:seen[x['slot_index']].add(k)
assigned={k for ks in seen.values() for k in ks}
cnt=collections.Counter();extra=[]
with open(o/'bounds','w') as out:
 for l in open(d/'diagnostic'):
  if not l.startswith('(1') or "'slot_index':" not in l[:600]:continue
  t,_,payload=l.split(', ',2)
  x=ast.literal_eval(payload.split('}, ',1)[0]+'}')
  left=round(x['claimed_monotonic']*1e9)+offset;right=int(t[1:])
  due=round(x['due_monotonic']*1e9)+offset
  if not start<=due<end:continue
  slot=x['slot_index'];cnt['cycles']+=1
  if not l.rstrip().endswith(', [])'):cnt['error']+=1
  opts=times[bisect.bisect_left(times,(left,)):bisect.bisect_left(times,(right+1,))]
  print(slot,due,left,right,x['skipped_before'],int(not l.rstrip().endswith(', [])')),','.join(k for _,k in opts),sep='\t',file=out)
  if slot in seen:
   cnt['known']+=1;cnt['identical']+=set(k for _,k in opts)==seen[slot];continue
  if len(opts)!=1 or opts[0][1] in assigned:
   cnt['unresolved']+=1;continue
  key=opts[0][1];assigned.add(key);cnt['bounded']+=1
  extra.append((key,dict(x,decision='BOUNDED_BY_EM_EXECUTION')))
with open(o/'resolved','w') as f:
 for k,x in extra:print(k,json.dumps(x,separators=(',',':')),sep='\t',file=f)
print(cnt,'unique requests',len(keys),'unassigned incl warmup',len(keys-assigned))
