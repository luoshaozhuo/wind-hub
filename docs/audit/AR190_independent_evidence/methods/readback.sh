#!/usr/bin/env bash
set -euo pipefail
e=$(cd "$(dirname "$0")/..";pwd)
i=$(mktemp -d)
echo "$i"
(cd "$e";sha256sum -c --quiet sha256.txt)
for s in A B;do
 mkdir "$i/$s"
 cat "$e/$s".zst.*|zstd -dq|tar xf - -C "$i/$s"
 (cd "$i/$s";sha256sum -c --quiet members.sha256;python rows.py .) >"$i/rows$s"
 cmp "$i/rows$s" "$e/$s/reconstructed"
 for m in fan auditcheck hcompare;do python "$e/methods/$m.txt" "$i/$s" >"$i/$s.$m";done
 cmp "$i/$s.fan" "$e/$s.fan"
 cmp "$i/$s.auditcheck" "$e/$s.auditcheck"
 cmp "$i/$s.hcompare" "$e/$s/history.stats"
 python "$e/methods/quality.py.txt" "$i/$s"
 diff --strip-trailing-cr "$i/$s/quality.tsv" "$e/$s/quality.tsv"
 echo "$s identities, quality and history verified"
done
python "$e/methods/settle.py.txt" "$i/B" >"$i/tracking"
cmp "$i/tracking" "$e/B.settle"
for s in pfr inr;do
 mkdir "$i/${s}run"
 zstd -dc "$e/$s.tar.zst"|tar xf - -C "$i/${s}run"
 python "$e/methods/internalreview.txt" "$i/${s}run" >"$i/$s.stats"
 cmp "$i/$s.stats" "$e/$s/result"
done
cp "$e/methods/actualf.txt" "$i/actualf"
python "$i/actualf" >"$i/input-check"
cmp "$i/input-check" "$e/frequency.txt"
echo 'tracking, PFR, INR verified'
