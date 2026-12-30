from collections import defaultdict,Counter
from pathlib import Path
import sys
d=Path(sys.argv[1])
print('window','axis','cycles','allocations','missing','cycle_or_range','device',sep='\t')
for name in 'b3 b4 C1 D1 D2 C2 B2 A2'.split():
 for a in 'pq':
  rows=defaultdict(set);times={}
  for cycle,t,dev,axis,v,inside in map(str.split,open(d/name/'plan.tsv')):
   if axis==a and inside=='1':
    i=int(cycle.split('-')[-1]);rows[i].add(dev);times[i]=int(t)
  n=sum(map(len,rows.values()))
  if n==3000:continue
  diff=3000-n
  for i in range(min(rows),max(rows)+1):
   for dev in sorted({'WTG_SIM%02d'%j for j in range(1,11)}-rows.get(i,set())):
    print(name,a,len(rows),n,3000-n,i,dev,sep='\t');diff-=1
  if diff:print(name,a,len(rows),n,3000-n,'unlocated',diff,sep='\t')
