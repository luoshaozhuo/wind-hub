import pytest,sys,time,os
m=sys.monitoring;m.use_tool_id(4,'ar480')
def line(code,n):
 if n!=918:return m.DISABLE
 x=sys._getframe(1).f_locals
 print('prefix',time.time_ns(),x['committed'],x['category'],x['replay_seen_unavailable'],flush=True)
def start(code,off):
 if code.co_filename.endswith('test_offline_recovery_chain_real.py') and code.co_firstlineno<918:
  m.set_local_events(4,code,m.events.LINE)
 return m.DISABLE
m.register_callback(4,m.events.PY_START,start);m.register_callback(4,m.events.LINE,line);m.set_events(4,m.events.PY_START)
sys.exit(pytest.main(['-q','-s','tests/storage_service/lifecycle/test_offline_recovery_chain_real.py::test_full_offline_recovery_chain_a_to_e','--junitxml='+os.environ['D']+'/extra/logs/recovery.xml']))
