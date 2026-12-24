from tests.support import functional_worlds as fw
import inspect,os
from pathlib import Path
s=inspect.getsource(fw.prepare)
i=s.index('        if len(check_listeners')
s=s[:i]+'''        for table,field in [('inst_device','ip'),('task_gateway','listen_host')]:
            for a,b in [('40','47'),('50','57')]:
                print(table,field,a,b,db.execute(f'UPDATE {table} SET {field}=? WHERE {field}=?',(f'192.168.{b}.10',f'192.168.{a}.10')).rowcount)
'''+s[i:].replace('192.168.40.','192.168.47.').replace('192.168.50.','192.168.57.')
exec(s,vars(fw))
for name in ['em','dcems']:
 p=Path(os.environ['D'])/'n7'/name
 fw.prepare(p,manager=name=='em')
 print(name,(p/'config_hash.txt').read_text())
