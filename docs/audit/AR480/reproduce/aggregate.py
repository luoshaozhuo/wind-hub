from pathlib import Path
import sys,collections,math,json,datetime
d=Path(sys.argv[1])
pairs=['b3','b4','C1','D1','D2','C2','B2','A2']
quant={}
def emit(label,name,x):
 if not x:return
 x=sorted(x);vec=[round(x[math.ceil(p*len(x))-1],6) for p in [.5,.95,.99,1]]
 quant[label,name]=vec
 print(label,name,len(x),*vec,sep='\t')
def pool():return collections.defaultdict(list)
print('window','measurement','n','p50','p95','p99','max',sep='\t')
for label in pairs:
 z=d/label
 if not (z/'joined.tsv').exists():continue
 lo,hi=map(int,(z/'window').read_text().split())
 dat=pool();clocks=pool();fb=pool()
 for row in list(open(z/'joined.tsv'))[1:]:
  if 'NO_ADMISSION' in row or 'unsent' in row:continue
  cycle,rid,cid,dev,axis,val,recv,deadline,terminal,state,send,gw,ans,u,x,y,step,identity,stop,hit,seq=row.split()
  recv,deadline,terminal,send,gw,ans,u,x,y,hit=map(int,(recv,deadline,terminal,send,gw,ans,u,x,y,hit))
  dat['admission_send_ms'].append((send-recv*1000)/1e6)
  dat['wire_response_ms'].append((ans-send)/1e6)
  dat['admission_terminal_ms'].append((terminal-recv)/1e3)
  if u:dat['dg_install_ms'].append((y-u)/1e6)
  if hit:dat['feedback_ms'].append((hit-terminal)/1e3)
  clocks[dev,axis].append(send)
 for v in clocks.values():dat['wire_interval_ms'].extend((b-a)/1e6 for a,b in zip(v,v[1:]))
 plan=sorted({int(l.split()[1]) for l in open(z/'plan.tsv') if l.split()[3]=='p' and l.split()[-1]=='1'})
 dat['snapshot_interval_abs_error_ms']=[abs((b-a)/1000-200) for a,b in zip(plan,plan[1:])]
 for line in open(z/'fb.tsv'):
  seq,dev,point,t,q,val=line.split()
  ns=round(datetime.datetime.fromisoformat(t).timestamp()*1e6)*1000
  if lo<=ns<hi and point=='readback_active' and q=='good':fb[dev].append(ns)
 for v in fb.values():
  v.sort();dat['good_P_interval_ms'].extend((b-a)/1e6 for a,b in zip(v,v[1:]))
 dat['good_P_count_by_device']=[len(v) for v in fb.values()]
 for role in ['commander','collector','gateway-g2']:
  counts=collections.Counter()
  for line in open(z/(role+'.frames')):
   if line.startswith('ready'):continue
   t,ip,s,a,seq,b=line.split()
   if lo<=int(t)<hi:counts[(int(t)-lo)//10**9]+=len(b)//2
  dat[role+'_payload_Bps']=[counts[i] for i in range((hi-lo)//10**9)]
 if (d/'metrics').exists():
  prev={}
  for line in open(d/'metrics'):
   if line.strip().isdigit():tick=int(line);continue
   if not lo<=tick<hi:continue
   if line.startswith('/run/') and '{' in line:
    name,value=line.split(' ',1);j=json.loads(value)
    if not lo<=int(j['observed'])*10**9<hi:continue
    if prev.get(name)==j['observed']:continue
    prev[name]=j['observed']
    dat[name[19:]+'_pending'].append(j['counts']['backlog'])
   elif 'usage_usec' in line and 'VmRSS' in line:
    a=line.split();role=a[0]
    dat[role+'_RSS_KiB'].append(int(a[a.index('VmRSS:')+1]));dat[role+'_threads'].append(int(a[-1]))
    cpu=int(a[2]);throttle=int(a[a.index('throttled_usec')+1])
    if role in prev:
     t,c,h=prev[role]
     dat[role+'_cpu_pct'].append((cpu-c)*1e5/(tick-t));dat[role+'_throttled_ms'].append((throttle-h)/1000)
    prev[role]=tick,cpu,throttle
 for name,v in sorted(dat.items()):emit(label,name,v)
for f,b in zip(pairs[:4],pairs[::-1][:4]):
 for a,name in sorted(quant):
  if a==f and (b,name) in quant:print(b+'-'+f,name,'delta',*(round(y-x,6) for x,y in zip(quant[f,name],quant[b,name])),sep='\t')
