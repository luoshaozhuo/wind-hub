import pytest,sys,subprocess,os,time,threading,pathlib
dest=pathlib.Path(os.environ['D'])/'extra/logs'
def watch(project):
 name=project+'-gateway-g1-1'
 for t in range(100):
  r=subprocess.run(['docker','inspect','-f','{{.State.Status}} {{.State.ExitCode}} {{.Image}}',name],capture_output=True,text=True)
  if r.returncode==0:
   if r.stdout.startswith('exited') or t==25:
    print(time.time_ns(),name,r.stdout,flush=True)
    with open(dest/('g1-'+project+'.log'),'wb') as f:subprocess.run(['docker','logs','-t',name],stdout=f,stderr=f)
    if r.stdout.startswith('exited'):break
  time.sleep(.3)
def start(c,n):
 if c.co_name=='start_group' and c.co_filename.endswith('tests/support/qualification_stack.py'):
  x=sys._getframe(1).f_locals
  if 'gateway_g1' in x['group']:threading.Thread(target=watch,args=(x['project'],),daemon=True).start()
  return
 return m.DISABLE
m=sys.monitoring;m.use_tool_id(4,'INT11');m.register_callback(4,m.events.PY_START,start);m.set_events(4,m.events.PY_START)
sys.exit(pytest.main(['-q','-s','tests/cross_module/common_rpc/test_common_real.py','--junitxml='+str(dest/'watchcommon.xml')]))
