from scripts.deployment import station_bundle as bundle
original=bundle._copy
def fixture(db,table,source,**values):
 if table=='task_collector' and values.get('interval_ms')==100:values['interval_ms']=200
 return original(db,table,source,**values)
bundle._copy=fixture
from scripts.deployment.station_bundle import build
from pathlib import Path
import os,json
d=Path(os.environ['D'])
reviews={}
for mode,n in [('dcems',5),('em',2)]:
 a=json.loads((d/'seed/candidate'/mode/'manifest.json').read_text())['feedback']
 assert len(a['points'])==10*n
 assert {(x['device'],x['direction'],x['point'],x['input_register']) for x in a['points']}=={(f'WTG_SIM{i:02}','read','readback_'+s,100+j*2) for i in range(1,11) for j,s in enumerate(['active','reactive','inertia_target','inertia_mode','reactive_blocked'][:n])}
 reviews[mode]=a['digest']
 print(mode,len(a['points']),a['digest'])
build(d/'world',count=10,simulate_remote=True,feedback_reviews=reviews)
