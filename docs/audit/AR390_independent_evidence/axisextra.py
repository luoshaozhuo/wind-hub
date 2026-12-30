"""独立计划按固定窗生成，决策缺失不扣分母。"""
import csv,gzip,json,sys,collections
from pathlib import Path
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
def read(n):
 with (gzip.open(o/n,'rt') if n.endswith('.gz') else open(o/n)) as f:yield from csv.reader(f,delimiter='\t')
cmd={x[2]:x for x in read('commands.tsv')}
wire={x[0] for x in read('paired.tsv')}
fb={x[1]:x[7] for x in read('strict.tsv.gz')}
a,b=[int((d/x).read_text()) for x in ('BEGIN','END')]
count=90 if d.name.startswith('reentry') else (b-a)//200000000
assert b-a==count*200000000
by=collections.defaultdict(list)
for r in read('internal.tsv.gz'):by[int(r[3])].append(r)
s=collections.Counter(); seen=set()
with gzip.open(o/'plan.tsv.gz','wt') as f:
 for ix in range(count):
  num=3 if d.name=='stepb' else 9 if d.name.startswith('blocked') or (d.name.startswith('reentry') and 30<=ix<60) else 10
  wanted={(f'WTG_SIM{i:02}',ch) for i in range(1,num+1) for ch in 'PQ'}
  s['plan']+=len(wanted);s['slot']+=bool(by[ix]);s['multi']+=len(by[ix])>1
  rec=collections.defaultdict(list)
  for r in by[ix]:
   for cid in filter(None,r[7].split(',')):
    x=cmd[cid];rec[x[3],'Q' if 'reactive' in x[4] else 'P'].append(cid)
  for key in sorted(wanted|rec.keys()):
   for j,cid in enumerate(rec[key] or ['-']):
    status='missing' if cid=='-' else 'extra' if key not in wanted or j else 'expected'
    s[status]+=1
    if cid!='-':
     s['repeat']+=cid in seen;seen.add(cid);s['accepted']+=1
     x=cmd[cid];s['success']+=x[8]=='SUCCEEDED';s['applied']+=x[10]=='APPLIED';s['paired']+=cid in wire;s['matched']+=fb[cid]=='linked'
    print(ix,a+ix*200000000,by[ix][0][1] if by[ix] else '-',*key,status,cid,fb.get(cid,'-'),sep='\t',file=f)
s['unmatched']=s['accepted']-s['matched'];s['wallonly']=sum(x[0]=='main' and x[2] not in seen for x in cmd.values())
print(d.name,s);(o/'result.json').write_text(json.dumps(s,sort_keys=True))
