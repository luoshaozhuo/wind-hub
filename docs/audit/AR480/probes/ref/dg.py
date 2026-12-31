import asyncio,logging,time,os,threading,fcntl
from tests.data_generator.scenarios.test_generation_target_ownership import _runtime,_scenario,OutputTarget,GenerationState,DeliveryResult
from data_generator.application.runtime import logger
from datetime import datetime,UTC
async def main():
 t=OutputTarget("gw","p");s=_scenario("plant","d",t)
 rt,w=_runtime(s);g=GenerationState("gen",s,rt.settings)
 async def send(*a):return [DeliveryResult(t,"SUCCESS")]
 w.send=send
 r,p=os.pipe()
 os.write(p,b'x'*fcntl.fcntl(p,fcntl.F_GETPIPE_SZ))
 with os.fdopen(p,'w') as out:
  h=logging.StreamHandler(out);logger.addHandler(h);logger.setLevel(logging.INFO)
  th=threading.Timer(.320,os.read,args=(r,4096));th.start()
  a=time.monotonic()
  async def peer():return (time.monotonic()-a)*1000
  tasks=[asyncio.create_task(peer()) for i in range(10)]
  for i in range(17):
   assert await rt._emit(g,i+1,datetime.now(UTC),{("d","p"):1.})=='SUCCESS'
  print('ten peers ms',await asyncio.gather(*tasks),'confirmed',rt.counters['confirmed'])
  th.join();logger.removeHandler(h)
 os.close(r)
asyncio.run(main())
