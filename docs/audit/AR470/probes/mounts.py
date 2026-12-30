import os,json,subprocess
root=os.environ['D'];p=os.environ['p']
def run(*args):return subprocess.check_output(args,text=True)
for r in ['configuration','storage','commander','data-generator','energy-manager','energy-evaluator','sink','collector','gateway-g2']:
 name=p+'-'+r+'-1'
 db=json.loads(run('docker','inspect',name))[0]
 print(r,db['Id'][:12],db['Image'],db['Config']['User'],db['HostConfig']['NanoCpus'],db['HostConfig']['Memory'])
 for m in db['Mounts']:
  if m['Destination'] in ('/run/records','/run/record-status','/app/record-buffer'):
   print('mount',m['Source'].replace(root,'$D'),m['Destination'],m['RW'])
 print(run('docker','exec',name,'python','-c',"""import os
for f in ['/run/records','/run/record-status','/app/record-buffer']:
 if os.path.isdir(f):print(f,os.getuid(),os.access(f,os.R_OK),os.access(f,os.W_OK))
""").strip())
