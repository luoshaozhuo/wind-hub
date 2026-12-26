import gzip,collections,datetime,sys
from pathlib import Path
d=Path(__file__).resolve().parents[1]
t=int((d/'isolated.begin').read_text())
c=collections.Counter()
seen=set()
for line in gzip.open(d/'isolated.gz','rt'):
 _,s,dev,stamp,pub,names,quality,n,m=line.split()
 dt=datetime.datetime.fromisoformat(stamp)
 delta=int(dt.timestamp())*1000000000+dt.microsecond*1000-t
 if 0<=delta<120000000000:
  c[dev,tuple(sorted(set(quality)))]+=1
  seen.add((dev,delta//100000000))
print(len(seen),c)
