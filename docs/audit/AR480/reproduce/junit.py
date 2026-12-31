from pathlib import Path
import sys,xml.etree.ElementTree as et,collections
root=Path(sys.argv[1])/'gates'
print('run','tests','pass','failure','error','skipped','blocked_marker',sep='\t')
for f in sorted(root.rglob('*.xml')):
 name=f.relative_to(root)
 try:t=et.parse(f)
 except et.ParseError:
  print(name,'INVALID',sep='\t');continue
 c=collections.Counter()
 for e in t.iter('testcase'):
  kind=next((k for k in ['failure','error','skipped'] if e.find(k) is not None),'pass')
  c[kind]+=1
  if kind!='pass' and 'BLOCKED' in et.tostring(e,encoding='unicode').upper():c['marker']+=1
 print(name,len(t.findall('.//testcase')),*(c[k] for k in ['pass','failure','error','skipped','marker']),sep='\t')
