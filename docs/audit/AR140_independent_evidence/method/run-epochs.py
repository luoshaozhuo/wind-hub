import asyncio,tempfile,pytest,sys
from pathlib import Path
from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient,NewTopic
from tests.sink_service.delivery.test_reliable_window import engine,_source,BatchOutcome
from sink_service.infrastructure.adapters.outbound.kafka_identity import topic_identity
async def main():
 s='127.0.0.1:39092'
 a=AIOKafkaAdminClient(bootstrap_servers=s);await a.start()
 p=AIOKafkaProducer(bootstrap_servers=s);await p.start()
 try:
  for mode in ('normal','before','after','unavailable'):
   t='test140-'+mode+sys.argv[1]
   async def identity():return await topic_identity(p.client,t)
   async def create():
    await a.create_topics([NewTopic(t,1,1)]);await asyncio.sleep(.4);print(mode,await identity())
   async def replace():
    await a.delete_topics([t]);await asyncio.sleep(1)
    if mode!='unavailable':await create()
   await create()
   with tempfile.TemporaryDirectory() as tmp,pytest.MonkeyPatch.context() as patch:
    r=engine.__wrapped__(Path(tmp),patch);r._topic=t;r._source_epoch='test/synthetic'
    r._adapter.topic_identity=identity;await r._verify_target();ids=r._target_epoch
    m=_source(0);m.metadata.stream_sequence=9
    writes=[]
    async def send(records,*args,**kwargs):
     pos=await p.send_and_wait(t,records[0],partition=0);writes.append(pos.offset)
     if mode=='after':await replace()
     return BatchOutcome((0,),(0,))
    r._adapter.write_encoded_batch=send
    if mode in ('before','unavailable'):await replace()
    ok=await r._process_window([m],0)
    print(mode,'writes',writes,'ack',m.ack.await_count,'unresolved',len(r._unresolved),'result',ok)
    assert m.ack.await_count==int(mode=='normal') and bool(writes)==(mode in ('normal','after'))
    if mode=='after':
     row,=r.stop_window()
     assert (row['cluster_id'],row['topic_id'])==ids
 finally:await p.stop();await a.close()
import asyncio
async def pump(r,w):
 try:
  while b:=await r.read(65536):w.write(b);await w.drain()
 finally:w.close()
async def serve(r,w):
 p=await asyncio.create_subprocess_exec('docker','exec','-i','k140bridge','python','-c',"""import os,socket,threading
s=socket.create_connection(('kafka',9092))
def send():
 while b:=os.read(0,65536):s.sendall(b)
 s.shutdown(socket.SHUT_WR)
threading.Thread(target=send,daemon=True).start()
while part:=s.recv(65536):
 while part:part=part[os.write(1,part):]
""",stdin=-1,stdout=-1)
 try:await asyncio.gather(pump(r,p.stdin),pump(p.stdout,w))
 finally:await p.wait()
async def run():
 async with await asyncio.start_server(serve,'127.0.0.1',39092):
  await main()
  await asyncio.sleep(1)
asyncio.run(run())
