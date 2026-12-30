import ast,csv,collections,gzip,json,math,re,sys
from pathlib import Path
from datetime import datetime
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
start,end=[int((d/k).read_text()) for k in ['BEGIN','END']]
def ns(s):return round(datetime.fromisoformat(s).timestamp()*1e6)*1000
stats=collections.defaultdict(list);counts=collections.Counter()
def delta(k,x,y):
 if x and y:stats[k].append((x-y)/1e6)
ids={};finish={};cb={};wr={}
for l in open(d/'grab'):
 if l.startswith('J '):
  _,n,b,*_=l.split();ids[n]=b
 if l.startswith('P '):
  _,n,dev,t,u,*_=l.split();finish[ids[n]]=ns(u)
  if dev.startswith('WTG_SIM') and start<=ns(t)<end:delta('read',ns(u),ns(t))
for l in open(d/'sink.clock'):
 t,p,fn,ph,*x=l.split();t=int(t)
 if fn=='_on_message' and ph=='end':
  a=int(x[0]);cb[x[1]]=a,t
  if start<=a<end:delta('callback',t,a)
 elif fn=='write_batch':
  if ph=='start':w=t
  else:
   if start<=w<end:delta('redis_adapter',t,w)
   for key in set(x[1:3]):wr[key]=w,t
slots={int(r[1]):r[3] for r in csv.reader(gzip.open(o/'internal.tsv.gz','rt'),delimiter='\t')}
reads={}
with gzip.open(o/'inputs.tsv.gz','wt',compresslevel=2) as f:
 for l in open(d/'diagnostic'):
  if l.startswith("('redis'"):
   reads[int(l.split(', ',2)[1])]=l;continue
  z=re.search("'slot_index': ([0-9]+)",l)
  if not z or int(z[1]) not in slots:continue
  slot=int(z[1]);now=round(float(l.split(', ',2)[1])*1e9)
  times=set(map(int,re.findall(r'read_ns=(\d+)',l)))
  if not times:counts['no_trace']+=1
  if not l.rstrip().endswith(', [])'):counts['check_errors']+=1
  for t in sorted(times):
   _,a,b,rows=ast.literal_eval(reads[t])
   delta('mget',b,a);delta('post_read_to_now',now,b)
   for key,v in rows:
    x=json.loads(v) if v else {};dev,role=key.split(':')[-2:];q=x.get('quality','NIL');counts[q]+=1
    k=x.get('batch_id');s=ns(x['sample_time']) if x else 0;p=ns(x['publish_time']) if x else 0
    h=finish.get(k,0);c,e=cb.get(k,[0,0]);w,r=wr.get(k,[0,0])
    if s:
     delta('age',b,s);delta('age_now',now,s);delta('sample_publish',p,s);delta('publish_callback',c,p);delta('callback_queue',w,e);delta('ack_read',a,r)
     for i in range(100,501,100):counts['ge'+str(i)]+=b-s>=i*1000000
    print(slots[slot],slot,a,b,now,dev,role,q,x.get('value'),s,h,p,c,e,w,r,x.get('sample_id','-'),sep='\t',file=f)
def quant(a):
 a.sort();return [len(a)]+[round(a[math.ceil(len(a)*q)-1],4) for q in [.5,.95,.99,1]]
out=dict(counts=counts,ms={k:quant(v) for k,v in stats.items()})
(o/'age.json').write_text(json.dumps(out,indent=1)+'\n');print(d.name,out)
