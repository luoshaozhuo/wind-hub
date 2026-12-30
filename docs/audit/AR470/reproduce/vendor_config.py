import hashlib,json,sys,tarfile
digests={}
with tarfile.open(fileobj=sys.stdin.buffer,mode="r|*") as a:
 for m in a:
  if not m.isfile(): continue
  f=a.extractfile(m)
  if m.name=='manifest.json': entries=json.load(f)
  else:digests[m.name]=hashlib.file_digest(f,'sha256').hexdigest()
for e in entries:print(e["RepoTags"],digests[e["Config"]])
