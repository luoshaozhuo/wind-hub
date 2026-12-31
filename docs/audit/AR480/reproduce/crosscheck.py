from pathlib import Path
from collections import defaultdict,Counter
import sys,re,math
base=Path(sys.argv[1])
def pct(v):
 a=sorted(v)
 return [len(a)]+[a[math.ceil(len(a)*p)-1] for p in [.5,.95,.99,1]] if a else [0]
for mode in ('natural','delay'):
 r=base/'gates/out'/mode
 counts=Counter();timing=defaultdict(list)
 for row in r.open():
  a=row.split()
  if not a:continue
  if a[0]=='poll':
   counts['poll']+=1;counts['pulled']+=int(a[3]);timing['poll'].append((int(a[2])-int(a[1]))/1e6);timing['size'].append(int(a[3]))
  if a[0]=='saved':
   counts['pages']+=int(a[4]);counts['written_or_duplicate']+=int(a[3]);timing['write'].append((int(a[2])-int(a[1]))/1e6)
  if a[0]=='commit':t=int(a[1]);counts['attempts']+=1
  if a[0]=='confirmed':counts['confirmed']+=1;timing['broker'].append((int(a[1])-t)/1e6)
  if a[0]=='physical':print(mode,row.strip())
 print(mode,sorted(counts.items()))
 for k,v in sorted(timing.items()):print(mode,k,*pct(v))
for dataset in ('75normal','76normal','75pause','76pause'):
 c=Counter()
 for l in (base/'gates/out'/dataset).open():
  a=l.split()
  if len(a)>5 and a[1]=='read':
   c[a[0],'rounds']+=1;c[a[0],'nil']+=int(a[5])
 print(dataset,sorted(c.items()))
d=base/'ar480b'
offsets=defaultdict(list);stored=Counter()
for l in open(d/'recordscan.rows'):
 a=l.split()
 if a==['END']:continue
 if a[1]!='data-generator':continue
 if a[0]=='K':offsets[a[-1]].append(a[2])
 if a[0]=='T':stored[a[-1]]+=1
for k,v in sorted(offsets.items()):
 if len(v)>1:print('duplicate',k,v,stored[k])
print('DG distinct',len(offsets),len(stored),len(offsets.keys()^stored.keys()))
for f in ('storage1.log','storage2.log'):
 vals=defaultdict(list);seen=set()
 for l in open(d/f):
  m=re.search(r'decode_ms=([\d.]+) write_ms=([\d.]+) commit_ms=([\d.]+)',l)
  if m:
   for k,v in zip(['decode','write','commit'],m.groups()):vals[k].append(float(v))
 for k,v in sorted(vals.items()):print(f,k,'logged partition rows',*pct(v))
