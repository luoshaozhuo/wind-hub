from collections import defaultdict,Counter
from pathlib import Path
import json,sys,math,datetime
d=Path(sys.argv[1]);out=Path(sys.argv[2]);f=open(d/'reads');keys=next(f).split()[1:]
window=d/('field' if (d/'field').exists() else 'b3')/'window';lo,hi=map(int,window.read_text().split())
def ts(s):return round(datetime.datetime.fromisoformat(s).timestamp()*1e6)*1000
def pct(a):
 a.sort();return [len(a)]+[round(a[math.ceil(p*len(a))-1],6) for p in (.5,.95,.99,1)] if a else [0]
delta=defaultdict(list);stat=Counter();events=Counter();batches={};q={};w={};prev=0
for r in map(json.loads,open(d/'sink.times')):
 op=r[0];events[op]+=1
 if op=='in':
  _,dev,b,s,p,t,h=r
  batches[b]=[ts(s),ts(p),t,h]
 elif op=='route' and r[1] in batches:batches[r[1]].append(r[2])
 elif op=='take':q[r[2]]=r[1]
 elif op=='write':
  _,start,end,i,values=r
  if not lo<=start<hi:continue
  size=sum(len(v) for v in values.values());stat['max_batch']=max(stat['max_batch'],size)
  delta['write_ack'].append((end-start)/1e6)
  if prev:delta['previous_ack_to_write'].append((start-prev)/1e6)
  prev=end
  for b,items in values.items():
   if len(batches.get(b,[]))!=5:stat['unresolved']+=1;continue
   s,p,t,h,route=batches[b]
   for k,x,y in [('source_publish',s,p),('publish_nats',p,t),('nats_decode',t,h),('decode_routed',h,route),('route_write',route,start),('source_write_lower',s,start),('source_ack_upper',s,end)]:
    delta[k].append((y-x)/1e6)
   if i in q and q[i]>=route and q[i]<=start:
    delta['route_take'].append((q[i]-route)/1e6);delta['take_write'].append((start-q[i])/1e6)
   else:stat['no_dequeue_observation']+=1
   for pt,result in items:
    stat['redis_'+str(result)]+=1
    if result in (1,2):w[b,pt]=(start,end)
print('keys',len(keys),'events',events,'write',stat)
stat=Counter();gaps=Counter();req=open(out/'rounds.tsv','w')
selected=[not k.endswith(':wtg_wind_speed_avg_60s') for k in keys]
print('selected',sum(selected))
for i,line in enumerate(f):
 n,t,end,a,b,c,h,meta,data=line.split();assert int(n)==i
 t=int(t);end=int(end);left=int(a)*10**9+int(b)*1000;right=int(c)*10**9+int(h)*1000
 delta['round_shift'].append((t-lo-i*200000000)/1e6);delta['read'].append((end-t)/1e6)
 m={j:(b,ts(s)) for b,(j,s,p) in json.loads(meta).items()};nil=0
 for k,v,take in zip(keys,data.split(','),selected,strict=True):
  stat['all']+=1;stat['selected']+=take
  if v.startswith('nil:'):
   gaps[k]+=1;stat['nil']+=1;stat['selected_nil']+=take;nil+=1;continue
  j,ttl,quality=v.split(':');bid,source=m[int(j)];stat[quality]+=1
  delta['age_at_request'].append((t-source)/1e6)
  delta['age_at_end'].append((end-source)/1e6)
  exp=source//1000000*1000000+500000000
  if exp<=left:stat['expired_before_server_time']+=1
  if not left-2000000<=exp-int(ttl)*1000000<=right+2000000:stat['pttl_discrepancy']+=1
  bound=w.get((bid,k.rsplit(':',1)[1]))
  if bound and bound[0]<=right:stat['linked']+=1
 print(i,t,end,left,right,nil,sep='\t',file=req)
print('independent',i+1,stat,'affected_keys',len(gaps))
if (d/'energy-manager.slots').exists():
 counts=Counter()
 with open(out/'em.nil','w') as g:
  for r in map(json.loads,open(d/'energy-manager.slots')):
   if r[0]=='begin':start=r[1];em=r[2]
   elif r[0]=='end' and lo<=start<hi:
    counts['rounds']+=1
    for key,v in zip(em,r[4],strict=True):
     counts['all']+=1
     if v is None:counts['nil']+=1;print(start,r[1],key,file=g)
     else:counts[v['quality']]+=1;delta['em_age'].append((r[1]-ts(v['sample_time']))/1e6)
   elif r[0]=='error':counts['instrument_error']+=1
 print('em',counts)
for k,v in sorted(delta.items()):print(k,*pct(v))
