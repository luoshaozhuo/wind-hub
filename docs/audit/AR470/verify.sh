#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sha256sum --quiet -c SHA256SUMS
base=$PWD
root=${1:-$(mktemp -d)}
mkdir -p "$root"
root=$(cd "$root";pwd)
test ! -e "$root/raw"
mkdir "$root/raw" "$root/result"
echo "$root"
for f in evidence/*.files;do
 prefix=${f%.files}
 cat "$prefix".tar.zst.* | zstd -dq |tar --no-same-owner -xf - -C "$root/raw"
 (cd "$root/raw";sha256sum --quiet -c "$base/$f")
done
d=$root/raw
o=$root/result
export PYTHONDONTWRITEBYTECODE=1
for i in ar470b ar470fix ar470hz5 ar470hz10 ar470a;do
 z=$d/$i;out=$o/$i
 mkdir -p "$out"
 if [ "$i" != ar470a ];then
  for window in "$z"/*/window;do
   path=${window%/window}
   for f in plan joined;do mv "$path/$f.tsv" "$path/$f.original";done
   python3 reproduce/plan.py "$path" >>"$root/log"
   python3 reproduce/recompute.py "$path" >>"$root/log" 2>&1
   for f in plan joined;do cmp "$path/$f.tsv" "$path/$f.original";done
  done
  python3 reproduce/aggregate.py "$z" >"$out/metrics.tsv"
 fi
 case "$i" in
 ar470b|ar470fix)
  dst=$out/summary
  if [ "$i" = ar470fix ];then dst=$o/summaryfix;fi
  python3 reproduce/axes.py "$z" "$out" >"$dst"
  python3 reproduce/recovery.py "$z" >"$out/recovery";;
 ar470hz*) python3 reproduce/axes.py "$z" "$out" "${i#ar470hz}" >"$out/summary";;
 ar470a) python3 reproduce/external.py "$z/field" "$out/commands" >"$out/external";;
 esac
 if [ -e "$z/reads" ];then
  python3 reproduce/fresh.py "$z" "$out" >"$out/fresh"
  python3 reproduce/nil.py "$z" >"$out/nil.tsv"
 fi
done
python3 reproduce/ee.py "$d" "$o" >"$o/ee"
python3 reproduce/slots.py "$d" "$o" >"$o/poll"
python3 reproduce/detail.py "$d" "$o"
python3 reproduce/levels.py "$d" >"$o/levels.tsv"
diff -qr results "$o"
python3 reproduce/windows.py "$o" >"$root/windows.tsv"
python3 reproduce/junit.py "$d" >"$root/JUNIT.tsv"
python3 reproduce/tracking.py "$d" "$o" >"$root/tracking.tsv"
python3 reproduce/identity.py "$d" >"$root/identity.tsv"
for n in windows JUNIT tracking identity; do cmp "matrix/$n.tsv" "$root/$n.tsv";done
(cd patches; for f in *.gz; do gzip -cd "$f" > "$root/${f%.gz}";done)
(cd "$root";sha256sum -c "$base/matrix/uncompressed.sha256")
echo 'AR470 evidence reproduced. This verifies the archive only.'
