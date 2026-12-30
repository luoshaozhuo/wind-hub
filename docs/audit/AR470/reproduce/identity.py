from pathlib import Path
import sys,hashlib
root=Path(sys.argv[1])
print('run containers files image revision manifest_sha256')
for r in sorted(root.glob('ar470*')):
 d=r/'out';s=(d/'source.sha').read_bytes()
 ids=dict(l.split() for l in (d/'checked').read_text().splitlines())
 assert len(ids)==9 and len(s.splitlines())==641
 for cid,ok in ids.items():assert ok=='OK' and (r/(cid+'.sha')).read_bytes()==s
 expected='tree-19669c6da656971a89fbd7b0111427c3c444db30' if r.name=='ar470fix' else '955e2e86fd10dc1917579307362331c8210d9bb0'
 rows=[l.split() for l in (d/'images').read_text().splitlines() if l.endswith(expected)]
 assert len(rows)==9 and len({r[1] for r in rows})==1
 print(r.name,len(rows),len(s.splitlines()),rows[0][1],expected,hashlib.sha256(s).hexdigest())
