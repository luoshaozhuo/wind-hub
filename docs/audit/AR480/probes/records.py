import os,grpc,sys,time,json,concurrent.futures
from contracts import configuration_pb2 as p,configuration_pb2_grpc as g,storage_service_pb2 as s,storage_service_pb2_grpc as h
cs=g.ConfigurationServiceStub(grpc.insecure_channel("configuration:50051"))
ss=h.StorageServiceStub(grpc.insecure_channel("storage:51110"))
def kw(k):return dict(metadata=(('authorization','Bearer '+os.environ['WIND_HUB_'+k+'_TOKEN']),),timeout=15)
def cfg(farm='simulation',token='CONFIGURATION_ADMIN',**args):
 return cs.RecordTasks(p.RecordTaskRequest(farm_id=farm,**args),**kw(token))
def reject(f):
 try:f()
 except grpc.RpcError as e:print('rejected',e.code());return
 raise AssertionError('unexpected success')
def query(role,token='STORAGE_CLI',farm='simulation'):
 t=time.time_ns()//1000
 return ss.QueryRunRecords(s.RunRecordQuery(role=role,farm_id=farm,from_us=t-600000000,to_us=t,limit=3),**kw(token))
a=cfg();mode=sys.argv[1]
if mode=='init':
 print('default',len(a.tasks),sum(t.settings.enabled or t.settings.store for t in a.tasks))
 reject(lambda:cfg(token='STORAGE_CLI'));reject(lambda:cfg(farm='farm-a'))
 reject(lambda:query('commander','CONFIGURATION_ADMIN'))
 def race(i):
  try:return cfg(role='commander',expected_revision=a.revision,store=True,axes={'sim_active_power_setpoint__wtg_sim':1,'sim_reactive_power_setpoint__wtg_sim':2}).revision
  except grpc.RpcError as e:return str(e.code())
 with concurrent.futures.ThreadPoolExecutor(8) as ex:r=list(ex.map(race,range(8)))
 print('race',r);assert sum(len(x)==64 for x in r)==1
 a=cfg()
for t in a.tasks:
 role=t.settings.role
 if mode=='query':
  try:
   q=query(role);print(role,q.written,q.discarded,len(q.records_json),list(t.status_json))
   for row in q.records_json: print('ROW',role,row)
  except grpc.RpcError as e: print(role,e.code(),e.details()[:140])
 elif mode in ('init','on','off','discard','store'):
  a=cfg(role=role,expected_revision=a.revision,**({'enabled':mode=='on'} if mode in ('on','off') else {'store':mode!='discard'}))
  print(time.time_ns(),role,a.revision)
