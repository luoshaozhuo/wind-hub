import datetime,sys,bisect,collections,struct,csv
from pathlib import Path
root,out=map(Path,sys.argv[1:])
def bits(x):return struct.pack('>f',float(x))
def tab(f,*v):print(*v,sep='\t',file=f)
with open(out/'strict.tsv','w') as f:
 tab(f,'run','window','command','dev','axis','old_us','installed_ns','limit_ns','first_legal_us','sequence','status')
 for run in ('ar480b','ar480hz5sig','ar480hz5','ar480hz10'):
  d=root/run;replaced={r['command'] for r in csv.DictReader(open(out/run/'exceptions.tsv'),delimiter='\t') if 'replaced' in r['reason']}
  for z in sorted(d.glob('*/joined.tsv')):
   fb=collections.defaultdict(list);used=set();c=collections.Counter()
   for line in open(z.parent/'fb.tsv'):
    seq,dev,pt,t,q,v=line.split()
    if q=='good' and v!='None':fb[dev,'q' if 'reactive' in pt else 'p'].append((round(datetime.datetime.fromisoformat(t).timestamp()*1e6),seq,bits(v)))
   for a in fb.values():a.sort()
   for row in list(open(z))[1:]:
    r=row.split()
    if 'NO_ADMISSION' in r or r[-1]=='unsent':continue
    cmd=r[2];k=tuple(r[3:5]);end=int(r[8]);y=int(r[15]);limit=round(float(r[18])*1000);old=int(r[19])
    c['ack']+=1;c['original']+=bool(old);c['before']+=0<old*1000<y
    new=0;sid='-'
    if not y:state='replaced' if cmd in replaced else 'unknown'
    elif y>=int(r[14]):state='expired'
    else:
     state='no_sample';a=fb[k];j=bisect.bisect_left(a,(max(end,y//1000)+1,))
     while j<len(a) and a[j][0]*1000<limit:
      t,n,v=a[j];j+=1;state='mismatch'
      if v==bits(r[5]) and (k,n) not in used:
       used.add((k,n));new=t;sid=n;state='post_install';break
    c[state]+=1
    tab(f,run,z.parent.name,cmd,*k,old,y,limit,new,sid,state)
   print(run,z.parent.name,*[str(x)+'='+str(c[x]) for x in 'ack original before post_install no_sample mismatch replaced expired unknown'.split()])
