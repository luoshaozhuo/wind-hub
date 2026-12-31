import time,secrets,hashlib,os,taosws
from collections import Counter
from contracts import storage_service_pb2 as pb
from storage_service.infrastructure.adapters.outbound.control_trace import ControlTrace
from tests.fixtures.services.r5_stack import up_stack,down_stack
from tests.storage_service.queries.test_control_batch import record
from unittest.mock import Mock
from pathlib import Path
class Audit:
 def __init__(self,db):self.db=db;self.fail=False
 def execute(self,q):
  t=time.time_ns();a=self.db.execute(q);print('execute',t,time.time_ns(),q.split()[0],a)
  if self.fail and q.startswith('INSERT'):
   self.fail=False;raise TimeoutError
  return a
 def query(self,q):
  t=time.time_ns();a=list(self.db.query(q));print('query',t,time.time_ns(),q.split()[1],len(a));return a
def item(n,signal='p'):
 r=record(n,n);r.stage='output_timing';r.device_id='d'+str(n%10);r.instance_id='i'+str(n%4);r.signal_id=signal
 r.evidence_id=hashlib.sha256(f'{r.instance_id}:{n}:{signal}'.encode()).hexdigest()
 return r
def test(s):
 host,port=s.tdengine_rest.split(':')
 db=Audit(taosws.connect(host=host,port=int(port),user='root',password=os.environ['R5_TD_PASS']))
 service=secrets.token_hex(8)
 def start():return ControlTrace(service,'30d',secrets.token_bytes(32))
 trace=start()
 def write(rows):
  a=trace.append(db,Mock(),pb.ControlBatch(records=rows));print('ack',dict(Counter(a.item_status)));return list(a.item_status)
 page=[item(n) for n in range(1,129)]
 assert write(page)==['stored']*128
 assert write(page[::-1])==['duplicate']*128
 clash=item(5);clash.value.value_i64=1
 assert write([item(5,'q'),clash,item(5,'q')])==['stored','conflict','duplicate']
 db.fail=True
 try:write([item(n) for n in range(129,385)])
 except TimeoutError:print('injected timeout after first page')
 else:raise AssertionError
 trace=start()
 assert write([item(n) for n in range(129,385)])==['duplicate']*128+['stored']*128
 assert write([item(1),item(383)])==['duplicate']*2
 assert db.query('select count(*) from '+trace._stable)[0][0]==385
 for n in [65535,65536,65537,65538,2**35+1,65537,65536,1]:
  x=item(n);print('boundary',n,write([x])[0]);assert write([x])==['duplicate']
 for row in db.query('select evidence_id,digest from '+trace._stable):print('physical',*row)
 db.db.close();print('PASS')
s=up_stack()
try:test(s)
finally:down_stack(s)
