import sys,json,datetime,bisect,collections,math
from pathlib import Path
root=Path(sys.argv[1])
def us(t):return round(datetime.datetime.fromisoformat(t).timestamp()*1e6)
cache={}
print('scene level endpoint generation time value quality prev_us next_us model_sequence delivery_sequence equal_side')
for p in sorted((root/'levels').glob('*/*failure.json')):
 d=json.loads(p.read_text());gen=d['generation_id'];key=(gen,d['source_device'],d['source_point'])
 if key not in cache:
  pair={}
  for role in ('model','delivery'):
   a={}
   for row in open(root/'gates/d12'/(gen+'-'+role+'.jsonl')):
    r=json.loads(row);assert r['generation_id']==gen
    for x in r['points']:
     if (x['device_id'],x['point_id'])==key[1:]:a[us(x['source_time'])]=(r['sequence'],x['value'])
   pair[role]=a
  cache[key]=pair
 m=cache[key]['model'];g=cache[key]['delivery'];timeline=sorted(m)
 for k in ['sql','rpc']:
  count=collections.Counter()
  for _,t,v,q in d['last_comparison'][k]['slot_samples']:
   a=us(t);i=bisect.bisect_right(timeline,a);assert 0<i<len(timeline)
   b,c=timeline[i-1:i+1]
   hits=[x for x in (b,c) if math.isclose(v,m[x][1],rel_tol=1e-6,abs_tol=.001)]
   side='both' if len(hits)==2 else 'none' if not hits else 'prev' if hits[0]==b else 'next'
   count[side]+=1
   x=hits[0] if len(hits)==1 else None
   print(p.parent.name,d['level'],k,gen,t,v,q,a-b,a-c,m[x][0] if x else '-',g[x][0] if x in g and g[x][1]==m[x][1] else '-',side)
  print('total',p.parent.name,d['level'],k,sorted(count.items()))
