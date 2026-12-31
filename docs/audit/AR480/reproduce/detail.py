from pathlib import Path
import sys,json,datetime,collections,math
d,o=map(Path,sys.argv[1:])
def ts(s):return round(datetime.datetime.fromisoformat(s).timestamp()*1e6)
def dist(values):
 a=sorted(values)
 return [len(a),*[a[math.ceil(p*len(a))-1] for p in [.5,.95,.99,1]]] if a else [0]
with open(o/'pttl.tsv','w') as f:
 print('run round key read_start read_end time1_us time2_us old_source_us predicted_expiry_us pttl_ms next_source_us',file=f)
 for name in ['ar480a','ar480hz5sig','ar480hz5','ar480hz10']:
  stream=open(d/name/'reads');keys=next(stream).split()[1:];waiting={}
  for l in stream:
   n,a,b,x,y,z,w,m,r=l.split();lower=int(x)*1000000+int(y);upper=int(z)*1000000+int(w)
   samples={i:ts(s) for batch,(i,s,p) in json.loads(m).items()}
   for k,v in zip(keys,r.split(','),strict=True):
    if v.startswith('nil'):continue
    idx,ttl,q=v.split(':');src=samples[int(idx)];exp=src//1000*1000+500000
    if k in waiting:print(*waiting.pop(k),src,file=f)
    if not lower-2000<=exp-int(ttl)*1000<=upper+2000:waiting[k]=[name,n,k,a,b,lower,upper,src,exp,ttl]
  for row in waiting.values():print(*row,'-',file=f)
with open(o/'cycles.tsv','w') as f:
 print('run scene cycle P_sent Q_sent maxP_wire_ms minQ_budget_after_P_ms maxQ_send_ms_to_deadline',file=f)
 for name in ['ar480b','ar480hz5sig','ar480hz5','ar480hz10']:
  for path in sorted((d/name).glob('*/joined.tsv')):
   data=collections.defaultdict(dict)
   for row in list(open(path))[1:]:
    r=row.split()
    if 'NO_ADMISSION' in r:continue
    data[r[0].rsplit('-',1)[1]][r[3],r[0].rsplit('-',2)[1]]=r
   for cycle,rows in data.items():
    sent=collections.Counter();lat=[];budget=[];actual=[]
    for (dev,a),r in rows.items():
     if a=='q' and (dev,'p') in rows:
      p=rows[dev,'p']
      if p[-1]!='unsent':budget.append((int(r[7])*1000-int(p[12]))/1e6)
     if r[-1]=='unsent':continue
     sent[a]+=1
     if a=='p':lat.append((int(r[12])-int(r[10]))/1e6)
     if a=='q':actual.append((int(r[7])*1000-int(r[10]))/1e6)
    print(name,path.parent.name,cycle,sent['p'],sent['q'],max(lat,default='-'),min(budget,default='-'),max(actual,default='-'),file=f)
with open(o/'partitions.tsv','w') as f:
 print('run topic partition row_count last_offset_plus_one n oldest_ms_p50 p95 p99 max',file=f)
 for name in ['ar480b']:
  for topic in ['control_trace','windhub-history']:
   a=collections.defaultdict(dict)
   for l in open(d/name/(topic+'.rows')):
    r=l.split()
    if r[0]=='K':a[r[1]][int(r[2])]=int(r[3])
   for p,entries in sorted(a.items()):
    age=[]
    for fname in ['lagseries','prestop1','restartlag','drain','lastlag']:
     for l in open(d/name/fname):
      t,_,k,part,c,h,n=l.split()
      if k!=topic or p!=part:continue
      i=0 if c=='None' else int(c)
      if int(n)>0 and i in entries:age.append(round(int(t)/1e6-entries[i],3))
    print(name,topic,p,len(entries),max(entries)+1,*dist(age),file=f)
