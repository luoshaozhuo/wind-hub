from tests.support.qualification_stack import world_for
from tests.support.qualification_vendor import vendor_resources
import os,sys,hashlib,json,subprocess
from pathlib import Path
root=Path(os.environ["D"])/sys.argv[1];p=sys.argv[2];profile=sys.argv[3];prefix='WIND_HUB_'+p.split('-')[1].upper()+'_'
if sys.argv[4]=='create':
 w=world_for(root,profile,30)
 (root/'dcems').symlink_to('world')
 print(profile,hashlib.sha256((w/'data.json').read_bytes()).hexdigest())
else:
 os.environ[prefix+('FLEET_VENDOR_PROJECT' if profile=='capacity' else 'VENDOR_PROJECT')]=p
 os.environ[prefix+'DCEMS_URL']='https://127.0.0.1:19443'
 os.environ[prefix+'DCEMS_DATABASE']=subprocess.check_output(['docker','exec',p+'-dc-ems-db-1','printenv','POSTGRES_DB']).decode().strip()
 v=vendor_resources(p,root/'world',prefix,profile)
 print(profile,p,v['image_id'],v['plant_id'])
 print('missing quality mapping',not os.getenv(prefix+'DCEMS_SQL'))
