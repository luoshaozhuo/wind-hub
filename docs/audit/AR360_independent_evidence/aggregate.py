"""复算十机主窗分位数，逐键按实际返回加权。"""
import csv,gzip,collections,math,json
from pathlib import Path
from datetime import datetime
root=Path(__file__).parent
s=collections.defaultdict(list)
def rows(n):
 with (gzip.open(o/n,'rt') if n.endswith('.gz') else open(o/n)) as f:yield from csv.reader(f,delimiter='\t')
def delta(k,x,y):
 if x and y:s[k].append((x-y)/1e6)
def ns(t):return round(datetime.fromisoformat(t).timestamp()*1e6)*1000
for o in sorted(root.iterdir()):
 if o.name=='stepb' or not (o/'inputs.tsv.gz').exists():continue
 seen=set()
 for r in rows('inputs.tsv.gz'):
  a,b,now=map(int,r[2:5]);t,h,p,c,e,w,v=map(int,r[9:16])
  if a not in seen:delta('mget',b,a);delta('decode_to_now',now,b);seen.add(a)
  delta('age',b,t);delta('decision',now,t);delta('publish',p,t);delta('to_sink',c,p);delta('callback',e,c);delta('queue',w,e);delta('adapter',v,w);delta('ack_read',a,v)
 plan={r[6] for r in rows('plan.tsv.gz') if r[6]!='-'}
 cmd={r[2]:r for r in rows('commands.tsv')}
 nxt={r[0]:list(map(int,r[3:])) for r in rows('next.tsv.gz')}
 for r in rows('chain.tsv.gz'):
  if r[0] not in plan:continue
  c=cmd[r[0]];w,h,g,rx,res,exp,k,install=map(int,r[2:10]);emit,send,ret=nxt[r[0]]
  delta('wire',h,w);delta('reserve_install',install,res);delta('install_next_emit',emit,install);delta('emit_send',send,emit);delta('send_update',ret,send);delta('accept_final',ns(c[7]),ns(c[6]))
  if r[13]=='linked':delta('feedback',int(r[15])*1000,ns(c[7]))
 for r in rows('strict.tsv.gz'):
  if r[1] in plan:delta('window_'+r[3],int(r[6])*1000,int(r[5])*1000)
for k,a in s.items():
 a.sort();print(k,len(a),*[round(a[math.ceil(len(a)*q)-1],3) for q in [.5,.95,.99,1]],sum(i<0 for i in a))
