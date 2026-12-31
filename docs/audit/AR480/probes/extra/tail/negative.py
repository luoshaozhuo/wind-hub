import asyncio, gc, json, sys, time, os
from pathlib import Path
from datetime import datetime,UTC
from industrial_gateway.application.variable_store import VariableStore
from industrial_gateway.infrastructure.adapters.inbound.modbus.codec import RegisterMapping
from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
from core.infrastructure.control_archive import ControlArchive
from tests.industrial_gateway.protocol_helpers import free_port
async def main():
    gc.collect();gc.freeze()
    count=int(sys.argv[1])
    os.environ['WIND_HUB_TRACE_MODE']='full'
    arc=ControlArchive('GATEWAY','simulation');arc._enabled=True
    pub=arc.diagnostics;pub._task=asyncio.current_task();pub._path=Path('/tmp/unused');pub._ready.set();pub._queue=asyncio.Queue(100000);pub._key=b't'*32
    pauses=[]
    def hook(stage,info):
        nonlocal begin
        if info['generation']==2:
            if stage=='start':begin=time.perf_counter()
            else:pauses.append(round(1000*(time.perf_counter()-begin),3))
    begin=0
    gc.callbacks.append(hook)
    for i in range(count):
        now=time.time_ns()
        rows=[(2*k,i+k,datetime.now(UTC).isoformat()) for k in range([32,32,11,20][i%4])]
        detail={'address_version_updated_at':rows}
        if i%4==3: detail['first_encoded_ns']=str(now)
        arc.timing(device=f'WTG_SIM{i%10+1:02d}',signal='modbus_input' if i%4==3 else 'modbus_publish',at=now,revision='a'*64,detail=detail,verbose=True)
        if i%10==9:await asyncio.sleep(0)
    assert pub._queue.qsize()==count
    ports=[];servers=[];p=0;q=0
    async def capture(name,value):
        nonlocal p,q
        if name=='p':
            p+=1
            if p in [18,28,38]:
                gc.collect(2)
        else:q+=1
        await asyncio.sleep(.230 if name=="p" and 10<p<=20 else .008)
    for i in range(10):
        port=free_port()
        g=DeviceModbusServer(host='127.0.0.1',port=port,unit_id=1,mappings=tuple(RegisterMapping('dev',k,'holding',a,'float32') for k,a in [('p',1),('q',5)]),store=VariableStore({'p':'float32','q':'float32'}),on_write=capture,allowed_writes=frozenset({'p','q'}),control_timeout_ms=2000)
        await g.start()
        servers.append(g);ports.append(port)
    print(json.dumps(ports),flush=True)
    print('warmup_gc_ms',pauses,'rss_kib',Path('/proc/self/status').read_text().split('VmRSS:')[1].split()[0],flush=True)
    pauses.clear()
    await asyncio.to_thread(sys.stdin.readline)
    print('server',p,q,'gc_ms',pauses,flush=True)
    for g in servers:await g.stop()
asyncio.run(main())
