from pathlib import Path
import sys,collections,datetime,ast,struct,bisect
d=Path(sys.argv[1]);out=Path(sys.argv[2])
gen=(d/'generation').read_text().strip()
def bit(v):return struct.pack('>f',float(v))
def axis(p):return 'q' if 'reactive' in p else 'p'
page={};reserved={};idx=collections.defaultdict(list);over={};expired=set()
for line in open(d/'pages'):
 t,g,p,i,e=line.split()
 assert i not in page
 page[i]=(round(datetime.datetime.fromisoformat(t).timestamp()*1e6),e,'WTG_SIM01' if 'sim01' in g else g[3:],axis(p))
for line in open(d/'events'):
 t,op,i,*args=line.split()
 if op=='replace':over[i]=args[0];continue
 if op=='expired':expired.add(i);continue
 assert op=='reserve' and i not in reserved
 dev,step,u,x=args[:4];(p,v),=ast.literal_eval(' '.join(args[4:])).items()
 reserved[i]=(dev,axis(p),int(step),int(u),int(x),v)
 idx[dev,axis(p)].append((int(u),i))
for a in idx.values():a.sort()
print('pages',len(page),'reservations',len(reserved),'without_page',len(reserved.keys()-page.keys()),'no_reservation',len(page.keys()-reserved.keys()),'expired',len(expired),'overwritten',len(over))
seen=set()
with open(out,'w') as f:
 print('window generation cycle cid device axis requestPort transaction address dispatch_us send_ns gateway_ns page_us event_id input_id receive_ns expiry_ns step install_ns g2_reply_ns ack_ns response_us terminal_us final replacement',file=f)
 for name in 'b3 b4 C1 D1 D2 C2 B2 A2'.split():
  z=d/name
  if not (z/'joined.tsv').exists():continue
  req={};reply={};states=collections.Counter()
  for line in open(z/'gateway-g2.frames'):
   if line.startswith('ready'):continue
   t,ip,s,p,seq,b=line.split()
   if b[14:16]!='10':continue
   if len(b)==34:req[int(t)]=(s,b[:4],b[16:20],p)
   if len(b)==24:reply[p,b[:4],b[16:20],s]=int(t)
  cmd={r[1]:r for r in map(str.split,open(z/'commander.tsv')) if int(r[9])}
  for row in list(open(z/'joined.tsv'))[1:]:
   r=row.split()
   if 'NO_ADMISSION' in r or 'unsent' in r:continue
   cycle,rid,cid,dev,a,val=r[:6];send,g,ack=map(int,r[10:13]);k=req[g];ans=reply[k]
   ids=idx[dev,a];j=bisect.bisect_left(ids,(g,));match=ids[j:bisect.bisect_left(ids,(ans+1,))]
   if len(match)!=1:states['UNLINKED']+=1;continue
   u,i=match[0];assert i not in seen;seen.add(i)
   dv,ax,step,u,x,v=reserved[i];assert bit(v)==bit(val)
   pt,event,gd,ga=page.get(i,(0,'-',dev,a));assert (dev,a)==(gd,ga)
   if r[17]!='-':
    assert i==r[17] and (u,x,step)==tuple(int(r[n]) for n in (13,14,16))
    final='INSTALLED'
   elif i in over:final='OVERWRITTEN'
   elif i in expired:final='EXPIRED'
   else:final='UNKNOWN'
   states[final]+=1
   print(name,gen,cycle,cid,dev,a,*k[:3],cmd[cid][7],send,g,pt,event,i,u,x,step,r[15],ans,ack,cmd[cid][8],r[8],final,over.get(i,'-'),file=f)
  print(name,sorted(states.items()))
