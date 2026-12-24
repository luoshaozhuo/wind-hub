import hashlib,os,re,zipfile,sys
from pathlib import Path
p=Path(os.environ['d']);e=Path(os.environ['e']);r=p/'tools/raw'
risk=re.compile(rb'(?i)-----BEGIN .*PRIVATE KEY|Bearer [A-Za-z0-9._-]{8}|(?:password|token|secret|credential|api_key)["\x27]?\s*[:=]\s*["\x27]?[A-Za-z\d+/_.=-]{8}|://[^\s/]+:[^\s/]+@')
def pack(w,items):
 m=open(e/(w+'.members.tsv'),'w');print('archive\tmember\tbytes\tsha256\twhole\twhole_sha256',file=m)
 idx=0;z=None
 for name,f in items:
  if not f.is_file():continue
  h=hashlib.sha256();parts=[]
  with f.open('rb') as stream:
   large=f.stat().st_size>30*1024**2
   while True:
    b=stream.read(30*1024**2)
    if not b and (parts or f.stat().st_size):break
    if risk.search(b):
     print('REVIEW',name,flush=True);raise SystemExit(5)
    h.update(b)
    if not z or z.fp.tell()>24*1024**2:
     if z:z.close()
     idx+=1;arc=w+f'-{idx:02}.zip';z=zipfile.ZipFile(e/arc,'w',zipfile.ZIP_DEFLATED,compresslevel=3)
    member=name+(f'.part{len(parts)+1:02}' if large else '')
    z.writestr(member,b)
    parts.append((arc,member,len(b),hashlib.sha256(b).hexdigest()))
    if not b:break
  for x in parts:print(*x,name,h.hexdigest(),sep='\t',file=m)
 if z:z.close()
 m.close()
for w in sys.argv[1:]:
 if w=='coldA':
  pack(w,[('restored2',p/'ar1404f9a2240'/'restored2')]);continue
 if w=='restore':
  pack(w,[(k,p/'ar1408f7b286e'/k) for k in ('restored','restored2','restored3')]);continue
 if w=='gate':
  files=[('raw/'+f.name,f) for f in sorted(r.iterdir()) if f.is_file() and not f.is_symlink() and f.name not in ('R','D','N','M2','H','E','U','off','basic','incident','full')]
  for k in ('nodes140','results140','nodesgold','resultsgold','nodesfinal','resultsfinal'):
   files.extend((k+'/'+f.name,f) for f in (p/k).glob('*') if f.is_file())
  files.extend((f.name,f) for f in [p/'host',p/'host2',p/'ui.log',p/'build2',p/'build3'])
 else:
  f=p/w if (p/w).is_file() else r/w
  root=p/f.open().readline().split()[0]
  assert root.name.startswith('ar140')
  files=[('run.log',f)]
  files.extend((a.name,a) for a in sorted(root.iterdir()) if a.name in ('grab','drain','kfinal','tfinal','kread1','kread2','tdread1','tdread2','kread','trace','tdread','agc','agc2','before','after','sources','once','stats') or a.suffix in ('.stream','.err','.restart'))
 pack(w,files)
