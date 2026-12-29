import sys,gzip,csv,json
from pathlib import Path
o=Path(__file__).parent/Path(sys.argv[1]).name
def read(n):
 with gzip.open(o/n,'rt') as f:yield from csv.reader(f,delimiter='\t')
a,m,c=map(int,(o/'clock').read_text().split());offset=(a+c)//2-m
times=list(map(int,(o/'change').read_text().split())) if (o/'change').exists() else []
by={r[3]:r for r in read('internal.tsv.gz')}
inputs={}
for r in read('inputs.tsv.gz'):
 if r[7]!='good':inputs.setdefault((r[0],r[5]),[]).append(r[6])
with open(o/'deviations.tsv','w') as f:
 for ix,t,num,dev,axis,status,cid,_ in read('plan.tsv.gz'):
  if status=='expected':continue
  r=by.get(ix);x=json.loads(r[6])[0][1] if r else {}
  claim=round(x.get('claimed_monotonic',0)*1e9)+offset if x else 0
  admin=any(u<=claim<v for u,v in zip(times[::2],times[1::2]))
  print(ix,num,dev,axis,status,cid,r[2] if r else '-',claim,admin,x.get('decision'),','.join(inputs.get((ix,dev),[])) or '-',sep='\t',file=f)
