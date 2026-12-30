from pathlib import Path
import sqlite3,sys,shutil
from tests.support.functional_worlds import ConfigurationReader,pb
d=Path(__file__).parent
p,w=sys.argv[1:]
root=d/(p+'live');root.mkdir(mode=0o700)
c=sqlite3.connect(':memory:')
for n,f in [('a',p+'.db'),('b',w+'/configuration.sqlite3')]:c.execute(f'attach ? as {n}',(str(d/f),))
for t, in c.execute("select name from a.sqlite_master where type='table'"):
 x,y=[c.execute(f'select * from {n}."{t}"').fetchall() for n in 'ab']
 if x!=y:
  cols={r[1] for r in c.execute(f'pragma a.table_info("{t}")') if any(a[r[0]]!=b[r[0]] for a,b in zip(x,y))}
  print(t,cols);assert t=='serv_configuration' and len(x)==len(y)==1 and cols<={'port','bind_host','sqlite_path','backup_root','max_concurrent_queries','hostname','max_workers'}
f=root/'configuration.sqlite3'
shutil.copyfile(d/(p+'.db'),f)
r=ConfigurationReader(f)
s={r.get_runtime_config(k,n).config_hash for k,n in [(pb.SERVICE_COMMANDER,'commander-main'),(pb.SERVICE_SINK,'sink-main'),(pb.SERVICE_STORAGE,'storage-main'),(pb.SERVICE_COLLECTOR,'collector'),(pb.SERVICE_ENERGY_EVALUATOR,'ee-main'),(pb.SERVICE_DATA_GENERATOR,'data-generator'),(pb.SERVICE_GATEWAY,'gateway-g2'),(pb.SERVICE_ENERGY_MANAGER,'energy-manager-main') if w!='dcems' else (pb.SERVICE_GATEWAY,'gateway-g1')]}
assert len(s)==1;print(s);(root/'config_hash.txt').write_text(s.pop())
