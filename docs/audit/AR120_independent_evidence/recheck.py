"""从归档分片独立计算原件摘要。以证据目录为当前目录运行。"""
from pathlib import Path
import csv,hashlib,zipfile,re
members={}
for path in Path('.').glob('*.zip'):
 with zipfile.ZipFile(path) as z:
  for n in z.namelist():
   assert n not in members,n
   members[n]=path
count=0
for row in csv.DictReader(open('reassemble.tsv'),delimiter='\t'):
 n=row['path'];parts=int(row['parts']);total=0;h=hashlib.sha256()
 for i in range(1,parts+1):
  m=n if parts==1 else n+('.part%02d'%i)
  with zipfile.ZipFile(members[m]) as z,z.open(m) as f:
   while b:=f.read(1048576):
    if b'.owner' in b or b'.pending.json' in b:
     if re.search(rb'[a-f0-9]{64}\.(owner|pending\.json)',b):print('review path',m)
    total+=len(b);h.update(b)
 assert total==int(row['size']) and h.hexdigest()==row['sha256'],n
 count+=1
print('Verified reassembled originals',count)
