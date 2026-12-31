from pathlib import Path
from collections import Counter
import json,sys
root,output=map(Path,sys.argv[1:])
with open(output/'ee.tsv','w') as out:
 def emit(*r):print(*r,sep='\t',file=out)
 emit('run','source','id','device','start_us','end_us','samples','references','unique_refs','quality','verdict','timing')
 for path in ['ar480b/ee.jsonl','ar480a/ee.jsonl','ar480hz5sig/ee.jsonl','ar480hz5/ee.jsonl','ar480hz10/ee.jsonl']:
  if not (root/path).exists():continue
  counts=Counter();seen=set()
  for line in open(root/path):
   table,row=json.loads(line)
   if table=='ee_coverage':
    counts[row['status'],row['reason']]+=1;continue
   d=row['result']['detail'];s=d['summary'];refs=d.get('evidence_refs',[])
   assert s['key']['result_id']==row['id'] and s['target_id']==row['object_id']
   assert s['event_id']==row['event_key'] and row['id'] not in seen
   seen.add(row['id'])
   counts[row['source'],row['quality']]+=1
   emit(path,row['source'],row['id'],row['object_id'],row['start_us'],row['end_us'],row['sample_count'],len(refs),len(set(refs)),row['quality'],s['effective_verdict'],','.join(x['quality'] for x in d.get('timing_evidence',[])) or '-')
  print(path,sorted(counts.items()))
