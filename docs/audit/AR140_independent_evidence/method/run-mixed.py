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
  for mode in ('mixed',):
   t='test140-'+mode+sys.argv[1]
   async def identity():return await topic_identity(p.client,t)
   async def create():
    await a.create_topics([NewTopic(t,1,1)]);await asyncio.sleep(.4);print(mode,await identity())
   async def replace():
    await a.delete_topics([t]);await asyncio.sleep(1)
    if mode!='unavailable':await create()
   await create()
   from sink_service.infrastructure.recovery_window import confirm_offset
   with tempfile.TemporaryDirectory() as tmp,pytest.MonkeyPatch.context() as patch:
    r=engine.__wrapped__(Path(tmp),patch);r._topic=t;r._source_epoch='test/synthetic'
    r._adapter.topic_identity=identity;await r._verify_target();ids=r._target_epoch
    messages=[_source(j) for j in range(3)]
    for j,m in enumerate(messages):m.metadata.stream_sequence=j+1
    data=[]
    async def send(records,*args,**kwargs):
     data.extend(records)
     assert len(data)==3
     res=await p.send_and_wait(t,data[0],partition=0);assert res.offset==0
     print('TEST fixture withheld index 1 before producer invocation')
     await p.send_and_wait(t,data[2],partition=0)
     return BatchOutcome((),(),'test: withheld result',native_unknown=True)
    r._adapter.write_encoded_batch=send
    assert not await r._process_window(messages,0)
    assert not any(x.ack.await_count for x in messages)
    pending=r.stop_window();print('TEST initial unresolved',len(pending),'ack=0')
    assert len(pending)==3
    await confirm_offset([s],dict(cluster_id=ids[0],topic_id=ids[1],topic=t,partition=0,offset=0),data[0])
    print('TEST index0 verified bytes, index1 withheld by fixture, index2 no independent confirmation. No settlement or replay.')
    assert len(r.stop_window())==3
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
