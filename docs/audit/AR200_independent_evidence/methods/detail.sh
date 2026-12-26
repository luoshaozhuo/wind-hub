set -euo pipefail
s=$1
d=$i/$s
scene=dcems
if [[ "$s" = B ]];then scene=em;fi
python "$e/methods/compare.txt" "$d" >"$d/testcmp" & worker=$!
python "$e/methods/archive.py.txt" "$d" >"$i/$s.archive"
cmp "$i/$s.archive" "$e/$s/archive.stats"
python "$e/methods/super.txt" "$d" >"$i/$s.super"
cmp "$i/$s.super" "$e/$s/super"
for m in eecheck verify_metrics;do python "$e/methods/$m.txt" "$d" >"$i/$s.$m";done
cmp "$i/$s.eecheck" "$d/eecheck"
cmp "$i/$s.verify_metrics" "$e/$s/latency"
python "$i/events" "$s" >"$i/$s.events"
cmp "$i/$s.events" "$e/$s/events"
AR120_TRACE_ALL=1 python -m tests.support.functional_archive verify "$scene" "$d/rpc.jsonl" "$d/finals"
if [[ "$s" = A ]];then
 python "$e/methods/station.py" "$d" >"$i/dispatch"
 cmp "$e/dispatch.tsv" "$i/dispatch"
 python "$i/auto" >"$i/out"
 cmp "$i/out" "$e/automatic.txt"
 python "$e/methods/speed.py.txt" "$d" >"$i/speed"
 cmp "$i/speed" "$e/speed.stats"
else
 rc=0
 python -m tests.support.functional_chain "$d/drain.t" "$d/all.log" "$d"/{agc1,agc2,avc,pfr,inr} --expected 675 --diagnose "$d/host.tsv" "$d/grab" >"$i/checkchain" || rc=$?
 tail -1 "$i/checkchain"
 test "$rc" = "$(cat "$e/B/chain.rc")"
 cmp "$i/checkchain" "$d/chain"
 python "$e/methods/output_check.py" "$d" >"$i/decisions"
 cmp "$e/B/decisions" "$i/decisions"
fi
wait "$worker"
cmp "$d/testcmp" "$e/$s/compare"
