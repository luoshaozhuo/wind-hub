from pathlib import Path
import zipfile,hashlib,csv,sys
p=Path('AR120_independent_evidence')
def digest(f):return hashlib.file_digest(f,'sha256').hexdigest()
ls=[['archive','path','size','archive_sha256']]
for z in sorted(p.glob('*.zip')):
 with zipfile.ZipFile(z) as a:
  assert len(a.namelist())==len(set(a.namelist()))
  for obj in a.infolist():
   with a.open(obj) as f:ls.append([z.name,obj.filename,str(obj.file_size),digest(f)])
if 'create' in sys.argv:
 csv.writer(open(p/'index.tsv','w'),delimiter='\t',lineterminator='\n').writerows(ls)
assert ls==list(csv.reader(open(p/'index.tsv'),delimiter='\t'))
paths=sorted([Path('AR120_independent.md')]+[f for f in p.iterdir() if f.name!='sha256.txt'])
s=''.join(f'{digest(f.open("rb"))}  {f}\n' for f in paths)
if 'create' in sys.argv:(p/'sha256.txt').write_text(s)
assert s==(p/'sha256.txt').read_text()
print('verified',len(paths),'outer',len(ls)-1,'inner')
