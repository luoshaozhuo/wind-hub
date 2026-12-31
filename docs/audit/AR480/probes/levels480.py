from pathlib import Path
import os,gzip,json,shutil
d=Path(os.environ['D'])
origin=Path('/tmp/windhub-d12-evidence-mkuh62wz')
assert str(origin) in (d/'gate/system.log').read_text()
for f in origin.rglob('*.jsonl.gz'):
 p=d/'material/gates/d12'/f.stem;p.parent.mkdir(exist_ok=True,parents=True)
 p.write_bytes(gzip.decompress(f.read_bytes()))
for f in origin.rglob('storage-*-failure.json'):
 dst=d/'material/levels'/('joint' if f.parent.name=='joint' else 'single')
 dst.mkdir(exist_ok=True,parents=True)
 for x in f.parent.iterdir():
  if x.is_file() and x.suffix in ('.json','.jsonl'):shutil.copyfile(x,dst/x.name)
