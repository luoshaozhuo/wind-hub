"""Bind a feedback observation to its one actual Collector invocation. Keep missing slots."""
import sys,struct,json,csv,collections,bisect,datetime
from pathlib import Path
root,out=map(Path,sys.argv[1:])
def key(dev,pt):return dev,'q' if 'reactive' in pt else 'p'
def bits(v):return struct.pack('>f',float(v)).hex()
print('Hz device axis planned in_time late300 late500 missing bad unmatched ambiguous')
for rate in ('5','10'):
 d=root/('ar480hz'+rate)
 ref=collections.defaultdict(list);samples=collections.defaultdict(list);by=collections.defaultdict(list)
 for r in map(str.split,open(d/'b3/commander.tsv')):
  if r[-1]=='ACCEPTED':ref[key(*r[2:4])].append((int(r[5]),bits(r[4])))
 for seq,dev,pt,t,q,v in map(str.split,open(d/'b3/fb.tsv')):
  samples[key(dev,pt)].append((round(datetime.datetime.fromisoformat(t).timestamp()*1e6),seq,q,v))
 intervals={}
 for r in map(json.loads,open(d/'collector.slots')):
  if r[0]=='done':intervals[r[1],r[4]]=r[2:4]
 for row in csv.DictReader(open(out/'slots.tsv'),delimiter='\t'):
  if row['Hz']==rate:by[row['dev']].append(row)
 for k in sorted(ref):
  dev,a=k;history=[];j=0;last={};obs=sorted(samples[k]);used=set();counts=collections.Counter()
  for t,v in sorted(ref[k]):
   if not history or history[-1][1]!=v:history.append((t,v))
  for row in by[dev]:
   lo,hi=intervals.get((dev,int(row['slot_mono_ns'])),(0,0))
   left=bisect.bisect_left(obs,((lo+999)//1000,));right=bisect.bisect_left(obs,(hi//1000+1,))
   if left==right:counts['missing']+=1;continue
   if right-left!=1:counts['ambiguous']+=1;continue
   t,seq,q,v=obs[left]
   assert seq not in used;used.add(seq)
   if q!='good' or v=='None':counts['bad']+=1;continue
   while j<len(history) and history[j][0]<=t:last[history[j][1]]=j;j+=1
   b=bits(v)
   if b not in last:counts['unmatched']+=1;continue
   n=last[b]+1;lag=0 if n>=j else t-history[n][0]
   counts['in_time' if lag<=300000 else 'late300' if lag<=500000 else 'late500']+=1
  assert sum(counts.values())==int(rate)*600
  print(rate,dev,a,len(by[dev]),*(counts[k] for k in 'in_time late300 late500 missing bad unmatched ambiguous'.split()))
