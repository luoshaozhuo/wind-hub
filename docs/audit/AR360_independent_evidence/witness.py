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
