import sys,os,time,gc
M=sys.monitoring
names={'/application/runtime.py':{'update_inputs','_install_inputs','_emit'},'/outbound/gateway_rpc.py':{'update','_stub'},'/grpc/generator_client.py':{'stub','submit'},'/grpc/data_server.py':{'UpdateVariables'},'/inbound/nats_consumer.py':{'_on_message'},'/outbound/realtime_adapters.py':{'write_batch'}}
if M.get_tool(4) is None:
 fd=os.open('/tmp/wh360',os.O_APPEND|os.O_CREAT|os.O_WRONLY,0o600)
 M.use_tool_id(4,'audit')
 def mark(code,phase,l,v):
  t=time.time_ns();n=code.co_name
  if n=='write_batch':
   if code.co_firstlineno>400:return
   a=l['samples']
   if not a:return
   data=(len(a),a[0].batch_id,a[-1].batch_id)
  elif n=='_on_message':data=(l.get('received_ns'),getattr(l.get('batch'),'batch_id','-'))
  elif n in ('_stub','stub'):data=(id(v),)
  elif n=='UpdateVariables':data=(l['request'].gateway_id,)
  elif n=='update':data=(l.get('gateway_id'),)
  elif n in ('submit','update_inputs'):data=(l.get('request_id'),l.get('received_ns'),l.get('expires_ns'),v if isinstance(v,int) else None)
  else:data=(l.get('step',l.get('sequence')),)
  os.write(fd,(' '.join(map(str,(t,os.getpid(),n,phase,*data)))+'\n').encode())
 def start(c,o):
  if not any(c.co_name in v and c.co_filename.endswith(k) for k,v in names.items()):return M.DISABLE
  M.set_local_events(4,c,M.events.PY_RETURN)
  mark(c,'start',sys._getframe(1).f_locals,None)
 def end(c,o,v):mark(c,'end',sys._getframe(1).f_locals,v)
 M.register_callback(4,M.events.PY_START,start)
 M.register_callback(4,M.events.PY_RETURN,end)
 M.set_events(4,M.events.PY_START)
if os.getpid()==1:
 out=os.open('/tmp/ar390',os.O_APPEND|os.O_CREAT|os.O_WRONLY,0o600)
 def log(*args):os.write(out,(' '.join(map(str,(time.time_ns(),*args)))+'\n').encode())
 gc.callbacks.append(lambda ph,x:log('gc',ph,x['generation']))
 names['/application/input_archive.py']={'_store','_lookup'}
 names['/application/runtime.py'].add('reserve_history_space')
 names['/inbound/modbus/server.py']={'_handle_access'}
 names['/application/variable_leases.py']={"update"}
 old=mark
 def mark(code,phase,l,v):
  n=code.co_name;s=l.get('self')
  if n=='_handle_access':
   if phase=='end' and l.get('first_reads'):log('fc04',l['relevant'][0].device_id,l.get('ready'),l['first_reads'])
  elif code.co_filename.endswith("variable_leases.py"):
   if phase=='end':
    for k,x in l['values']:
     if 'readback_' in k:
      z=l["store"]._values.get(k)
      if z:log('version',l["gateway_id"],k,x,z.version,z.updated_at.isoformat())
  elif n=='reserve_history_space':
   if phase=='end' and len(s.request_history)%100==0:log('hot',len(s.request_history),len(s.pending_inputs),s.current_step)
  elif n in ('_store','_lookup'):
   if phase=='start' or n=='_lookup':log(n,phase,len(l.get('rows',())))
   else:log(n,phase,len(l['rows']),s._db.total_changes)
  else:
   if n=='update':log('rpc',phase,l.get('gateway_id'),l.get('endpoint'))
   old(code,phase,l,v)
if os.getpid()==1:
 names['/adapters/inbound/server.py']={'UpdateVariables'}
 before=mark
 first=True
 def mark(c,ph,l,v):
  global first
  if c.co_filename.endswith('/adapters/inbound/server.py'):
   if ph=='start' and first:
    first=False
    log('initial',l['request'].SerializeToString(deterministic=True).hex())
   return
  before(c,ph,l,v)
if os.getpid()==1:
 names['/application/runtime.py'].update({'_snapshot','_deliver'})
 prev390=mark
 def mark(c,ph,l,v):
  if c.co_name in ('_snapshot','_deliver'):
   k=l.get('sequence') if c.co_name=='_snapshot' else l['batch'].sequence
   os.write(fd,f'{time.time_ns()} 1 {c.co_name} {ph} {k}\n'.encode())
  else:prev390(c,ph,l,v)
