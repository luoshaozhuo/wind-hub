import json,sys,collections,hashlib
from pathlib import Path
root=Path(sys.argv[1])
for m in ('rampa','stablea','stationa','stationb','stepa','stepb'):
 for f in [prefix+op for prefix in ['broad-','span-',''] for op in ('list','trial','again','persist')]:
  p=root/m/f
  if p.is_file() and p.stat().st_size:
   data=[]
   for line in p.read_text().splitlines():
    try:data.append(json.loads(line))
    except ValueError:data.append({"state":"NON_JSON"})
   print(m,f,len(data),collections.Counter(d.get('state') for d in data),hashlib.sha256(p.read_bytes()).hexdigest())
  else:print(m,f,'NO_QUERY')
