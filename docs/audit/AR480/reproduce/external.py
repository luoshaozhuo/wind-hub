from pathlib import Path
import sys,struct,ast,bisect,collections,math,datetime
d=Path(sys.argv[1]);lo,hi=map(int,(d/'window').read_text().split())
def fp(v):return struct.pack('>f',float(v)).hex()
def axis(x):return 'mode' if 'inertia_mode' in x else 'inertia' if 'inertia_target' in x else 'q' if 'reactive' in x else 'p' if 'active' in x else x
def pools():return collections.defaultdict(list)
def rows(f):return (l.strip().split('\t') for l in open(d/(f+'.tsv')))
def packets(role):
 for l in open(d/(role+'.frames')):
  if l.startswith('ready'):continue
  t,ip,s,p,seq,b=l.split()
  yield int(t),s,int(p),seq,b
cmd=pools();dg=pools();wire=pools();fb=pools();sub={};g={};ack={};results=collections.Counter();dur=pools()
for l in open(d/'submits'):
 r=l.split()
 if len(r)>=7:sub[r[4]]=int(r[3])
for r in rows('commander'):
 if int(r[9]):cmd[r[2],axis(r[3])].append((int(r[5])*1000,r))
for dev,step,i,u,x,y,values in rows('data-generator'):
 for pt,v in ast.literal_eval(values).items():dg[dev,axis(pt)].append((int(u),int(x),int(y),step,fp(v),i))
for seq,dev,pt,t,q,v in rows('fb'):
 if q=='good' and v!='None':fb[dev,axis(pt)].append((round(datetime.datetime.fromisoformat(t).timestamp()*1e6)*1000,fp(v),seq))
for role in ['commander','gateway-g2']:
 for t,s,p,seq,b in packets(role):
  if b[14:16]!='10' or len(b) not in (24,34):continue
  port=p if len(b)==34 else int(s)
  k=port,s if len(b)==34 else str(p),b[:4],b[16:24]
  if len(b)==24:
   if role=='commander':ack[k]=t
  elif role=='gateway-g2':g[k]=t
  else:wire['WTG_SIM%02d'%(1 if p==15321 else p-15400),{'0001':'p','0005':'q','0008':'inertia','000a':'mode'}.get(b[16:20],b[16:20])].append((t,k,b[26:]))
for pool in [cmd,dg,wire,fb]:
 for r in pool.values():r.sort()
reservations=pools();replaced=set();postused=set()
for line in open(d.parent/'events'):
 r=line.split()
 if r[1]=='replace':replaced.add(r[2])
 if r[1]=='reserve':
  for pt,v in ast.literal_eval(' '.join(r[7:])).items():reservations[r[3],axis(pt)].append((int(r[5]),r[2],fp(v)))
for lst in reservations.values():lst.sort()
used=set();prior={};f=open(sys.argv[2],'w')
print('t_ns dev axis source_port seq tid bits delta_ns same accepted_ns submit_ns id final state send_ns gateway_ns ack_ns dg_received_ns step installed_ns feedback_ns cutoff_ns status legal_ns',file=f)
for t,s,p,seq,b in packets('gateway-g1'):
 if not (15020<=p<=15030 and lo<=t<hi and b[14:16] in {'10','06','05','0f'}):continue
 a={'a255':'p','a253':'q','a257':'inertia','a25d':'mode'}.get(b[16:20],b[16:20]);k=('WTG_SIM%02d'%(p-15020),a)
 bits=b[26:];prev,val=prior.get(k,(0,''));prior[k]=(t,bits)
 r=collections.Counter();r['request']=1;r['same']=int(val==bits);r['quick']=int(prev>0 and t-prev<100000000)
 data=[t,*k,s,seq,b[:4],bits,t-prev if prev else '-',int(val==bits)]
 if len(bits)==8:
  target=fp(int(bits,16)) if a=='mode' else fp(struct.unpack('>f',bytes.fromhex(bits))[0]*1000)
  for at,c in cmd[k][bisect.bisect_left(cmd[k],(t,)):]:
   if at-t>2e9:break
   if c[1] in used or fp(c[4])!=target:continue
   used.add(c[1]);r['admitted']=1;end=int(c[9])*1000
   st=sub.get(c[0],0);data.extend([at,st,c[1],end,c[10]])
   if st:r['submit']=1;dur[a,'to_submit'].append((st-t)/1e6)
   dur[a,'to_accept'].append((at-t)/1e6)
   j=bisect.bisect_left(wire[k],(at,))
   if j<len(wire[k]):
    sent,key,v=wire[k][j];v=fp(int(v,16)) if a=='mode' else v;arr=g.get(key,0);back=ack.get(key,0)
    if sent<=end and v==target:
     data.extend([sent,arr,back]);r['sent']=1;r['ack']=int(bool(back));r['late']=int(sent>=int(c[6])*1000)
     n=bisect.bisect_left(dg[k],(arr,));u=y=0;step='-'
     if n<len(dg[k]) and arr and dg[k][n][0]<=back and dg[k][n][4]==v:
      u,x,y,step,_,i=dg[k][n];r['installed']=1;r['expired']=int(y>=x)
      dur[a,'to_install'].append((y-t)/1e6)
      if n+1<len(dg[k]) and dg[k][n+1][3]==step:r['same_step']=1
     stop=min(end+2000000000,wire[k][j+1][0] if len(wire[k])>j+1 else end+2000000000)
     hit=0
     for obs,w,num in fb[k][bisect.bisect_left(fb[k],(end+1,)):]:
      if obs>=stop:break
      if v==w and (k,num) not in used:hit=obs;used.add((k,num));r['strict']=1;break
     legal=0
     if hit and hit<y:r['preinstall']=1
     if y:
      state='no_sample'
      for ob,w,num in fb[k][bisect.bisect_left(fb[k],(max(end,y)+1,)):]:
       if ob>=stop:break
       state='mismatch'
       if w==v and (k,num) not in postused:
        postused.add((k,num));state='post_install';legal=ob;break
     else:
      possible=reservations[k];ix=bisect.bisect_left(possible,(arr,))
      ids=[i for rr,i,val in possible[ix:bisect.bisect_left(possible,(back+1,))] if val==v]
      state='replaced' if len(ids)==1 and ids[0] in replaced else 'unknown'
     r[state]=1;data.extend([u,step,y,hit,stop,state,legal])
   break
 for label,count in r.items():results[a,label]+=count
 print(*data,file=f)
print(sorted(results.items()))
for k,v in sorted(dur.items()):
 v.sort();print(*k,len(v),*[v[math.ceil(p*len(v))-1] for p in (.5,.95,.99,1)])
