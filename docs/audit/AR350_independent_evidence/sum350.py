import ast,gzip,csv,collections
from pathlib import Path
p=Path(__file__).parent
def read(f):
 with (gzip.open(f,'rt') if f.suffix=='.gz' else open(f)) as src:yield from csv.reader(src,delimiter='\t')
s=collections.Counter();ee=collections.Counter()
with open(p/'matrix.tsv','w') as out:
 print('scene slots want accepted success applied wire strict p q duplicates candidates recalled pass incomplete na discrepancy'.replace(' ','\t'),file=out)
 for m in [x+str(i) for x in ['healthy','cold','blocked','reentry'] for i in range(1,4)]+['stationb','stepb','stablea','rampa','clock2cpu']:
  d=p/m
  if not (d/'strict.tsv.gz').exists():continue
  c=collections.Counter()
  if (d/'internal.txt').exists():
   v=ast.literal_eval((d/'internal.txt').read_text().split(' ',1)[1]);c.update({k:v[k] for k in ['slots','want']})
  seen=set();wire=set(x[0] for x in read(d/'paired.tsv'))
  for x in read(d/'commands.tsv'):
   if x[0]!='main':continue
   c['accepted']+=1;c['success']+=x[8]=='SUCCEEDED';c['applied']+=x[10]=='APPLIED';c['wire']+=x[2] in wire
   c['p']+='active_power' in x[4] and 'reactive' not in x[4];c['q']+='reactive_power' in x[4];c['duplicates']+=x[2] in seen;seen.add(x[2])
  c['strict']=sum(x[0]=='main' and x[7]=='linked' for x in read(d/'strict.tsv.gz'))
  if (d/'verified.tsv').exists():
   for x in read(d/'verified.tsv'):
    if len(x)<11: c['online_only']+=1;continue
    c['candidates']+=1;c['recalled']+=x[6]!='ABSENT';c['pass']+=x[6]=='PASS';c['incomplete']+=x[6]=='INCOMPLETE';c['na']+=x[6]=='NOT_APPLICABLE'
    c['discrepancy']+=x[6]!=x[10].split('.')[0]
  if m!='clock2cpu':ee.update({k:c[k] for k in ['candidates','recalled','pass','incomplete','na','discrepancy','online_only']})
  if m[-1].isdigit():s.update(c)
  print(m,*[c[k] for k in 'slots want accepted success applied wire strict p q duplicates candidates recalled pass incomplete na discrepancy'.split()],sep='\t',file=out)
print(s,ee)
