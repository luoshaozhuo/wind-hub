from pathlib import Path
import os,sys,shutil,re
d=Path(os.environ['D']);e=d/'material';e.mkdir(exist_ok=True)
def add(src,dst,log=False):
 assert src.is_file() and not src.is_symlink(),src
 dst.parent.mkdir(parents=True,exist_ok=True)
 if log:
  with src.open('rb') as inp,dst.open('wb') as out:
   block=False
   for line in inp:
    if b'-----BEGIN ' in line:block=True
    if block:
     if b'-----END ' in line:block=False
     continue
    line=line.replace(str(d).encode(),b'$WORK').replace(str(Path.home()).encode(),b'$HOME')
    if pattern.search(line) or private and private in line:line=b'[sensitive line removed]\n'
    out.write(line)
 else:
  if not dst.exists():os.link(src,dst)
private=os.getenv('R5_TD_PASS','').encode()
pattern=re.compile(rb'(?i)(?:bearer\s|authorization\s*[\x22\x27]?\s*[:=]|(?:passw(?:or)?d|token|secret|api_key|license_code|credential|private_key|access_key)\s*[\x22\x27]?\s*[:=]|://[^/\s]+:[^/\s]+@|BEGIN .*PRIVATE KEY)')
scenes='b3 b4 C1 D1 D2 C2 B2 A2 field'.split()
for run in sys.argv[1:]:
 base=d/run
 for z in scenes:
  if not (base/z).exists():continue
  for f in (base/z).iterdir():
   if f.name in 'window on off watch watcherr caperr vendor.ws forward submits'.split() or f.suffix in ['.frames','.tsv','.err']:
    add(f,e/run/z/f.name,f.suffix=='.err' or f.name in ['watcherr','caperr'])
 for f in base.iterdir():
  if not f.is_file():continue
  if f.name in 'metrics pages events dgcheck ee.jsonl generation reads sink.times lagseries lagstop drain prestop1 prestop2 restartlag lastlag tdstats trace.rc td.oom verification first initial.ws initial.off'.split() or f.suffix in ['.rows','.slots','.fault','.offset','.sha'] or f.name.startswith('trace.rows.'):
   add(f,e/run/f.name)
  elif f.suffix in ['.log','.err','.ferr'] or f.name in 'finalquery init queries q1 tables on off stacks stop-events1 stop-events2 trace.err.1 trace.err.2'.split():
   add(f,e/run/f.name,True)
 for name in ['out','first']:
  if not (base/name).is_dir():continue
  for f in (base/name).iterdir():
   if f.name in 'source.sha checked mounts images identity.log'.split():add(f,e/run/name/f.name,True)
 print(run,flush=True)
