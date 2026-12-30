"""Group identified installed and overwritten writes by physical generation and step."""

from pathlib import Path
import csv, collections

d = Path(__file__).parent / "stationa"
g = collections.defaultdict(list)
for x in csv.reader(open(d / "commands.tsv"), delimiter="\t"):
    if x[0] == "main":
        g[x[3], x[4], x[12], x[11]].append(x)
count = collections.Counter()
for k, v in g.items():
    if not any(x[10] == "OVERWRITTEN" for x in v):
        continue
    count[k[1], len(v), sum(x[10] == "APPLIED" for x in v), len(set(x[5] for x in v))] += 1
    for x in v:
        print(x[2], x[3], x[5], x[6], x[10], x[11], sep="\t")
print(count)
