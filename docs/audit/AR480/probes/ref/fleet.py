import time,asyncio,gc
from tests.data_generator.scenarios import test_generation_target_ownership as t
orig=t.Runtime._simulate
async def traced(self,g):
 try: return await orig(self,g)
 finally:print('stats',self.counters)
t.Runtime._simulate=traced
start=0
def track(e,d):
 global start
 if e=='start':start=time.perf_counter()
 elif time.perf_counter()-start>.001:print('gc',d['generation'],round((time.perf_counter()-start)*1000,3))
gc.callbacks.append(track)
for i in range(10):
 try:asyncio.run(t.test_fleet_runtime_stops_on_lost_lease_and_requires_explicit_restart(300,print))
 except AssertionError:print('fail',i)
