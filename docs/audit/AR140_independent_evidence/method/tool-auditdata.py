from pathlib import Path
import sqlite3,datetime,sys,re,json,collections,math,csv,statistics
w=sys.argv[1];out=Path('out');out.mkdir(exist_ok=True)
log=Path('raw')/w;p=Path(next(log.open()).split()[0])
def tab(k,h):
 t=csv.writer((out/(w+k+'.tsv')).open('w'),delimiter='\t',lineterminator='\n');t.writerow(h.split());return t.writerow
def us(x):return round(datetime.datetime.fromisoformat(x).timestamp()*1e6)
db=sqlite3.connect(Path.cwd()/(w+'normal.sqlite'))
db.executescript('''pragma cache_size=-12000;pragma temp_store=file;
create table j(i int,b text,d text);
create table pt(i int,d text,t int,n text,q text,m int);
create table k(topic text,p int,o int,h text,d text,layer text,b text,t int,ms int,r text);
create table pub(i int,b text);
create table ack(i int,c text,n int);
create table conf(topic text,p int,o int,h text);''')
start=round(float(next(l for l in log.open() if l.startswith('BEGIN ')).split()[1])*1e6)
for l in (p/'grab').open():
 a=l.split()
 if not a:continue
 if a[0]=='J':db.execute('insert into j values (?,?,?)',(a[1],a[2],a[3].split('.')[-1]))
 if a[0]=='P':db.execute('insert into pt values (?,?,?,?,?,?)',(a[1],a[2],us(a[3]),a[5],a[6],a[8]))
 if a[0]=='K':db.execute('insert into k values (?,?,?,?,?,?,?,?,?,?)',(*a[1:8],us(a[8]),*a[9:]))
 if a[0] in ('CAPTURE','JEND','KEND','END'):print(l.strip())
for l in (p/'collector-reliable.stream').open():
 if m:=re.search(r'PubAck batch=(\w+) stream=WH_HISTORY seq=(\d+)',l):db.execute('insert into pub values(?,?)',(m[2],m[1]))
for l in (p/'sink.stream').open():
 if m:=re.search(r'AckSync stream=WH_HISTORY seq=(\d+) consumer=(\w+) attempt=(\d+)',l):db.execute('insert into ack values(?,?,?)',m.groups())
 if m:=re.search(r'confirmed topic=(\S+) partition=(\d+) base_offset=(\d+) sha256=([0-9a-f,]+)',l):
  for n,h in enumerate(m[4].split(',')):db.execute('insert into conf values(?,?,?,?)',(m[1],m[2],int(m[3])+n,h))
for table,keys in [('j','i'),('pt','i'),('k','b'),('ack','i'),('pub','i'),('conf','topic,p,o'),('j','b')]:db.execute(f'create index {table}{keys[0]} on {table}({keys})')
db.commit()
end=min(start+round(max(float(l.split()[1]) for l in log.open() if l.startswith('WINDOW '))*1e6),start+600000000,db.execute('select min(last) from (select max(t) last from pt group by d)').fetchone()[0]+1)
print('WINDOW_US',start,end,end-start)
points=tab('points','device point theoretical600 actual unique good notCollected bad uncertain missing600 duplicate reverse p50 p95 p99 max clockMismatch')
def q(v):
 v.sort();return [v[math.ceil(x*len(v))-1] for x in (.5,.95,.99,1)] if v else [None]*4
for d, in db.execute('select distinct d from pt'):
 ts=[];qual=collections.defaultdict(collections.Counter);mismatch=0;names=None
 for t,n,s,m in db.execute('select t,n,q,m from pt where d=? and t>=? and t<? order by i',(d,start,end)):
  ts.append(t);mismatch+=m
  for name,c in zip(n.split(','),s,strict=True):qual[name][c]+=1
  if names is None:names=set(n.split(','))
  assert names==set(n.split(','))
 u=sorted(set(ts));gaps=q([y-x for x,y in zip(u,u[1:])]);reverse=sum(y<x for x,y in zip(ts,ts[1:]))
 for name,c in qual.items():points([d,name,6000,len(ts),len(u),*(c[x] for x in 'gnbu'),6000-len(u),len(ts)-len(u),reverse,*gaps,mismatch])
 print(d,len(qual),len(ts),gaps,collections.Counter(tuple(c[x] for x in 'gnbu') for c in qual.values()))
batch=tab('batch','seq batch device pubMatches ackCount durableCount maxAttempt kafkaRecords historyProtocol historyBusiness evaluationBusiness matchedHashes distinctIDs')
stats=collections.Counter()
for row in db.execute("""select j.i,j.b,j.d,(select count(*) from pub where pub.i=j.i and pub.b=j.b),(select count(*) from ack where ack.i=j.i),(select count(distinct c) from ack where ack.i=j.i),(select max(n) from ack where ack.i=j.i),count(k.b),sum(k.topic='windhub-history' and k.layer='protocol' and k.d=j.d),sum(k.topic='windhub-history' and k.layer='business' and k.d=j.d),sum(k.topic='windhub-evaluation' and k.layer='business' and k.d=j.d),sum(exists(select 1 from conf where conf.topic=k.topic and conf.p=k.p and conf.o=k.o and conf.h=k.h)),count(distinct k.topic||k.r) from pt join j using(i) left join k on j.b=k.b where pt.t>=? and pt.t<? group by j.i order by j.i""",(start,end)):
 batch(row);stats[row[3:]]+=1
print('BATCH',stats)
for query in ['select count(*),count(distinct i),count(distinct b),max(i) from j','select count(*) from k left join j using(b) where j.i is null','select count(*) from (select 1 from k group by topic,p,o having count(*)<>1)','select count(*) from k where t>=? and t<?','select c,count(*),max(n) from ack group by c']:
 print(query,db.execute(query,(start,end) if '?' in query else ()).fetchall())
age=tab('age','topic layer device count p50 p95 p99 max over1s')
for a in db.execute('select distinct topic,layer,d from k'):
 v=[r[0] for r in db.execute('select ms*1000-t from k where topic=? and layer=? and d=? and t>=? and t<?',(*a,start,end))]
 age([*a,len(v),*q(v),sum(x>1000000 for x in v)])
