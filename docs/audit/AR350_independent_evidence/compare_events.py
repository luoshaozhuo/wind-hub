from pathlib import Path
import json,sys,datetime,csv,ast
d=Path(sys.argv[1]);o=Path(__file__).parent/d.name
def read(f):
 for line in (d/f).open():
  if not line.startswith('{'):continue
  x=json.loads(line)
  if 'detail' in x:yield x['detail']['summary']
  else:yield from x.get('items',x.get('preview',[]))
def key(x):return x['target_id'],round(datetime.datetime.fromisoformat(x['window']['start']).timestamp()*1e6)
def compare(x):
 return [x.get(k) for k in 'event_id target_id window task_id rule_id original_verdict reason quality sample_count metrics'.split()]
st={(dev,int(t)):ast.literal_eval(b) for dev,t,a,b,ok in csv.reader(open(o/'statistics.tsv'),delimiter='\t')}
groups=['list','trial','again','persisted.jsonl'] if (d/'persisted.jsonl').exists() else ['detail.jsonl']
table=[]
for g in groups:
 rows=list(read(g));table.append({key(x):x for x in rows});assert len(rows)==len(table[-1])
for k,v in sorted(st.items()):
 x=table[0].get(k)
 if not x: print(*k,'ABSENT');continue
 metrics={m['name']:m.get('value') for m in x['metrics']}
 a=[int(x['sample_count'])]+[metrics.get('sample_interval_'+n+'_ms') for n in ['median','max','p99']]
 print(*k,x.get('event_id'),a==v,*[compare(x)==compare(other.get(k,{})) for other in table[1:]])
