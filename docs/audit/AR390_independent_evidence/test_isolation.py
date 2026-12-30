"""Real production writer and Gateway service on loopback, with controlled fault injection."""
from types import SimpleNamespace
from dataclasses import replace
import os,grpc,asyncio,secrets,collections,json,pytest
from contracts import industrial_gateway_pb2_grpc as rpc
from data_generator.domain.model import DataPoint,OutputTarget,OutputMapping
from data_generator.infrastructure.adapters.outbound.gateway import GatewayWriter
from tests.data_generator.scenarios.test_output_backpressure import _scenario,_batch
from tests.industrial_gateway.lifecycle.test_reload_diagnostics import _view,_listener,GatewayApplicationRuntime,GatewayGrpcService,GatewayObservability
from tests.support.process import free_port
pytestmark=[pytest.mark.asyncio,pytest.mark.module,pytest.mark.reliability,pytest.mark.real_service]
@pytest.mark.parametrize("mode",["delayed","cancel","lost","inside"])
async def test_isolation(monkeypatch,mode):
 key='AR390_TEMP_AUTH'
 monkeypatch.setenv(key,secrets.token_hex(24))
 principal=SimpleNamespace(caller_id='generator',permissions=['inject','read'],token_env=key)
 service=SimpleNamespace(security=SimpleNamespace(callers=[principal]),grpc=None,metrics=None)
 names=tuple('g'+str(i) for i in range(10))
 views={k:_view(free_port()) for k in names}
 config=SimpleNamespace(service=service,revision='a'*64,servers=views)
 runtime=GatewayApplicationRuntime(config,build_listener=_listener,build_forwarder=lambda *args:pytest.fail(),observability=GatewayObservability(window_seconds=60,interval_ms=1000))
 calls=collections.Counter()
 entered=asyncio.Event();gate=asyncio.Event()
 class Barrier(GatewayGrpcService):
  async def UpdateVariables(self,request,context):
   k=request.gateway_id;calls[k]+=1
   result=await super().UpdateVariables(request,context)
   if k=='g0' and mode in ('cancel','delayed'):
    entered.set()
    await gate.wait()
   return result
 server=grpc.aio.server()
 rpc.add_IndustrialGatewayServiceServicer_to_server(Barrier(runtime),server)
 ep=f"127.0.0.1:{server.add_insecure_port('127.0.0.1:0')}"
 await server.start()
 writer=GatewayWriter(timeout=.4,max_inflight=1,gateway_token_env=key)
 def scenario(devs):
  return replace(_scenario(ep),devices=devs,mappings=tuple(OutputMapping(k,'p',OutputTarget(k,'power')) for k in devs),gateways={k:ep for k in devs},points={(k,'p'):{'data_type':'uint16'} for k in devs})
 def batch(devs):
  b=_batch();return replace(b,points=tuple(DataPoint(k,'p',7,b.produced_at) for k in devs))
 allsc=scenario(names)
 lock=runtime.variable_leases._lock('g0')
 def versions():return [runtime.instances[k].store.read('power').version for k in names]
 try:
  await writer.claim(allsc,'gen-1')
  if mode=='lost':runtime.variable_leases.invalidate('g0')
  if mode=='inside':await lock.acquire()
  first=asyncio.create_task(writer.send(scenario(names[:1]),batch(names[:1])))
  if mode in ('cancel','delayed'):await asyncio.wait_for(entered.wait(),1)
  if mode=='inside':
   async with asyncio.timeout(1):
    while not runtime._configuration_lock.locked():await asyncio.sleep(.001)
  if mode=='cancel':
   first.cancel()
   with pytest.raises(asyncio.CancelledError):await first
  others=await writer.send(scenario(names[1:]),batch(names[1:]))
  old=[] if mode=='cancel' else await first
  blocked=await writer.send(scenario(names[:1]),batch(names[:1]))
  prior=versions()
  if mode=='inside':lock.release()
  gate.set()
  await writer.drain()
  await asyncio.sleep(.03)
  print(mode,[x.error_code for x in old],blocked[0].error_code,[x.state for x in others],prior,versions(),dict(calls))
  assert calls==collections.Counter(names)
  assert blocked[0].state!='SUCCESS'
  if mode=='lost':assert old[0].error_code=='LEASE_LOST' and versions()[0]==0
  if mode=='delayed':assert old[0].state=='UNKNOWN'
  assert all(x.state=='SUCCESS' for x in others)
 finally:
  gate.set()
  if mode=='inside' and lock.locked():lock.release()
  await writer.release(allsc,'gen-1')
  await writer.close()
  await server.stop(0)
  await runtime.stop()
