from tests.support.qualification_stack import world_for,environment
import sqlite3,json,tempfile
from pathlib import Path
for profile in ['common','control','control_safety','dcems_control','three_exit']:
 with tempfile.TemporaryDirectory() as tmp:
  w=world_for(Path(tmp),profile)
  for dev,blob in sqlite3.connect(w/'configuration.sqlite3').execute("select device_id,control from task_gateway where gateway_id='gateway-g1' and enabled=1"):
   t=json.loads(blob).get('target',{})
   print(profile,dev,t.get('kind'),t.get('token_env'))
