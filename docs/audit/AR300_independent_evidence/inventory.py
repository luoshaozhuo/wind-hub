"""对照镜像内部生产源码和各隔离配置。"""

from pathlib import Path
from hashlib import sha256
import sys

r = Path(sys.argv[1])
o = Path(__file__).parent


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


with (o / "worlds.tsv").open("w") as f:
    for img in sorted(r.glob("*/images")):
        d = img.parent
        if not img.is_file():
            continue
        sources = list(d.glob("*.sha"))
        assert sources and all(digest(x) == digest(r / "src.sha") for x in sources)
        db = d / ("ar300" + d.name + ".db")
        mount = d / "storage-path"
        print(
            d.name,
            len(sources),
            digest(db) if db.exists() else "-",
            mount.read_text().strip() if mount.exists() else "-",
            sep="\t",
            file=f,
        )
        for line in img.read_text().splitlines():
            if line.startswith("/"):
                print(d.name, *line.split()[:3], sep="\t", file=f)
