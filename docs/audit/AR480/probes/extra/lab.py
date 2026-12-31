"""隔离 R5 功能反例，不参与正式性能分母。"""
import os,asyncio,secrets,time,tempfile,contextlib,logging
from pathlib import Path
from tests.fixtures.services.r5_stack import up_stack,down_stack
from core.configuration.record_catalog import Task,Catalog,publish
from core.configuration.run_records import SIZE
from core.infrastructure.record_runtime import Producer,topic
from sink_service.infrastructure.record_bridge import bridge
from storage_service.infrastructure.run_records import consume,Tables,METRICS
from aiokafka.admin import AIOKafkaAdminClient,NewTopic
from aiokafka import TopicPartition
logging.disable(logging.CRITICAL)
async def wait_until(fn,seconds=40):
 start=time.monotonic()
 while time.monotonic()-start<seconds:
  try:
   if fn():return
  except Exception:pass
  await asyncio.sleep(.25)
 raise TimeoutError
async def reset(name):
 start=time.monotonic()
 await asyncio.to_thread(s.stop_container,name)
 await asyncio.to_thread(s.start_container,name)
 print('restart',name,round(time.monotonic()-start,3))
async def end(task):
 task.cancel()
 with contextlib.suppress(asyncio.CancelledError):await task
async def main(root):
 farm='r460'+secrets.token_hex(4)
 role='energy-manager';sub=topic(farm,role)
 print('project',s.project,'farm',farm)
 host,port=s.tdengine_rest.split(':')
 os.environ.update(WIND_HUB_RECORD_KAFKA=s.kafka,WIND_HUB_RECORD_NATS=s.nats,WIND_HUB_RECORD_TDENGINE=host,WIND_HUB_RECORD_TD_PORT=port,WIND_HUB_RECORD_KEY_ENERGY_MANAGER=secrets.token_hex(32),WIND_HUB_TDENGINE_USER='root',TDENGINE_PASSWORD=os.environ['R5_TD_PASS'])
 adm=AIOKafkaAdminClient(bootstrap_servers=s.kafka)
 await adm.start()
 await adm.create_topics([NewTopic(sub,1,1)])
 await adm.close()
 base=time.time_ns()//1000
 def setup(n,store=True):
  ids=tuple('d'+str(i) for i in range(n))
  t=Task(role=role,task=1,enabled=True,store=store,revision=str(n),devices=ids if n==100 else ids[::-1])
  c=Catalog(farm=farm,tasks=(t,));publish(root,c)
  return c,t
 c,t=setup(100)
 tx=Producer(farm,t,root,'main')
 async def send(t,rid):
  n=len(t.devices);a=tuple(None if i%3==1 else i*0.13456789012345 for i in range(n))
  vals=(((0,1),)*n,((0,-1),)*n,0.0,None,1,(),a,a,(),(),1)
  row=t.layout().encode(base,rid,base+1,vals)
  await tx.publish(SIZE.pack(len(row))+row)
  print('puback',rid,n)
 async def offset():
  adm=AIOKafkaAdminClient(bootstrap_servers=s.kafka)
  await adm.start()
  try:
   tp=TopicPartition(sub,0)
   result=await adm.list_consumer_group_offsets('record_storage_'+farm,partitions=[tp])
   print('offset',result[tp].offset,dict(METRICS));return result[tp].offset
  finally:await adm.close()
 async def stage(c,t,rid,metric):
  b=asyncio.create_task(bridge(root,c));r=asyncio.create_task(consume(root,c))
  try:
   await asyncio.sleep(3)
   for a in [b,r]:
    if a.done():a.result()
   await send(t,rid);await wait_until(lambda:METRICS[metric]>0)
   print('committed',rid,await offset())
  finally:
   await end(b);await end(r);await tx.close()
 await stage(c,t,1,'written')
 c,t=setup(100,False)
 await stage(c,t,2,'discarded')
 assert await offset()==2
 for name in ('kafka','kafka'):
  await reset(name);await asyncio.sleep(6);assert await offset()==2
 c,t=setup(200)
 METRICS.clear()
 await stage(c,t,3,'written')
 assert await offset()==3
 def read():
  tb=Tables(root,c)
  try:
   rows=list(tb.query(t,base-1000000,base+1000000))
   print('rows',[(x['record_id'],len(x['devices']),x['devices'][0]) for x in rows])
   assert [x['record_id'] for x in rows]==['1','3']
   for x,n in zip(rows,[100,200],strict=True):
    v=x['values']
    assert len(x['devices'])==n and x['devices'][0]==('d0' if n==100 else 'd199')
    assert v['p_target']==0 and v['q_target'] is None
    assert list(v['p_allocation'])==[None if i%3==1 else i*0.13456789012345 for i in range(n)]
  finally:tb.close()
 read()
 await reset('tdengine');await wait_until(lambda:s.tdengine_sql('select server_version()'));read()
 await reset('nats')
 def redis(*args):return s.docker("exec",s.container("redis"),"redis-cli","--raw",*args).stdout.strip()
 assert redis("set","ar470","1","PX","500")=="OK" and redis("get","ar470")=="1"
 await reset("redis");await wait_until(lambda:redis("ping")=="PONG");assert not redis("get","ar470")
 print('completed')
s=up_stack()
try:
 with tempfile.TemporaryDirectory() as tmp:asyncio.run(main(Path(tmp)))
finally:down_stack(s)
