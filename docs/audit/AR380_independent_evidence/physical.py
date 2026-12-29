import collections
import gzip
import sys
from datetime import datetime
from pathlib import Path

d = Path(sys.argv[1])


def td(p):
    return collections.Counter(
        tuple(line.split()[1:4]) for line in p.read_text().splitlines() if line.startswith("td ")
    )


hot = td(d / "history.out")
cold = td(d / ("cold." + (d / "cold.id").read_text().strip()))
src = collections.Counter()
kafka = collections.Counter()
seq = {}
positions = {}


def us(s):
    return str(round(datetime.fromisoformat(s).timestamp() * 1e6))


with (d / "grab").open() as stream:
    for line in stream:
        if line.startswith("P "):
            _, n, dev, t, *_ = line.split()
            for lev in ["business", "protocol"]:
                key = (dev, lev, us(t))
                src[key] += 1
                seq[key] = n
        if line.startswith("K "):
            _, topic, part, off, batch, dev, lev, digest, t, *_ = line.split()
            key = (dev, lev, us(t))
            kafka[key] += 1
            positions[key] = (part, off)
print(
    d.name,
    *[
        sum(x.values())
        for x in (
            src,
            kafka,
            hot,
            cold,
            src - kafka,
            kafka - src,
            src - hot,
            hot - src,
            src - cold,
            cold - src,
            hot - cold,
            cold - hot,
        )
    ],
)
with gzip.open(d / "rows.tsv.gz", "wt") as f:
    for k in sorted(src.keys() | kafka.keys() | hot.keys() | cold.keys()):
        print(
            *k,
            seq.get(k, "-"),
            *positions.get(k, ("-", "-")),
            src[k],
            kafka[k],
            hot[k],
            cold[k],
            file=f,
            sep="\t",
        )
