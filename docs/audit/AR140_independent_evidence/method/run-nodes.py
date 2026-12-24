import csv,collections,json,os,re
from pathlib import Path
from xml.etree import ElementTree as ET
d=Path(os.environ['d']);e=Path(os.environ['e'])
files={p.name:json.loads(p.read_bytes()) for p in (d/'nodesgold').glob('*.json')}
assert all(f['source']=='f34a52761e302c7e7ad47cb8a483c6e0f574bdf3' for f in files.values())
nodes=next(f['nodes'] for f in files.values() if f['collection'])
hist={i:[] for i in nodes}
for name,f in files.items():
 if f['collection']:continue
 for n,v in f['nodes'].items():hist[n].append((name,v))
lookup={(n.split('.py::')[0].replace('/','.')+'.'+n.split('.py::')[1].split('[')[0].replace('::','.'),n.partition('[')[2]):n for n in nodes}
skips=set()
for p in (d/'resultsgold').glob('*.xml'):
 for a in ET.parse(p).iter('testcase'):
  name=a.get('name');k=(a.get('classname')+'.'+name.split('[')[0],name.partition('[')[2])
  if k not in lookup:print('unmapped',k);continue
  n=lookup[k];v='PASS'
  for r in a:
   if r.tag=='skipped':v='SKIPPED';skips.add(n)
   if r.tag in ('failure','error'):v='BLOCKED' if 'BLOCKED:' in r.get('message','') else 'FAIL' if r.tag=='failure' else 'ERROR'
  hist[n].append((p.name,v))
c=collections.Counter();missing=collections.Counter()
with (e/'nodes.tsv').open('w') as f:
 print('nodeid\tresult\tobservations',file=f)
 for n,h in sorted(hist.items()):
  values={v for _,v in h}
  v=next((v for v in ['FAIL','ERROR','PASS','SKIPPED','BLOCKED'] if v in values),'NOT_RUN')
  if v=='NOT_RUN':missing[n.partition('::')[0]]+=1
  if ('fixedD2.xml','PASS') in h and all(k=='d2.xml' for k,s in h if s in ('FAIL','ERROR')):v='PASS'
  if v=='NOT_RUN' and ('wide_probe.py' in n or 'test_capacity.py' in n or 'test_storage_capacity_publisher' in n or 'batch_pipeline_load' in n or 'test_batch_throughput' in n):v='DEFERRED'
  c[v]+=1
  print(n,v,','.join(k+'='+s for k,s in h) or nodes[n],sep='\t',file=f)
print(c)
for k,v in missing.items():print(v,k)
