import math,sys,collections,pathlib
for w in [60,300]:
 rows=collections.defaultdict(list);write=[];snap=[];bad=0;count=0
 for line in open(pathlib.Path(sys.argv[1])/('gateway'+str(w))):
  op,t,k,v,dt=line.split();t=int(t);v=float(v)
  if op=='W':rows[k].append((t,v));write.append(int(dt));continue
  a=sorted(x for key,vals in rows.items() if k in ('global',key) for i,x in vals if i>t-w*20)
  if k=='global':snap.append(int(dt))
  bad+=a[math.ceil(.99*len(a))-1]!=v;count+=1
 def p(a):
  a.sort();return [a[math.ceil(n*len(a))-1] for n in [.5,.95,.99,1]]
 print(w,len(write),count,bad,'W_ns',p(write),'S_ns',p(snap))
