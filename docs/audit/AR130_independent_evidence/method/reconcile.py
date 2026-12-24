import collections,sys,hashlib,json,csv
from pathlib import Path
from contracts import storage_service_pb2 as pb
from google.protobuf.json_format import ParseDict
p=Path(sys.argv[1]); w=sys.argv[2]; folder=Path(sys.argv[3])
k={}; dup=bad=0;stats=collections.Counter();seen=set(); extra=0
for l in (p/'kread').open():
 a=l.split()
 if a[0]=='END':print(l.strip());continue
 if a[6] in k:dup+=1
 k[a[6]]=a[7]
controls={}
for f in folder.glob(w+'*control.tsv'):
 for row in csv.DictReader(f.open(),delimiter='\t'):controls[row['command']]=row
bindings=collections.Counter()
sizes=collections.Counter()
for l in (p/'tdread').open():
 a=json.loads(l); stage=a['stage'];stats[stage]+=1
 if stage.endswith('_timing'):
  key=a['evidence_id']
  if key in seen:dup+=1
  seen.add(key)
  raw=ParseDict(a,pb.ControlRecord()).SerializeToString(deterministic=True)
  sizes[stage]+=len(raw)
  if key not in k:extra+=1
  elif hashlib.sha256(raw).hexdigest()!=k[key]:bad+=1
  if stage=='em_timing' and a['signal_id']=='binding':
   cmd=a.get('command_id');row=controls.get(cmd)
   if row and (a['device_id'],a['cycle_id'],a['request_id'])==(row['device'],row['cycle'],row['request']):bindings[cmd]+=1
print('stats',stats,'protobuf_bytes',sizes)
print('Kafka',len(k),'TD',len(seen),'missing',len(k.keys()-seen),'extra',extra,'bad',bad,'duplicates',dup)
print('independent binding match',collections.Counter(bindings[i] for i in controls))
