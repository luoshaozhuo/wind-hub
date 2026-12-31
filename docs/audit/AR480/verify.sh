#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
base=$PWD
root=${1:-$(mktemp -d)}
mkdir -p "$root"
root=$(cd "$root";pwd)
mkdir "$root/raw" "$root/result"
echo "$root"
d=$root/raw
o=$root/result
export PYTHONDONTWRITEBYTECODE=1
for f in evidence/*.files;do
 prefix=${f%.files}
 cat "$prefix".tar.zst.* | zstd -dq |tar --no-same-owner -xf - -C "$d"
 (cd "$d";sha256sum --quiet -c "$base/$f")
done
for path in "$d"/ar480{b,hz5sig,hz5,hz10}/*/window;do
 path=${path%/window}
 for f in plan joined;do mv "$path/$f.tsv" "$path/$f.original";done
 python3 reproduce/plan.py "$path" >>"$root/log"
 python3 reproduce/recompute.py "$path" >>"$root/log" 2>&1
 for f in plan joined;do cmp "$path/$f.tsv" "$path/$f.original";done
done
bash reproduce/calc.sh "$d" "$o"
python3 reproduce/junit.py "$d" >"$root/JUNIT.tsv"
python3 reproduce/gw.py "$d/gates/out" >"$root/gateway.tsv"
python3 reproduce/crosscheck.py "$d" >"$root/crosscheck.txt"
for f in JUNIT.tsv gateway.tsv crosscheck.txt;do cmp "matrix/$f" "$root/$f";done
(cd "$o";sha256sum --quiet -c "$base/matrix/results.sha256")
diff -qr "$d/results" "$o"
for f in patches/*.gz;do n=${f##*/};gzip -dc "$f" >"$root/${n%.gz}";done
(cd "$root";sha256sum --quiet -c "$base/matrix/patches.sha256")
echo 'AR480 evidence reproduced. No production approval implied.'
