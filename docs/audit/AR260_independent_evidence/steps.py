import hashlib, sys, json, os
from pathlib import Path
from tests.cross_module.test_station_industrial import (
    ConfigurationReader,
    pb,
    ConfigSource,
    generator_plan,
    generator_shared_domain,
    generator_settings,
    PhysicalEngine,
)


def engine(m):
    r = ConfigurationReader(Path(sys.argv[1]) / m / "configuration.sqlite3")
    d = r.get_runtime_config(pb.SERVICE_DATA_GENERATOR, "data-generator")
    c = ConfigSource(d.config_hash, d)
    p = generator_plan(c)
    return PhysicalEngine(
        next(
            iter(
                generator_settings(p, generator_shared_domain(c, p)).scenarios.values()
            )
        )
    )


a, b = map(engine, ["em", "dcems"])
h = hashlib.sha256()
for i in range(1, 12001):
    x, y = a.advance(0.05, i), b.advance(0.05, i)
    assert x == y and len(x) == 298, i
    h.update(repr(sorted(x.items())).encode())
    if i in (1, 600, 1200, 1300, 1360, 1420, 1500, 1600, 2000, 2800, 3600, 3700, 12000):
        print(
            i,
            len(x),
            {
                k: v
                for (d, k), v in x.items()
                if d in ["AGC01", "AVC01", "FAST01"] and "permit" not in k
            },
            flush=True,
        )
print(h.hexdigest())
