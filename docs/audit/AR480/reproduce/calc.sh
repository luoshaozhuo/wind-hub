set -euo pipefail
base=$(cd "$(dirname "$0")";pwd)
d=$1
o=$2
mkdir -p "$o"
for name in ar480b ar480hz5sig ar480hz5 ar480hz10 ar480a;do
 z=$d/$name
 dest=$o/$name
 mkdir -p "$dest"
 if test "$name" = ar480a;then
  python3 "$base/external.py" "$z/field" "$dest/commands" >"$dest/external"
 else
  python3 "$base/aggregate.py" "$z" >"$dest/metrics.tsv"
  case $name in
  ar480b) python3 "$base/recovery.py" "$z" >"$dest/recovery"; hz=();;
  ar480hz5*) hz=(5);;
  *) hz=(10);;
  esac
  python3 "$base/axes.py" "$z" "$dest" "${hz[@]}" >"$dest/summary"
 fi
 if test "$name" != ar480b;then
  python3 "$base/fresh.py" "$z" "$dest" >"$dest/fresh"
  python3 "$base/nil.py" "$z" >"$dest/nil.tsv"
 fi
done
python3 "$base/slots.py" "$d" "$o" >"$o/poll"
for n in decisions strict ee;do python3 "$base/$n.py" "$d" "$o" >"$o/$n";done
python3 "$base/detail.py" "$d" "$o"
python3 "$base/tracking.py" "$d" "$o" >"$o/tracking"
python3 "$base/pollwire.py" "$d" "$o" >"$o/pollwire"
python3 "$base/windows.py" "$o" >"$o/windows.tsv"
python3 "$base/identity.py" "$d" >"$o/identity"
python3 "$base/levels.py" "$d" >"$o/levels.tsv"
python3 "$base/phase.py" "$d" >"$o/phase.tsv"
