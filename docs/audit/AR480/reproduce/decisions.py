from pathlib import Path
import datetime,math,collections,json,sys
d,o=map(Path,sys.argv[1:])
def pct(a):
 a=sorted(a)
 return [round(a[math.ceil(p*len(a))-1],6) for p in (.5,.95,.99,1)] if a else []
with open(o/'decisions.tsv','w') as f:
 print('run window slot wake_ns snapshot_start_ns snapshot_end_ns unavailable execute_start_ns execute_end_ns due_ns skipped_before request reason prior_publish_tail_ms prior_wait_ms shift_ms snapshot_ms execute_ms',file=f)
 for run in ('ar480b','ar480hz5sig','ar480hz5','ar480hz10'):
  base=d/run;lastwait=prev=None;stats=collections.defaultdict(list);counts=collections.Counter()
  windows={z.parent.name:tuple(map(int,z.read_text().split())) for z in base.glob('*/window')}
  for r in map(json.loads,open(base/'energy-manager.slots')):
   if r[0]=='wait':lastwait=r[2];continue
   if r[0]!='decision':continue
   _,t,w,a,b,u,x,y,at,req,reason,s,miss=r
   due=round(s['due_monotonic']*1e9)
   loc=next((k for k,(l,h) in windows.items() if l<=at<h),'boundary')
   metrics=dict(tail=lastwait-prev if prev and lastwait and lastwait>=prev else None,wait=w-lastwait if lastwait else None,shift=w-due,snapshot=b-a if a and b else None,execute=y-x)
   prev=y
   values=[]
   for k,v in metrics.items():
    values.append(v/1e6 if v is not None else '-')
    if v is not None:stats[loc,k].append(v/1e6)
   counts[loc,'all']+=1;counts[loc,'skipped']+=s.get('skipped_before',0);counts[loc,'unavailable']+=int(u)
   print(run,loc,s['slot_index'],w,a,b,int(u),x,y,due,s.get('skipped_before',0),req or '-',reason,*values,file=f)
  print(run,sorted(counts.items()))
  for k,a in sorted(stats.items()):print(run,*k,len(a),*pct(a))
