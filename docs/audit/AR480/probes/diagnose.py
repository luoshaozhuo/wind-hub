import os,sys,traceback
os.environ['WIND_HUB_QUALIFICATION']='1'
from scripts import ci_gate as g
shared={}
for name in g.MODULE_SUITES:
 print('BEGIN',name,flush=True)
 try:
  ok=g.module_gate(name,'all',None,shared=shared)
  print('END',name,ok,flush=True)
 except Exception:
  traceback.print_exc()
  print('ABORT',name,flush=True)
