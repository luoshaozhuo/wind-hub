import ssl,json,time,sys,uuid
from pathlib import Path
from websockets.sync.client import connect
d=Path(sys.argv[1])
keys=['fp_'+k for k in 'emsActLoopRef emsFactoryActSum emsLimitCount emsLimitCapacity emsActLimit actInertiaMode actInertiaDst emsActPowerEnable emsGridDispatchActEnabled emsFacDispatchActEnabled emsJkDispatchActEnabled emsGridDispatchAct emsJkDispatchAct emsDispatchAct emsDispatchActType emsAgcFeedback emsFactorySetAct emsActSetLimit emsFactoryTopLimitAct emsSyzAct'.split()]
keys+=['fc_emsActPowerEnable','fc_actInertiaModeEnable','fc_iCtrlAGCAdmin']
with connect('wss://localhost:19443/api/ws',ssl=ssl.create_default_context(cafile=str(d/'ca.pem')),proxy=None) as ws:
 ws.send(json.dumps(dict(type='kv',uid=uuid.uuid4().hex,keys=keys)))
 until=time.monotonic()+620
 while time.monotonic()<until:
  data=json.loads(ws.recv(timeout=8))
  if isinstance(data,dict):print(time.time_ns(),json.dumps({k:v for k,v in data["valMap"].items() if k in keys}),flush=True)
