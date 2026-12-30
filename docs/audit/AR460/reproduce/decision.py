from pathlib import Path
import sys,re
d,m=map(Path,sys.argv[1:])
def lag(root,name):
 return sum(int(t[6]) for t in map(str.split,open(root/name)) if t[2]=='control_trace')
def summary(root):
 return {x[0]:int(x[1]) for x in map(str.split,open(root/'new.txt')) if len(x)==2}
def check(name,failed):
 print(name,'FAIL' if failed else 'REVIEW_REQUIRED',sep='=')
 return failed
block=False
for ver,base,path in [('T',d,m),('tree3',d/'pool',m/'pool')]:
 stats=summary(path)
 rc=re.findall(r'storage-1 sha256:\w+ exited (\d+)',(base/'end.log').read_text())
 print(ver,'accepted',stats['accepted'],'ack',stats['ack'],'installed',stats['installed'],'strict',stats['strict'],'lagstop',lag(base,'lagstop'),'lastlag',lag(base,'lastlag'),'exit',rc)
 failure=check(ver+'_STORAGE_RECOVERY',rc!=['0','0'] or lag(base,'lastlag')>0)
 if ver=='T':block |= failure
nil=int((m/'services.txt').read_text().splitlines()[0].split()[8])
print('observed_nil',nil)
block |= check('REDIS_FRESHNESS_OBSERVATION',nil>0)
for g in ['system','release']:
 block |= check(g.upper()+'_GATE',int((d/'out'/(g+'.rc')).read_text())!=0)
print('PRODUCTION_READY=' + ('NO' if block else 'REVIEW_REQUIRED'))
