import asyncio,os,sys,nats,time,secrets
from datetime import UTC,datetime
from tests.support.frame import wire,route,layout
from contracts.sample_batch import SampleBatch,SampleItem
from sink_service.application.realtime import RealtimeEngine
from sink_service.infrastructure.adapters.inbound.nats_consumer import NatsRealtimeIngress
from sink_service.infrastructure.adapters.outbound.realtime_adapters import RedisOutput,_redis_command
async def run(hz,seconds):
 farm=sys.argv[3] if len(sys.argv)>2 else 'r'+secrets.token_hex(6);devices=['t%02d'%i for i in range(10)];points=['p%02d'%i for i in range(75)]
 def batch(d,n):
  now=datetime.now(UTC)
  return SampleBatch(batch_id=f'b{d}-{n}',mode='realtime',wind_farm_id=farm,collector_id='collector',task_id='t',device_type='turbine',device_id=d,point_table_id='pt_'+'a'*64,device_config_id='dev_'+'b'*64,sample_time=now,publish_time=now,samples=tuple(SampleItem(point_id=k,sample_id=f's{n}-{k}',value=float(n),quality='good',sample_time=now,max_staleness_ms=500) for k in points))
 world=[batch(d,0) for d in devices]
 ingress=NatsRealtimeIngress(servers=['nats://127.0.0.1:40599'],subject_prefix='wh.hist.batch',layouts={route(x):layout(x) for x in world},max_samples=500,max_bytes=1048576,identities={d:('dev_'+'b'*64,'pt_'+'a'*64) for d in devices})
 stamps={}
 original=ingress._on_message
 async def observe_frame(msg):
  nonlocal rx
  rx=time.time_ns()
  await original(msg)
 rx=0
 ingress._on_message=observe_frame
 writer=RedisOutput(host='127.0.0.1',port=39699,namespace='rate',timeout_ms=500)
 class Observed:
  async def write_batch(self,samples):
   t=time.time_ns()
   r=await writer.write_batch(samples)
   end=time.time_ns()
   groups={(s.device_id,s.batch_id) for s in samples}
   for key in groups:
    source,receive,offer=stamps[key]
    print(hz,'segment',key[0],key[1],receive-source,offer-receive,t-offer,end-t,end-source)
   print(hz,'batch',t,time.time_ns(),len(samples),len(r.delivered),samples[0].sample_id);return r
 engine=RealtimeEngine(writer=Observed(),wind_farm_id=farm,collector_id='collector',devices=frozenset(),points=frozenset(),policy='periodic',source_interval_ms=1000//hz,period_ms=1000//hz,max_points=1000,max_age_ms=500,absolute_threshold=0.,relative_threshold=0.,forward_invalidations=True)
 original_offer=engine.offer_routed_item
 def offered(b,item,now):
  if item.point_id=='p00':stamps[b.device_id,b.batch_id]=(int(b.sample_time.timestamp()*1e9),rx,time.time_ns())
  return original_offer(b,item,now)
 engine.offer_routed_item=offered
 if len(sys.argv)==2:
  await engine.start();await ingress.add('rate',engine)
  proc=await asyncio.create_subprocess_exec(sys.executable,__file__,str(seconds),str(hz),farm,stdout=asyncio.subprocess.PIPE)
  data,_=await proc.communicate()
  assert proc.returncode==0
  print(data.decode(),end='')
  await asyncio.sleep(.25)
  print(hz,ingress.counters(),ingress.last_error,engine.last_error)
  await ingress.remove('rate');await engine.stop();await writer.close()
  return
 nc=await nats.connect('nats://127.0.0.1:40599')
 r,w=await asyncio.open_connection('127.0.0.1',39699)
 q=_redis_command('MGET',*(f'rate:{farm}:collector:{d}:{k}' for d in devices for k in points))
 async def read():
  for i in range(seconds*5):
   await asyncio.sleep(max(0,start+.137+i*.2+(.19*i/(seconds*5))-time.monotonic()))
   t=time.time_ns();w.write(q);assert (await r.readline()).strip()==b'*750'
   nil=[]
   for j in range(750):
    size=int((await r.readline())[1:])
    if size<0:nil.append(j)
    else:await r.readexactly(size+2)
   print(hz,'read',i,t,time.time_ns(),len(nil),nil,flush=True)
 async def hold():
  if not os.getenv('PAUSE'):return
  await asyncio.sleep(3.98)
  rr,ww=await asyncio.open_connection('127.0.0.1',39699)
  ww.write(_redis_command('CLIENT','PAUSE',os.environ['PAUSE'],'WRITE'))
  assert await rr.readline()==b'+OK\r\n'
  print(hz,'paused',time.time_ns())
  ww.close()
 start=time.monotonic();task=asyncio.create_task(hold());observe=asyncio.create_task(read())
 for n in range(hz*seconds):
  await asyncio.sleep(max(0,start+n/hz-time.monotonic()))
  for d in devices:
   x=batch(d,n);await nc.publish(route(x),wire(x))
  print(hz,'publish',n,time.time_ns())
 await observe;await task;await nc.flush();await nc.close();w.close()
async def main():
 for hz in ([5,10] if len(sys.argv)==2 else [int(sys.argv[2])]):await run(hz,int(sys.argv[1]))
from core.infrastructure.process_gc import freeze_startup_objects
freeze_startup_objects()
asyncio.run(main())
