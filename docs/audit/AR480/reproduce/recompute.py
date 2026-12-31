import ast,bisect,csv,datetime,struct,sys,collections,math
from pathlib import Path
z=Path(sys.argv[1])
lo,hi=map(int,(z/'window').read_text().split())
def rows(n):return csv.reader(open(z/(n+'.tsv')),delimiter='\t')
def fp(v):return struct.pack('>f',float(v)).hex()
def axis(s):return 'q' if 'reactive' in s else 'p'
def pools():return collections.defaultdict(list)
def wire(role):
 req={};ack={};w=pools()
 for line in open(z/(role+'.frames')):
  if line.startswith('ready'):continue
  t,ip,s,d,seq,b=line.split()
  if b[14:16]!='10' or len(b) not in (24,34):continue
  request=len(b)==34
  port=int(d if request else s)
  k=(port,s if request else d,b[:4],b[16:24])
  assert k not in (req if request else ack)
  if request:
   dev='WTG_SIM%02d'%(1 if port==15321 else port-15400)
   a={'0001':'p','0005':'q'}[b[16:20]]
   req[k]=(int(t),b[26:]);w[dev,a].append((int(t),k,b[26:]))
  else:ack[k]=int(t)
 print(role,'requests',len(req),'responses',len(ack),'unpaired',len(set(req)^set(ack)))
 return req,ack,w
rq,ack,w=wire('commander')
gw,ga,_=wire('gateway-g2')
print('request difference',len(set(rq)^set(gw)))
fb=pools();dg=pools();plan=pools();used=set();results=collections.Counter();metrics=pools()
for seq,dev,pt,t,q,v in rows('fb'):
 if q=='good' and v!='None':fb[dev,axis(pt)].append((round(datetime.datetime.fromisoformat(t).timestamp()*1e6),seq,fp(v)))
for dev,step,identity,recv,exp,install,values in rows('data-generator'):
 for pt,v in ast.literal_eval(values).items():dg[dev,axis(pt)].append((int(recv),int(exp),int(install),int(step),fp(v),identity))
for cyc,t,d,a,v,inside in rows('plan'):plan[d,a].append((int(t),cyc,float(v),int(inside)))
for pool in (fb,w,dg,plan):
 for l in pool.values():l.sort()
states=collections.Counter();terminal=pools()
for row in rows('commander'):
 states[row[-1]]+=1
 if int(row[-2]):terminal[row[2],axis(row[3])].append(row)
print(states)
with open(z/'joined.tsv','w') as out:
 print('cycle request cid device axis value received_us deadline_us terminal_us state send_ns gateway_ns ack_ns dg_recv_ns dg_exp_ns installed_ns step dg_id cutoff_us feedback_us seq',file=out)
 for k,pp in sorted(plan.items()):
  ww=w[k];dd=dg[k];tt=sorted(terminal[k],key=lambda r:int(r[5]))
  print(k,len(pp),len(tt),len(ww),len(dd),file=sys.stderr)
  matched={}
  for row in tt:
   target=int(row[0].split('-')[1])//1000
   idx=bisect.bisect_left(pp,(target,))
   hit=min(pp[max(0,idx-1):idx+1],key=lambda x:abs(x[0]-target))
   assert abs(hit[0]-target)<100000 and hit not in matched
   matched[hit]=row
  for entry in pp:
   stamp,cycle,value,inside=entry
   if entry not in matched:
    results['unmatched_inside' if inside else 'unmatched_outside']+=1
    print(cycle,*k,stamp,value,inside,'NO_ADMISSION',file=out)
    continue
   row=matched[entry]
   rid,cid,dev,pt,v,recv,deadline,dispatch,response,end,state=row
   assert abs(int(rid.split('-')[1])//1000-stamp)<100000
   if not inside:continue
   results['plans']+=1;results[state]+=1
   a,b=int(recv)*1000,int(end)*1000
   idx=bisect.bisect_left(ww,(a,))
   if idx==len(ww) or ww[idx][0]>b:
    results['unsent']+=1;print(cycle,*row,'unsent',file=out);continue
   send,key,bits=ww[idx]; assert fp(v)==bits and gw[key][1]==bits
   g=gw[key][0];resp=ack[key]
   results['sent']+=1
   metrics['wire_ms'].append((resp-send)/1e6)
   metrics['admit_send_ms'].append((send-a)/1e6)
   if send>=int(deadline)*1000:results['send_after']+=1
   j=bisect.bisect_left(dd,(g,))
   u=x=y=step=0;identity='-'
   if j<len(dd) and dd[j][0]<=resp and dd[j][4]==bits:
    u,x,y,step,_,identity=dd[j];results['installed']+=1
    if y>=int(deadline)*1000:results['cross']+=1
    if y>=x:results['expired']+=1
    if j+1<len(dd) and dd[j+1][3]==step:results['overwritten']+=1
    metrics['dg_ms'].append((y-u)/1e6)
   stop=min(b+2_000_000_000,ww[idx+1][0] if idx+1<len(ww) else b+2_000_000_000)
   hit=0;seq='-'
   for f,n,val in fb[k][bisect.bisect_left(fb[k],(int(end)+1,)):]:
    if f*1000>=stop:break
    if val==bits and (k,n) not in used:
     used.add((k,n));hit=f;seq=n;results['strict']+=1;metrics['feedback_ms'].append((f-int(end))/1000);break
   if not hit:results['miss']+=1
   print(cycle,rid,cid,dev,k[1],v,recv,deadline,end,state,send,g,resp,u,x,y,step,identity,stop/1000,hit,seq,file=out)
print(results)
for name,l in metrics.items():
 l.sort();print(name,len(l),*(l[math.ceil(p*len(l))-1] for p in (.5,.95,.99,1)))
