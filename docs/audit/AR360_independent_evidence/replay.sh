#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
t=$(mktemp -d)
trap 'rm -rf -- "$t"' EXIT
cp ./*.py "$t/"
for m in cold{1..3} healthy{1..3} blocked{1..3} reentry{1..3} stepb;do
 tar -xzf "$m.tar.gz" -C "$t"
 gzip -dc "$t/$m/grab.gz" >"$t/$m/grab"
 gzip -dc "$t/$m/strict.tsv.gz" >"$t/original"
 python "$t/strict.py" "$t/$m"
 cmp "$t/original" <(gzip -dc "$t/$m/strict.tsv.gz")
 cp "$t/$m/result.json" "$t/prior"
 python "$t/axis360.py" "$t/$m"
 cmp "$t/prior" "$t/$m/result.json"
done
python "$t/summary.py" | cmp - summary.txt
python "$t/aggregate.py" | cmp - latency.tsv
