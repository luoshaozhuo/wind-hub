import sys,os,hashlib,time,asyncio,struct,json
from core.domain.ordered_record import OrderedRecord
from core.infrastructure.timing_stream import ROLES,decode,timing_key
from contracts import acquisition_frame as frame
from contracts.quality_bitmap import pack_quality_bitmap
from contracts.ordered_values import QUALITIES
from storage_service.infrastructure.adapters.outbound.control_trace import _TAGS,_COLUMNS,_record
from aiokafka import AIOKafkaConsumer,TopicPartition
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(values,types):
 assert len(values)==len(types)
 def encode(x,t):
  if x is None:return None
  if t=='FLOAT':return struct.pack('>f',float(x)).hex()
  if t=='DOUBLE':return struct.pack('>d',float(x)).hex()
  if t=='BOOL':return bool(x)
  if isinstance(x,bytes):return x.hex()
  return x
 return sha(json.dumps([encode(x,t) for x,t in zip(values,types)],separators=(',',':')).encode())
def conn():
 import taosws
 return taosws.connect(host=os.environ['WIND_HUB_RECORD_TDENGINE'],port=6041,user=os.environ['WIND_HUB_TDENGINE_USER'],password=os.environ['TDENGINE_PASSWORD'])
def schema(db):
 result={}
 base='wh_simulation_f1f604fc141a8b4c'
 for tb, in list(db.query(f"select table_name from information_schema.ins_tables where db_name='{base}'")):
  name=base+'.'+tb
  cols=[(r[0],r[1]) for r in db.query('describe '+name) if r[3]!='TAG']
  assert cols[-1][0]=='quality'
  for dev,lvl in db.query('select device_id,data_level from '+name+' limit 1'):
   k=(dev,{2:'protocol',3:'business'}[lvl]);assert k not in result
   result[k]=(name,cols[1:-1])
 return result
def physical():
 db=conn()
 for (dev,lvl),(name,cols) in schema(db).items():
  print('S',dev,lvl,name,*[k+':'+t for k,t in cols])
  types=[t for _,t in cols]
  q='select cast(ts as bigint),'+','.join(k for k,_ in cols)+',quality from '+name
  for r in db.query(q):print('T',dev,lvl,r[0],digest(r[1:-1],types),bytes(r[-1]).hex())
 db.close()
def trace():
 db=conn();base='wh_ctl_53842c2452e0db25e646cf46'
 tables=list(db.query(f"select table_name from information_schema.ins_tables where db_name='{base}' and stable_name='control_trace'"))
 assert tables
 for tb, in tables:
  name=base+'.'+tb
  stop=list(db.query('select max(cast(archived_at as bigint)) from '+name))[0][0]
  if not stop:continue
  cursor=0;n=0
  while cursor<stop:
   sql='select '+','.join((*_TAGS,*_COLUMNS))+f',digest,cast(archived_at as bigint) from {name} where archived_at>{cursor} and archived_at<={stop} limit 512'
   page=list(db.query(sql));assert page
   for r in page:
    assert r[-1]>cursor
    cursor=r[-1];n+=1
    z=_record(r[:-1])
    print(tb,cursor,z.evidence_id,r[-2])
  assert n==list(db.query('select count(*) from '+name))[0][0]
 db.close()
async def kafka(topic):
 trace=topic=='control_trace'
 if trace:keys={r:timing_key(r) for r in ROLES if os.getenv('WIND_HUB_TIMING_'+r+'_KEY')}
 else:
  db=conn();tables=schema(db);db.close()
 c=AIOKafkaConsumer(bootstrap_servers='kafka:9092',enable_auto_commit=False,group_id=None,isolation_level='read_committed',auto_offset_reset='none')
 await c.start()
 try:
  ps=[TopicPartition(topic,n) for n in range(3)];c.assign(ps)
  ends=await c.end_offsets(ps);starts=await c.beginning_offsets(ps)
  for tp in ps:
   assert starts[tp]==0
   c.seek(tp,0);print('E',tp.partition,ends[tp])
  while True:
   for tp,rows in (await c.getmany(timeout_ms=1000,max_records=1500)).items():
    for m in rows:
     if trace:
      z=decode(m.value,'simulation',keys)
      assert m.key==f'simulation/{z.instance_id}/{z.device_id}'.encode()
      assert z.evidence_id==sha(f'{z.instance_id}:{z.seq}:{z.signal_id}'.encode())
      print('K',tp.partition,m.offset,m.timestamp,z.evidence_id,sha(z.SerializeToString(deterministic=True)),z.source_ns,z.stage,z.device_id,z.seq,z.instance_id,z.command_id or '-',z.request_id or '-')
     else:
      z=OrderedRecord.decode(m.value);h=z.identity
      route=frame.subject(h.wind_farm_id,z.collector,z.task,h.device_id)
      level=h.data_level.value
      _,cols=tables[h.device_id,level]
      v,q=z.values(len(cols))
      print('K',tp.partition,m.offset,m.timestamp,frame.origin(route,z.at),h.device_id,level,z.at,digest(v,[t for _,t in cols]),pack_quality_bitmap([QUALITIES.index(i) for i in q]).hex(),z.record_id)
   if all([await c.position(p)>=ends[p] for p in ps]):break
  print('END')
 finally:await c.stop()
if sys.argv[1]=='td':physical()
elif sys.argv[1]=='trace':trace()
else:asyncio.run(kafka(sys.argv[1]))
