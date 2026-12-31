from pathlib import Path
import sys,os,subprocess,time,traceback
from tests.fixtures.services.r5_stack import up_stack,down_stack
root=Path(os.environ["D"])
def run(name):
 stack=up_stack()
 try:
  base=root/'ref'
  if name in ('natural','delay'):
   code=(base/'live.py').read_text().replace('127.0.0.1:19092',stack.kafka).replace('127.0.0.1:16041',stack.tdengine_rest)
   code='\n'.join(('    WIND_HUB_TDENGINE_PASSWORD=os.environ["R5_TD_PASS"],' if 'WIND_HUB_TDENGINE_PASSWORD=' in r else r) for r in code.splitlines())
   code=code.replace('await asyncio.sleep(0.18)','await asyncio.sleep(0.18)' if name=='delay' else 'pass')
   code=code.replace('    return await original(self,*args,**kwargs)','''    print("commit",time.time_ns(),[(k.partition,v) for k,v in args[0].items()])
    r=await original(self,*args,**kwargs)
    print('confirmed',time.time_ns())
    return r''').replace('AIOKafkaConsumer.commit = delayed','''AIOKafkaConsumer.commit = delayed
old=AIOKafkaConsumer.getmany
async def pull(self,*a,**kw):
    t=time.time_ns();r=await old(self,*a,**kw)
    n=sum(map(len,r.values()))
    print("poll",t,time.time_ns(),n,[(p.partition,len(v)) for p,v in r.items()])
    assert n<=2048
    return r
AIOKafkaConsumer.getmany=pull
append=ControlTrace.append
def save(self,db,lease,batch):
    t=time.time_ns();ack=append(self,db,lease,batch)
    print("saved",t,time.time_ns(),len(batch.records),(len(batch.records)+127)//128)
    return ack
ControlTrace.append=save''')
   code=code.replace("    p = AIOKafkaProducer", """    from aiokafka.admin import AIOKafkaAdminClient,NewTopic
    admin=AIOKafkaAdminClient(bootstrap_servers=addr)
    await admin.start()
    await admin.create_topics([NewTopic(TOPIC,3,1)])
    await admin.close()
    p = AIOKafkaProducer""")
   args=[]
  else:
   points=int(name[:2])
   code=(base/'trial.py').read_text().replace('nats://127.0.0.1:14501',stack.nats).replace('16451',stack.redis.split(':')[-1]).replace('760',str(points*10)).replace('range(76)',f'range({points})').replace('start+.15+i*.2','start+.137+i*.2+(.19*i/(seconds*5))')
   args=['12' if 'pause' in name else '30']
  f=root/(name+'.py');f.write_text(code)
  e=dict(os.environ);e.pop("PAUSE",None)
  if 'pause' in name:e['PAUSE']='320'
  print(name,stack.project, time.time_ns(),flush=True)
  with (root/'out'/name).open('w') as out:return subprocess.run([sys.executable,'-u',str(f),*args],env=e,stdout=out,stderr=subprocess.STDOUT,timeout=600).returncode
 finally:down_stack(stack)
for name in sys.argv[1:]:
 try:rc=run(name)
 except Exception:traceback.print_exc();rc=99
 (root/'out'/(name+'.rc')).write_text(str(rc)+'\n')
 print(name,rc,time.time_ns(),flush=True)
