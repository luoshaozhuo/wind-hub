import asyncio,time,os,struct,sys,json
from uuid import uuid4
from dataclasses import replace
from collections import Counter
from datetime import datetime,UTC,timedelta
from core.infrastructure.protocol.modbus.session import _ModbusSession
from core.infrastructure.protocol.modbus.config import ModbusConfig
from tests.commander.component_helpers import build_executor,make_spec,wait_for_result,FakeSession,ProtocolWriteResult
class Session(FakeSession):
    def __init__(self, port):
        super().__init__()
        self.native=_ModbusSession(ModbusConfig('127.0.0.1',port))
    async def connect(self):
        await self.native.open(for_control=True);self.open=True
    async def close(self):
        await self.native.close();self.open=False
    async def write_one(self,w):
        self.one_calls.append(w.point)
        outcome,error=await self.native.write('holding',1 if w.point=='p' else 5,struct.unpack('>HH',struct.pack('>f',float(w.value))),1)
        return ProtocolWriteResult(w.point,outcome)
async def test_tail(control):
    g=await asyncio.create_subprocess_exec(sys.executable,str(__import__('pathlib').Path(__file__).with_name('negative.py')),os.getenv('SIZE','100000'),env={**os.environ,'PYTHONPATH':os.environ['GWPATH']},stdin=-1,stdout=-1)
    ports=json.loads(await asyncio.wait_for(g.stdout.readline(),90))
    print((await g.stdout.readline()).decode().strip())
    sessions={f'd{i}':Session(p) for i,p in enumerate(ports)}
    outputs=sorted((d,k) for d in sessions for k in ['p','q'])
    ex=build_executor(control,sessions,continuous_outputs=frozenset(outputs),write_timeout=1,max_batch_points=20)
    try:
        for n in range(5):
            for s in sessions.values():s.one_calls.clear()
            start=time.perf_counter()
            expiry=datetime.now(UTC)+timedelta(milliseconds=1500 if not n else 191)
            b=await ex.accept([replace(make_spec(k,device=d),expires_at=expiry) for d,k in outputs],caller_id='energy_manager',request_id=f'cycle-{time.time_ns()}-{uuid4().hex}')
            result=await asyncio.gather(*(wait_for_result(ex,c,timeout=5) for c in b))
            print('cycle',n,round(1000*(time.perf_counter()-start),1),Counter(k for s in sessions.values() for k in s.one_calls),Counter(str(x.state) for x in result),flush=True)
            assert [s.one_calls for s in sessions.values()]==([['p']] if n==1 else [['p','q']])*10
            assert Counter(str(x.state) for x in result)==({'SUCCEEDED':10,'EXPIRED':10} if n==1 else {'SUCCEEDED':20})
            await asyncio.sleep(.12)
    finally:
        await ex.close()
        g.stdin.write(b'quit\n');await g.stdin.drain()
        print((await g.stdout.read()).decode())
        assert await g.wait()==0
