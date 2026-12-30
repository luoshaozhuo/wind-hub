#!/bin/sh
set -eu
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
tar -xzf probes-and-results.tar.gz -C "$d"
for n in rate measure independent retest;do gzip -dc "$n.gz" >"$d/logs/$n";done
python3 "$d/metrics.py" >"$d/recomputed"
diff -u metrics.txt "$d/recomputed"
grep -F 'physical [(30000,)]' "$d/logs/kafka"
grep -F 'cycle 2 [10000, 10000, 10000] lag 0' "$d/logs/kafka"
for n in trace-before trace-after trace-long;do grep -F 'duplicate conflict timeout restart PASS' "$d/logs/$n";done
