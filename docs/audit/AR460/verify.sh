#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
t=$(mktemp -d)
trap 'rm -rf -- "$t"' EXIT
for f in patches/*.patch.gz;do gzip -dc "$f" >"$t/$(basename "$f" .gz)";done
(cd "$t";sha256sum -c -) <patches/patches.sha256
cat AR450-recovery/AR450.tar.gz.part??? >"$t/AR450.tar.gz"
( cd "$t";sha256sum -c - ) <AR450-recovery/whole.sha256
tar xzf "$t/AR450.tar.gz" -C "$t"
( cd "$t/evidence";bash verify.sh )
mkdir "$t/new"
for file in evidence/*.tar.gz;do tar xzf "$file" -C "$t/new";done
for file in evidence/*.tar.xz.part000;do
 test -e "$file" || continue
 cat "${file%000}"??? |tar xJf - -C "$t/new"
done
bash reproduce/analyze "$t/new" "$t/out" "$t/evidence"
cmp "$t/out/percentiles.tsv" percentiles.tsv
mv "$t/out/percentiles.tsv" "$t/"
diff -ru matrix "$t/out"
python3 reproduce/report_check.py "$t/out"
gzip -dc evidence/links.gz|cmp - "$t/new/links"
gzip -dc evidence/pool-links.gz|cmp - "$t/new/pool/links"
echo 'RECOMPUTE_DIFF=0'
cat matrix/verdict.txt
