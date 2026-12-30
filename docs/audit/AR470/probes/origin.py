import nats,asyncio,time,sys
from tests.support import functional_capture as w
async def read():
 c=await nats.connect('nats://nats:4222')
 j=c.jetstream()
 state=(await j.stream_info('WH_HISTORY')).state
 assert state.first_seq==1
 for n in range(1,state.last_seq+1,50):
  for msg in await asyncio.gather(*(j.get_msg('WH_HISTORY',seq=i) for i in range(n,min(n+50,state.last_seq+1)))):
   print(msg.seq,msg.headers['Nats-Msg-Id'])
 await c.close()
if sys.argv[1]=='nats':asyncio.run(read())
else:
 w._TOPICS=('windhub-history',)
 asyncio.run(w.kafka(time.monotonic()))
