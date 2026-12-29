"""仅使用已归档的脱敏证据，重算全场分母、时序及交叉统计。"""
import gzip,json,csv,collections
from pathlib import Path
root=Path(__file__).parent
def read(n):
 with (gzip.open(o/n,'rt') if n.endswith('.gz') else open(o/n)) as f:yield from csv.reader(f,delimiter='\t')
def obj(n):return json.loads((o/(n+'.json')).read_text())
for group in ['cold','healthy','blocked','reentry','matrix','stepb']:
 totals=collections.Counter();dev=collections.Counter();axes=collections.Counter()
 for o in sorted(root.iterdir()):
  if not (o/'path.json').exists() or not (o.name.startswith(group) or group=='matrix' and o.name!='stepb'):continue
  x=obj('result');p=obj('path');c=obj('age')['counts']
  totals.update(x);totals.update(c);totals.update(p['counts']);dev.update(p['devices']);axes.update(p['axes'])
  assert x['plan']==x['expected']+x.get('missing',0)
  assert x['accepted']==x['expected']+x.get('extra',0)
  plan={r[6] for r in read('plan.tsv.gz') if r[6]!='-'}
  assert len(plan)==x['accepted']
  late={r[0]:int(r[-1]) for r in read('next.tsv.gz')}
  exceptions={e['command'][2]:e for e in map(json.loads,(o/'exceptions.jsonl').open())}
  assert len(exceptions.keys()&plan)==x['unmatched']
  for cid in exceptions.keys()&plan:
   e=exceptions[cid];t,u=e['window'];v=late.get(cid,0)//1000
   totals['update_unknown']+=not v;totals['update_after_upper']+=v>=u
   totals['no_sample_after_update']+=bool(v and v<u and not any(a[0]>v for a in e['within']))
   totals['no_within']+=not e['within']
   totals['few_neighbors']+=min(len(e['before']),len(e['after']))<3 or len(e['neighbors'])<4
  if group!='matrix':print(o.name,*[x.get(k,0) for k in 'slot plan missing extra accepted paired success applied matched unmatched'.split()],c.get('NIL',0),p['counts'].get('unmatched_no_emit',0))
 print(group,dict(totals),dict(dev),dict(axes))
