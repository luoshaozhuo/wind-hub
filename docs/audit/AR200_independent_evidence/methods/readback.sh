#!/usr/bin/env bash
set -euo pipefail
e=$(cd "$(dirname "$0")/..";pwd)
i=$(mktemp -d)
methods=$e/methods
export methods
echo "$i"
export e i
mkdir "$i/dcems"
cp "$e/devices.json" "$i/dcems/dcems-scope.json"
for m in auto events;do cp "$methods/$m.txt" "$i/$m";done
(cd "$e";sha256sum -c --quiet SHA256SUMS)
scene(){
 local s=$1
 mkdir "$i/$s"
 cat "$e/$s".zst.*|zstd -dq|tar xf - -C "$i/$s"
 (cd "$i/$s";sha256sum -c --quiet members.sha256;python rows.py .) >"$i/rows$s"
 cmp "$i/rows$s" "$e/$s/reconstructed"
 for m in fan auditcheck hcompare;do python "$methods/$m.txt" "$i/$s" >"$i/$s.$m";done
 cmp "$i/$s.fan" "$e/$s.fan"
 cmp "$i/$s.auditcheck" "$e/$s.auditcheck"
 cmp "$i/$s.hcompare" "$e/$s/history.stats"
 python "$methods/quality.py.txt" "$i/$s"
 diff --strip-trailing-cr "$i/$s/quality.tsv" "$e/$s/quality.tsv"
 bash "$methods/detail.sh" "$s"
 echo "$s identities, quality and history verified"
}
scene A & a=$!
scene B & b=$!
( e="$e/standalone"; i="$i/standalone"; export e i; mkdir "$i"; cp "$e/../methods/events.txt" "$i/events"; scene B ) & c=$!
wait "$a"
wait "$b"
wait "$c"
for s in pfr inr;do
 mkdir "$i/${s}run"
 zstd -dc "$e/$s.tar.zst"|tar xf - -C "$i/${s}run"
 python "$methods/internalreview.txt" "$i/${s}run" >"$i/$s.stats"
 cmp "$i/$s.stats" "$e/$s/result"
done
cp "$methods/actualf.txt" "$i/actualf"
python "$i/actualf" >"$i/input-check"
cmp "$i/input-check" "$e/frequency.txt"
echo 'PFR, INR verified'
zstd -dc "$e/diag.tar.zst"|tar xf - -C "$i"
python "$methods/storage.py" "$i" >"$i/metrics"
cmp "$i/metrics" "$e/storage_pipeline.tsv"
echo 'Storage metrics verified'
python "$methods/isolate.py" >"$i/isolated"
cmp "$e/isolated.txt" "$i/isolated"
