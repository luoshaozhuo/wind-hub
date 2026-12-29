"""ACK 日志、消费者下界及逐键物理结果。下界不作为目标已写证明。"""
from pathlib import Path
import sys,sqlite3,hashlib,gzip,csv,collections,re
root=Path(sys.argv[1])
for m in sys.argv[2:]:
 d=root/m;o=Path(__file__).parent/m
 db=sqlite3.connect((d/('ar350'+m+'.db')).resolve().as_uri()+'?mode=ro',uri=True)
 routes={(t,l):'wh_'+hashlib.sha256(i.encode()).hexdigest()[:36] for i,t,l in db.execute("select id,collector_task_id,data_level from task_delivery where enabled=1 and retired=0 and delivery_mode!='realtime'")}
 streams={};ack=collections.defaultdict(list);broker={}
 with open(o/'consumers.tsv','w') as log:
  for line in open(d/'time'):
   phase,_=line.split()
   for row in open(d/('js.'+phase)):
    a=row.split()
    if len(a)==5 and a[1]=='explicit':
     print(phase,*a,file=log,sep='\t')
     if phase=='sealed':streams[a[0]]=tuple(map(int,a[2:]))
 subjects={x[1]:x[3].split('.')[-2] for x in (l.split() for l in open(d/'reread') if l.startswith('J '))}
 for line in open(d/'sink.final'):
  ma=re.search(r'AckSent stream=WH_HISTORY seq=(\d+) consumer=(\w+) attempt=(\d+)',line)
  if ma:ack[ma[1],ma[2]].append((line.split()[0],ma[3]))
  mb=re.search(r'Kafka confirmed topic=windhub-history partition=(\d+) base_offset=(\d+)',line)
  if mb:
   for i,digest in enumerate(line.strip().split('sha256=')[-1].split(',')):
    broker[mb[1]+':'+str(int(mb[2])+i)+':'+digest]=line.split()[0]
 c=collections.Counter();bad=collections.Counter()
 with gzip.open(o/'closed.tsv.gz','rt') as src,gzip.open(o/'ackproof.tsv.gz','wt') as dst:
  for row in csv.reader(src,delimiter='\t'):
   seq,l,a,k,s,t,_,_,locations=row
   name=routes[subjects[seq],l];pending,flight,floor=streams[name]
   sent=ack[seq,name];confirmed=int(seq)<=floor
   pos=[x for x in locations.split(',') if x]
   c[int(a),confirmed,int(k),int(s),int(t)]+=1
   if len(sent)!=int(a):bad['sent']+=1
   if len(pos)>1:bad['duplicate']+=1
   if any(z not in broker for z in pos):bad['no_direct_broker_log']+=1
   print(seq,l,name,subjects[seq],sent,confirmed,pending,flight,floor,locations,[broker.get(z) for z in pos],k,s,t,sep='\t',file=dst)
 print(m,c,bad)
