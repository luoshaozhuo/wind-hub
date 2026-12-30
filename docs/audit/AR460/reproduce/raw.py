from pathlib import Path
from collections import Counter
from datetime import datetime
import sys
d=Path(sys.argv[1])
a=Counter()
for n,line in enumerate(open(d/'nats.raw'),1):
 seq,b=line.split();assert int(seq)==n;a[b]+=1
assert len(a)==sum(a.values())
b=Counter();c=Counter();k=Counter();seqs=Counter()
for line in open(d/'kafka.raw'):
 if line.startswith('KEND'):continue
 tag,topic,p,seq,digest,dev,level,batch,t,ts,rid=line.split()
 assert int(seq)==seqs[p];seqs[p]+=1
 (b if level=='protocol' else c)[batch]+=1
 k[dev,round(datetime.fromisoformat(t).timestamp()*1e6)]+=1
td=Counter();tables=Counter()
for line in open(d/'td.raw'):
 tb,t=line.split();td[tb[3:].rsplit('_',1)[0].upper(),int(t)]+=1
 tables[tb]+=1
print('NATS unique',len(a),'protocol',sum(b.values()),'business',sum(c.values()),'Kafka offsets',seqs,'td rows',sum(td.values()),'tables',len(tables))
print('NATS minus protocol',sum((a-b).values()),'reverse',sum((b-a).values()),'NATS minus business',sum((a-c).values()),'reverse',sum((c-a).values()))
print('device+time multiplicity Kafka minus TD',sum((k-td).values()),'reverse',sum((td-k).values()))
