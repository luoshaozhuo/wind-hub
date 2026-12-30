"""核验报告短场主表、补丁身份及否决结论。"""
from pathlib import Path
import csv,sys
report=Path('REPORT.md').read_text()
m=Path(sys.argv[1])
fields=['accepted','ack','installed','explicit_replace','unsent','strict','GOOD']
windows={}
with open(m/'AR460/axes.tsv') as f:
 for r in csv.DictReader(f,delimiter='\t'):
  total=windows.setdefault(r['scene'],[0]*len(fields))
  for i,k in enumerate(fields):total[i]+=int(r[k])
assert len(windows)==8
for scene,row in windows.items():
 line='|'+scene+'|'+'|'.join(map(str,row))+'|'
 assert line in report,line
for i in [3,4]:assert Path('patches/tree'+str(i)).read_text().strip() in report
for name in ['SYSTEM_GATE','RELEASE_GATE','PRODUCTION_READY']:
 value=dict(line.split('=',1) for line in (m/'verdict.txt').read_text().splitlines() if '=' in line)[name]
 assert '|'+name+'|'+value+'|' in report
print('REPORT_MAIN_TABLE_DIFF=0')
