"""逐事件核对发布流与停机后的只读 Commander 日志，单列未发布数量。"""
import ast,collections,hashlib,json,sqlite3,sys,shutil
from pathlib import Path
d=Path(sys.argv[1])
c=sqlite3.connect((d/'cmd/events.db').resolve().as_uri()+'?mode=ro',uri=True)
assert c.execute("pragma quick_check").fetchone()==('ok',)
def digest(e):
 e.pop("event_seq",None)
 return hashlib.sha256(json.dumps(e,sort_keys=True).encode()).digest()
events={}
duplicates=0
for i,l in enumerate(open(d/'audit-stream'),1):
 n,subject,record=l.split(' ',2);assert int(n)==i and subject=='windhub.commander.audit'
 e=json.loads(ast.literal_eval(record));k=e['event_id'];v=digest(e)
 if k in events:assert events[k]==v;duplicates+=1
 events[k]=v
counts=collections.Counter();pending=collections.Counter()
print('JS',i,'duplicate',duplicates)
with open((d/'journal.log').resolve(),'x') as out:
 for j,(data,kind,ts) in enumerate(c.execute('select payload,event_kind,published_ms from command_events order by rowid'),1):
  e=json.loads(data);k=e['event_id'];v=events.pop(k,None)
  if v:assert v==digest(e),k
  counts[kind,'seen' if v else 'absent',bool(ts)]+=1
  if not ts:pending[e['occurred_at'][:16]]+=1
  if kind in ('ACCEPTED','COMPLETED'):print(j,'journal',data,file=out)
 with open(d/"audit-stream") as src:
  for l in src:
   data=ast.literal_eval(l.split(" ",2)[2]);e=json.loads(data)
   if e["event_id"] in events and e["event_type"] in ("ACCEPTED","COMPLETED"):print(0,"stream",data,file=out)
 with open(d/'dgexec') as src:shutil.copyfileobj(src,out)
print('sqlite',j,'unseen_in_sqlite',len(events),counts,sorted(pending.items()))
