import csv,json,sys,datetime,collections,statistics,ast
from pathlib import Path
w=sys.argv[1];log=Path('raw')/w;p=Path(next(log.open()).split()[0]);w+=sys.argv[2];out=Path('out');out.mkdir(exist_ok=True)
def tab(n,h):
 f=csv.writer((out/(w+n+'.tsv')).open('w'),delimiter='\t',lineterminator='\n');f.writerow(h.split());return f.writerow
def stamp(t):return datetime.datetime.fromisoformat(t).timestamp()
alloc=tab('cycles','cycle instant target reportedAllocated remaining device available measured low high set reason')
steps=[];pending={};commands={};outcomes={};actual={};fb={};req={};counts=collections.Counter()
cutoff=float("inf")
for l in (p/('agc'+sys.argv[2])).open():
 try:x=json.loads(l)
 except ValueError:continue
 k=x['kind'];r=x['data'];counts[k]+=1
 if k=="scope" and r.get("accepted"):cutoff=stamp(r["processed_at"])
 if k=='order':pending[r['request_id']]=r
 if k=='receipt' and r.get('accepted') and r.get('target_valid'):
  order=pending.pop(r['request_id']);assert order['target']==r['accepted_target']
  steps.append((stamp(r['processed_at']),stamp(order['expires_at']),order['target'].get('p_agc_kw',order['target'].get('q_avc_kvar',0))))
 if k=='control_execution':
  d=r['data']
  for i in d['items']:commands[i['command_id']]=[d['cycle_id'],d['request_id'],i['device_id'],i['progress']]
 if k=='device_control' and (a:=r['data'].get('allocation')):
  states={s['device_id']:s for s in a['device_states']}
  for i in a.get('allocations',[]):
   s=states[i['device_id']]
   alloc([a['cycle_id'],a['snapshot_at'],a.get('requested_total'),a.get('allocated_total'),a.get('unallocated_total',0),i['device_id'],s.get('p_avail'),s.get('p_meas'),i.get('q_lower_kvar' if w.startswith('Q') else 'p_lower_kw'),i.get('q_upper_kvar' if w.startswith('Q') else 'p_upper_kw'),i.get('q_set_kvar' if w.startswith('Q') else 'p_set_kw'),i.get('reason')])
print(counts,'gaps',sum(y[0]>x[1] for x,y in zip(steps,steps[1:])),len(commands))
for l in log.open():
 if 'windhub.commander.audit b' in l:
  x=json.loads(ast.literal_eval(l.split('windhub.commander.audit ',1)[1]));c=x['command_id']
  if x['event_type']=='COMPLETED':outcomes[c]=x['outcome']
  if x['event_type']=='ACCEPTED':req[c]=x.get('requested_value')
  if x['event_type']=='FEEDBACK':fb[c]=x.get('feedback_state')
 if 'ACTUAL ' in l:
  v=l.split('ACTUAL ',1)[1].split()
  if len(v)==5:actual[v[0]]=v[1:]
record=tab('control','command cycle request device progress requested terminal feedback modelDevice execution step generation')
for c,v in commands.items():record([c,*v,req.get(c),outcomes.get(c),fb.get(c),*actual.get(c,['']*4)])
print(collections.Counter((v[2],v[3],outcomes.get(c),fb.get(c),actual.get(c,['',''])[1]) for c,v in commands.items()))
grid=tab('grid','instant quality actualKvar targetKvar errorKvar' if w.startswith('Q') else 'instant quality actualKW targetKW errorKW');groups=collections.defaultdict(list)
for l in (p/'grab').open():
 if l.startswith('V ') and (' GRID_SIM01 {"point_id":"sim_reactive_power__grid_sim"' if w.startswith('Q') else ' GRID_SIM01 {"point_id":"sim_active_power__grid_sim"') in l:
  x=json.loads(l.split(' ',3)[3]);t=stamp(x['sample_time']);val=x['value']/1000 if x['quality']=='good' else None
  target=next((z for start,end,z in reversed(steps) if start<=t<min(end,cutoff)),None)
  grid([x['sample_time'],x['quality'],val,target,val-target if val is not None and target is not None else ''])
  if val is not None and target:groups[target].append((t,val))
for z,vs in groups.items():
 start=next(t for t,_,k in steps if k==z)
 print(z,len(vs),vs[-1][0]-start,statistics.mean(x for t,x in vs if t>vs[-1][0]-5),max(abs(x-z) for t,x in vs if t>vs[-1][0]-5))
