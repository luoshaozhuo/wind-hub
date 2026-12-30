import tarfile,sys,hashlib,json,subprocess,pathlib
for f in pathlib.Path(sys.argv[1]).glob('*.tar'):
 print(f.name,hashlib.file_digest(f.open('rb'),'sha256').hexdigest())
 with tarfile.open(f) as z:
  for a in json.load(z.extractfile('manifest.json')):
   cfg=z.extractfile(a['Config']).read();cid='sha256:'+hashlib.sha256(cfg).hexdigest()
   diffs=json.loads(cfg)['rootfs']['diff_ids']
   print('archive',a['RepoTags'],cid)
   for layer,diff in zip(a['Layers'],diffs,strict=True):print(layer,hashlib.file_digest(z.extractfile(layer),'sha256').hexdigest(),diff)
   for name in (['dc-ems-server:1.1.4-583d5da','dc-ems-server:1.1.4-583d5da-local'] if f.stem=='dc-ems-server' else ['timescale/timescaledb:2.7.0-pg14','dc-ems-timescaledb:2.7.0-pg14']):
    image=json.loads(subprocess.check_output(['docker','image','inspect',name]))[0]
    print(name,image['Id'],cid==image['Id'],diffs==image['RootFS']['Layers'])
