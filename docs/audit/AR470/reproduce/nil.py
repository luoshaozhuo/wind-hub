import sys,json,datetime
from pathlib import Path
d=Path(sys.argv[1]);f=open(d/'reads');keys=next(f).split()[1:];last={};gaps={}
def us(s):return round(datetime.datetime.fromisoformat(s).timestamp()*1e6)
def emit(k,new):
 a,b,n,prev=gaps.pop(k)
 print(k,a,b,n,*prev,*new,sep='\t')
print('key','first_nil_start_ns','last_nil_end_ns','miss','prev_id','prev_source_us','prev_publish_us','prev_read_end_ns','prev_pttl_ms','prev_expiry_est_us','next_id','next_source_us','next_publish_us','next_read_end_ns','next_pttl_ms','next_expiry_est_us',sep='\t')
for row in f:
 no,t,end,a,b,c,h,meta,data=row.split()
 stamp={ix:(bid,us(s),us(p)) for bid,(ix,s,p) in json.loads(meta).items()}
 for k,r in zip(keys,data.split(','),strict=True):
  if r.startswith('nil:'):
   if k not in gaps:gaps[k]=[t,end,0,last.get(k,['-']*6)]
   gaps[k][1]=end;gaps[k][2]+=1
  else:
   j,ttl,q=r.split(':');v=stamp[int(j)];last[k]=(*v,end,ttl,v[1]//1000*1000+500000)
   if k in gaps:emit(k,last[k])
for k in list(gaps):emit(k,['-']*6)
