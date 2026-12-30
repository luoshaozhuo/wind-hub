set -eu
source $D/lib
cp $D/$p.gen $D/B.new
export WIND_HUB_SINK_SEMANTICS_DIR=$D/$p-semantics
c config --quiet
bash $W/protect >$D/resource 2>$D/protect.err &
source $R/obs-long
for stream in WH_HISTORY COMMAND_AUDIT;do
 dest=grab; if [[ $stream == COMMAND_AUDIT ]];then dest=audit-stream;fi
 docker run --rm -i --name $p-$dest -e AR100_ISOLATED=simulation --network $p-management --env-file $D/$p.env -v "$D/${p}live:/world:ro" -v "$PWD/tests:/opt/wind-hub/tests:ro" -v "$D/control:/control:ro" -e PYTHONPATH=/opt/wind-hub:/opt/wind-hub/src --entrypoint python windhub-int:7ff512d0adee - $stream <$W/live.py >$D/$dest 2>$D/$dest.log &
 if [[ $stream == COMMAND_AUDIT ]];then aid=$!;else hid=$!;fi
done
for svc in collector gateway-g2;do
 dest=client;if [[ $svc == gateway-g2 ]];then dest=frames;fi
 docker run --name $p-watch-$dest --rm -i --network container:$p-$svc-1 --user 0 --cap-drop ALL --cap-add NET_RAW --entrypoint python "$(docker inspect -f '{{.Image}}' $p-collector-1)" - 5425 <$R/frames.py >$D/$dest 2>$D/$dest.err &
done
docker exec -i $p-energy-manager-1 python - <$D/watch >$D/trace 2>$D/watcherr &
sleep 1
for nm in grab audit-stream watch-client watch-frames; do test "$(docker inspect -f "{{.State.Running}}" $p-$nm)" = true;done
trap 'docker exec -i $p-energy-manager-1 python - off <$D/enable >$D/emergency' EXIT
docker exec -i $p-energy-manager-1 python - on <$D/enable >$D/on
date +%s%N >$D/ANCHOR
base=$(cat $D/ANCHOR)
echo $((base+6000000000)) >$D/BEGIN
echo $((base+606000000000)) >$D/PREFIX
echo $((base+5406000000000)) >$D/END
python - "$D" <<'PY'
import time,sys
from pathlib import Path
d=Path(sys.argv[1]);end=int((d/'END').read_text())
while time.time_ns()<end:
 if (d/'abort').exists():break
 time.sleep(max(0,min(2,(end-time.time_ns())/1e9)))
PY
docker exec -i $p-energy-manager-1 python - off <$D/enable >$D/off
trap - EXIT
sleep 4
date +%s%N >$D/TAIL
c stop collector
sleep 4
touch $D/control/drained
wait $aid || echo audit_stream_error
wait $hid || echo history_stream_error
awk '{print $1,$2,$3,$4}' $D/pages >$D/events
awk '{print $4,$2}' $D/events >$D/ids
docker exec -i $p-data-generator-1 python -c "$(cat $W/executions)" "$(awk -F'"' '/^generation_id/{print $2}' "$D/B.new")" <$D/ids >$D/dgexec
cat $D/audit-stream $D/dgexec >$D/all.log
date +%s%N >$D/EXEC_END
docker inspect -f "{{.Name}} {{.State.Status}} {{.State.OOMKilled}} {{.RestartCount}} {{.State.StartedAt}}" $(awk '{print $1}' $D/owners) >$D/endstate
touch $D/stopwatch
