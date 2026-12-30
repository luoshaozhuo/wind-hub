import sqlite3,json
from pathlib import Path
assert not Path('/ee/ee.db-wal').exists()
c=sqlite3.connect('file:/ee/ee.db?mode=ro&immutable=1',uri=True)
c.row_factory=sqlite3.Row
for table,fields in [('ee_event','*'),('ee_coverage','farm,scope,task,target,first,last,status,events,samples,pending,reason,checked,retry,revision')]:
 for r in c.execute(f'select {fields} from {table}'):
  j=dict(r)
  if table=='ee_event':j['result']=json.loads(j['result'])
  print(json.dumps([table,j],separators=(',',':')))
