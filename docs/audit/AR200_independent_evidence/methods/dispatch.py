"""Apply only to a private, isolated vendor simulation directory."""
from pathlib import Path
import hashlib,json,sys
p=Path(sys.argv[1])
s=p/'dcems-scope.json'
scope=json.loads(s.read_text())
assert scope['simulation_only'] is True
f=p/'data.json'
assert scope['catalog_sha256']==hashlib.sha256(f.read_bytes()).hexdigest()
a=json.loads(f.read_text())
r,=[r for r in a['emsConfig'] if r['varPath']=='iCtrlLogicPoint']
assert r['val']=='2' and '0改进版' in r['configDescr']
print('before',scope['catalog_sha256'],r['configDescr'])
r['val']='0'
f.write_text(json.dumps(a,ensure_ascii=False))
scope['catalog_sha256']=hashlib.sha256(f.read_bytes()).hexdigest()
s.write_text(json.dumps(scope,indent=2))
print('after',scope['catalog_sha256'],r['varPath'],r['val'])
