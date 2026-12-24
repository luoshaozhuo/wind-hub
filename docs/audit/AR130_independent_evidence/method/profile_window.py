import os,json,collections,csv,re,sqlite3
from pathlib import Path
d=Path(os.environ['d']);e=Path(os.environ['e'])
out=open(e/'signals.tsv','w');print('scene\tstage\tdevice\tsignal\tcount\tjsonl_bytes\tmax_per_utc_sec\tmarks',file=out)
slots=open(e/'slots.tsv','w');print('scene\tdevice\tbin100ms\tcount\tprevious_us\ttime_us\tgap_us',file=slots)
for w in ('B6','A'):
 p=d/(d/w).open().readline().split()[0]
 stats=collections.defaultdict(collections.Counter); rates=collections.defaultdict(collections.Counter)
 for line in (p/'tdread').open('rb'):
  a=json.loads(line);stage=a['stage']
  if not stage.endswith('_timing'):continue
  info=json.loads(a['value']['value_text'])
  key=stage,a['device_id'],a['signal_id']
  c=stats[key];c['records']+=1;c['bytes']+=len(line)
  rates[key][int(a['received_ns'])//10**9]+=1
  for k,v in info.items():
   if re.fullmatch(r'[GT]\d\d|callback_ns',k) and v:c[k]+=1
 for key,c in sorted(stats.items()):print(w,*key,c.pop('records'),c.pop('bytes'),max(rates[key].values()),json.dumps(c,sort_keys=True),sep='\t',file=out)
 start=int(next(l for l in (e/('quality'+w)).open() if l.startswith('WINDOW_US')).split()[1])
 db=sqlite3.connect((d/'tools'/(w+'normal.sqlite')).as_uri()+'?mode=ro',uri=True)
 for dev, in db.execute('select distinct d from pt'):
  ts=[v[0] for v in db.execute('select t from pt where d=? and t>=? and t<? order by i',(dev,start,start+600000000))]
  bins=collections.Counter((t-start)//100000 for t in ts)
  print(w,dev,len(ts),sum(not bins[i] for i in range(6000)),sum(n-1 for n in bins.values()),sum(y-x>300000 for x,y in zip(ts,ts[1:])))
  for x,y in zip(ts,ts[1:]):
   if y-x>150000:print(w,dev,(y-start)//100000,bins[(y-start)//100000],x,y,y-x,sep='\t',file=slots)
  for i in range(6000):
   if bins[i]!=1:print(w,dev,i,bins[i],'-','-','-',sep='\t',file=slots)
