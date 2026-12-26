from pathlib import Path
import csv,datetime,statistics,sys
p=Path(sys.argv[1])
begin=int((p/'BEGIN').read_text())
ctl=(p/'control').read_text().splitlines()
end=min(int(l.split()[0]) for l in ctl if ' d1000' in l)
events=[l.split() for l in ctl if ' fc_fCtrlActPower ' in l and int(l.split()[0])<end]
rows=list(csv.DictReader((p/'dcphysical.tsv').open(),delimiter='\t'))
print('begin_s','end_s','station_kW','axis','executions','devices','target_min_SI','target_max_SI','distinct',sep='\t')
for i,item in enumerate(events):
 lo=int(item[0])
 hi=int(events[i+1][0]) if i+1<len(events) else end
 for axis in ['active_power','reactive_power']:
  part=[r for r in rows if lo<=int(r['G04'])<hi and r['axis']==axis]
  vals=[float(r['target']) for r in part]
  print(round((lo-begin)/1e9,3),round((hi-begin)/1e9,3),item[2],axis,len(vals),len(set(r['device'] for r in part)),min(vals,default='-'),max(vals,default='-'),len(set(vals)),sep='\t')
