"""Run in each corresponding tree. Same simulated 500 float64 values."""
import time,statistics,sys
if sys.argv[1]=="190":from tests.support.kafka_wire_v3 import point_entry,build_record,encode_record
from storage_service.domain.wide_record import WideRecord
from core.domain.ordered_record import OrderedRecord
ids=tuple(f'p{i:03d}' for i in range(500))
device='wtg-cap-000'
stamp='2026-12-26T06:30:00.000Z'
config='a'*64
if sys.argv[1]=='190':
 def encode():
  entries=[point_entry(f'p{i:03d}',i+.5,sample_id=f'cap-0-0-{i}') for i in range(500)]
  return encode_record(build_record(entries,batch_id='cap-0-0',wind_farm_id='simulation',device_id=device,device_config_id=config,point_table_id='b'*64,data_level='protocol',sample_time=stamp,publish_time=stamp))
 def decode(payload):return WideRecord.from_kafka_json(payload,physical_points=ids)
else:
 from tests.support.kafka_wire import binary_record
 def encode():
  return binary_record(farm='simulation',device=device,config=config,level='protocol',delivery='history',collector='collector',task='capacity',at=1798266600000000,values=[i+.5 for i in range(500)],qualities=['good']*500)
 def decode(payload):return WideRecord.from_ordered(OrderedRecord.decode(payload),ids)
raw=encode()
assert decode(raw).values==tuple(i+.5 for i in range(500))
for name,fn in [('build',encode),('decode_and_row',lambda:decode(raw))]:
 values=[]
 for _ in range(int(sys.argv[2])):
  start=time.process_time_ns()
  fn()
  values.append((time.process_time_ns()-start)/1e6)
 print(sys.argv[1],name,len(raw),len(values),statistics.median(values),statistics.mean(values),sep='\t')
