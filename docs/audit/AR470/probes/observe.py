import os,sys,time
if os.getpid()==1:
 m=sys.monitoring
 m.use_tool_id(4,'ar460')
 fd=os.open('/tmp/independent',os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600)
 def ts(t):return 0 if not t else int(t.timestamp())*1000000+t.microsecond
 def collect(code,offset):
  try:
   x=sys._getframe(2).f_locals
   if code.co_name=='_observe_state':
    r=x['result'];c=r.command;s=c.spec
    row=(c.request_id,c.command_id,s.device_id,s.point_id,s.value,ts(c.received_at),ts(s.expires_at),ts(r.dispatched_at),ts(r.response_at),ts(r.completed_at),r.state.value)
   else:
    row=(x['device'],x['step'],x['identity'][1],x['received_ns'],x['expires_ns'],x['installed_ns'],str(x['values']))
   os.write(fd,('\t'.join(map(str,row))+'\n').encode())
  except Exception as e:os.write(fd,(type(e).__name__+'\n').encode())
 dg=os.open('/tmp/events460',os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600)
 def line(code,n):
  if n in (342,365,374,392,412):
   x=sys._getframe(1).f_locals
   try:
    if n==374:
     row=('reserve',x['history_key'][1],x['device_id'],x['effective_step'],x['received_ns'],x['expires_ns'],x['verified'])
    elif n==365:row=('replace',x['identity'][1],x['history_key'][1],x['name'])
    else:row=('expired',(x['history_key'] if n==342 else x['identity'])[1])
    os.write(dg,(str(time.time_ns())+' '+ ' '.join(map(str,row))+chr(10)).encode())
   except Exception as e:os.write(dg,(str(e)+chr(10)).encode())
   return
  if n==415:collect(code,n)
  return m.DISABLE if n!=415 else None
 def select(code,offset):
  if code.co_name=='_observe_state' and code.co_filename.endswith('commander/assembly.py'):
   collect(code,offset);return
  if code.co_name in ('_install_inputs','update_inputs') and code.co_filename.endswith('data_generator/application/runtime.py'):
   m.set_local_events(4,code,m.events.LINE)
  return m.DISABLE
 m.register_callback(4,m.events.PY_START,select)
 m.register_callback(4,m.events.LINE,line)
 m.set_events(4,m.events.PY_START)
