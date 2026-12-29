import asyncio,os,time,json,hmac,nats
from contracts.storage_service_pb2 import ControlRecord
async def main():
 nc=await nats.connect('nats://nats:4222',pending_size=1<<26)
 key=os.environ['WIND_HUB_TIMING_EM_KEY'].encode()
 async def got(m):
  sig,b=m.data[:32],m.data[32:]
  assert hmac.compare_digest(sig,hmac.digest(key,b,'sha256'))
  v=ControlRecord.FromString(b)
  if v.signal_id in ('target','decision','allocation','dispatch','outcome'):
   print(v.seq,v.source_ns,v.signal_id,v.cycle_id or '-',v.request_id or '-',v.device_id,v.value.value_text,sep='\t',flush=True)
 await nc.subscribe('wh.trace.*.em.>',cb=got)
 await nc.flush()
 print('ready',flush=True)
 await asyncio.sleep(81)
 await nc.drain()
asyncio.run(main())
