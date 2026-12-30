"""Read every JetStream source once using its stream sequence, before retention rolls."""
import asyncio,nats,os,sys,json,time
from pathlib import Path
from tests.support import functional_capture as capture
async def main():
 c=await nats.connect("nats://nats:4222")
 js=c.jetstream()
 name=sys.argv[1]
 layouts=capture.read_layouts(Path('/world/configuration.sqlite3')) if name=='WH_HISTORY' else {}
 seq=1;limit=time.monotonic()+6200
 while time.monotonic()<limit:
  stop=Path('/control/drained').exists()
  state=(await js.stream_info(name)).state
  assert state.first_seq<=seq<=state.last_seq+1
  while seq<=state.last_seq:
   msg=await js.get_msg(name,seq=seq)
   assert msg.seq==seq
   if name=='COMMAND_AUDIT':
    print(seq,msg.subject,msg.data)
   else:
    decoded=capture.frame.decode(msg.subject,msg.data,layouts[msg.subject],mode='reliable',max_samples=65535,max_bytes=16777216)
    batch=decoded.model_dump(mode='json')
    dev=batch['device_id'];s=batch['samples'];t=batch['sample_time']
    assert msg.headers['Nats-Msg-Id']==batch['batch_id'] and s
    print('J',seq,batch['batch_id'],msg.subject,'-')
    print('P',seq,dev,t,batch['publish_time'],','.join(x['point_id'] for x in s),''.join(x['quality'][0] for x in s),len(set(x['sample_time'] for x in s)),sum(x['sample_time']!=t for x in s))
    if dev.startswith('WTG_SIM'):
     print('A',seq,json.dumps([x['value'] for x in s],separators=(',',':')))
   seq+=1
  print(time.time_ns(),name,seq-1,state.first_seq,state.bytes,stop,file=sys.stderr,flush=True)
  sys.stdout.flush()
  if stop:break
  await asyncio.sleep(1)
 else:raise RuntimeError('stream timed out')
 await c.close()
asyncio.run(main())
