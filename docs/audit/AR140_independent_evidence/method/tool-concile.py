import csv,json,sys,collections,hashlib
from pathlib import Path
def scan(p):
 rows=[l.split() for l in p.open() if l.startswith('K ')]
 assert list(p.open())[-1].startswith('END ')
 index={(r[1],r[2],r[3]):r for r in rows}
 assert len(index)==len(rows)
 return index
t=csv.writer(open('out/sink_reconciliation.tsv','w'),delimiter='\t',lineterminator='\n')
t.writerow('run delivery stream durable epoch sequence batch record digest sourceMatch status partition offset cluster_id topic_id'.split())
for w in sys.argv[1:]:
 f=Path('raw')/w;p=Path(next(f.open()).split()[0])
 src={int(l.split()[0]):l.split()[1] for l in open(p/'sources') if l[0].isdigit()}
 base=scan(p/'before');rows=scan(p/'after') if (p/'after').exists() else base
 assert all(rows.get(k)==r for k,r in base.items())
 byhash=collections.defaultdict(list)
 for r in rows.values():byhash[r[4]].append(r)
 c=collections.Counter()
 records=[json.loads(l[7:]) for l in f.open() if l.startswith('RECORD {')]
 print(w,p,len(src),len(base),len(rows),len(records))
 for r in records:
  k=r['sequence'];source=src.get(k)==r['batch_id'];assert source
  for f in [p/'before',p/'after']:
   if f.exists():assert json.loads(next(x for x in f.open() if x.startswith('EPOCH '))[6:])[r['topic']]==[r['cluster_id'],r['topic_id']]
  candidates=[a for a in byhash[r['sha256']] if a[1]==r['topic']]
  status='UNKNOWN';part=offset='-'
  if w in ('D','N') and k>int(next(l for l in f.open() if l.startswith('BROKER_OFFLINE_BEFORE_SOURCE')).split()[-1]):
   assert not candidates
   status='BROKER_OFFLINE_BEFORE_SOURCE'
  if len(candidates)==1:
   a=candidates[0]
   assert (a[1],a[5],a[6])==(r['topic'],r['batch_id'],r['record_id'])
   part,offset=a[2:4];status='HASH_POSITION_MATCH'
  c[status]+=1
  t.writerow([w,r['delivery'],r['stream'],r['durable'],r['source_epoch'],k,r['batch_id'],r['record_id'],r['sha256'],source,status,part,offset,r['cluster_id'],r['topic_id']])
 print(w,c)
