import re,sys,time,taosws,uuid,collections
from pathlib import Path
from tests.storage_service.queries.test_control_batch import ControlTrace,record,pb
pw=re.search(r'root:([a-z0-9]+)',Path('tests/fixtures/services/r5_stack.py').read_text())[1]
def connect():
 return taosws.connect(f'taosws://root:{pw}@127.0.0.1:{sys.argv[1]}')
db=connect()
svc=sys.argv[2]
trace=ControlTrace(svc,'30d',b'isolated')
class Lease:
 def remaining(self):return 10
class Measure:
 mode=''
 def query(self,q):
  t=time.monotonic();v=list(db.query(q));print('select',len(v),time.monotonic()-t);return v
 def execute(self,q):
  if not q.startswith('INSERT'):return db.execute(q)
  assert len(q.encode())<=262144
  if self.mode=='partial':
   q=q[:q.index(' '+trace._database+'.c_',13)]
  t=time.monotonic();n=db.execute(q);print('insert',len(q.encode()),n,time.monotonic()-t,flush=True)
  if self.mode:
   db.close();raise TimeoutError(self.mode)
  return n
m=Measure()
for j,mode in enumerate(['partial','unknown','']):
 batch=pb.ControlBatch()
 for i in range(64):
  r=record(100+j*64+i,i);r.device_id='d'+str(i%4);batch.records.append(r)
 m.mode=mode
 try:print(trace.append(m,Lease(),batch).item_status[:2])
 except TimeoutError:
  db=connect();m.mode=''
  print('retry',collections.Counter(trace.append(m,Lease(),batch).item_status))
 print('repeat',collections.Counter(trace.append(m,Lease(),batch).item_status))
 batch.records[0].value.value_i64=123
 print('conflict',trace.append(m,Lease(),batch).item_status[0])
print(list(db.query(f'select count(*) from {trace._stable}')))
