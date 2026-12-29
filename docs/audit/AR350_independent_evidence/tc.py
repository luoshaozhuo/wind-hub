import csv,sys,collections
from pathlib import Path
from tests.scripts.ci.test_tc_nodeid_ledger import LEDGER
p=Path(__file__).parent
nodes={n:v for n,_,v,*rest in csv.reader(open(p/'nodes.tsv'),delimiter='\t')}
allnodes=set(filter(lambda n:n.startswith('tests/') and '::' in n,(Path(sys.argv[1])/'finalcollect.log').read_text().splitlines()[:-1]))
with open(p/'tc.tsv','w') as out:
 for key,tests in LEDGER.items():
  for n in tests: print(key,n,n in allnodes,nodes.get(n,'NOT_RUN'),sep='\t',file=out)
with open(p/'selection.tsv','w') as out:
 for n in sorted(allnodes):print(n,nodes.get(n,'NOT_RUN'),sep='\t',file=out)
print(len(LEDGER),len(allnodes),collections.Counter(nodes.get(n,'NOT_RUN') for n in allnodes))
