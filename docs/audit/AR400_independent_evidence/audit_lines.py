"""统一按行读取文本或压缩证据。"""

import gzip
from collections.abc import Iterator
from pathlib import Path


def lines(path: Path) -> Iterator[str]:
    with gzip.open(path, "rt") if path.suffix == ".gz" else path.open() as stream:
        yield from stream
