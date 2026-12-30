import sys,collections,csv
from pathlib import Path
base=Path(sys.argv[1])
for i,name in enumerate(('ar470b','ar470fix','ar470hz5','ar470hz10')):
 rows=collections.defaultdict(collections.Counter)
 for r in csv.DictReader((base/name/'axes.tsv').open(),delimiter='\t'):
  if not i and not rows:print('project','window',*list(r)[4:],sep='\t')
  rows[r['scene']].update({k:int(v) for k,v in list(r.items())[4:]})
 for k,c in rows.items():
  assert c['nominal']==c['missing']+c['accepted'] and c['ack']==c['installed']+c['explicit_replace']+c['unknown'] and c['accepted']==c['ack']+c['unsent']
  print(name,k,*c.values(),sep='\t')
