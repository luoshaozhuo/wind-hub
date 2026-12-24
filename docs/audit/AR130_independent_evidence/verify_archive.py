"""在证据目录执行，逐卷复算成员及重组内容。"""
import csv
import hashlib
from pathlib import Path
from zipfile import ZipFile

root=Path(__file__).parent
volumes=set()
total=0
for t in sorted(root.glob("*.members.tsv")):
    files={}
    names={}
    for row in csv.DictReader(t.open(),delimiter="\t"):
        arc=root/row["archive"]
        volumes.add(arc)
        names.setdefault(arc,set()).add(row["member"])
        h=hashlib.sha256()
        whole,digest=files.setdefault(row["whole"],(hashlib.sha256(),row["whole_sha256"]))
        assert row["whole_sha256"]==digest
        with ZipFile(arc) as z,z.open(row["member"]) as f:
            assert z.getinfo(row["member"]).file_size==int(row["bytes"])
            while part:=f.read(1048576):
                h.update(part)
                whole.update(part)
        assert h.hexdigest()==row["sha256"]
        total+=1
    for obj,expected in files.values():
        assert obj.hexdigest()==expected
    for arc,members in names.items():
        with ZipFile(arc) as z:
            assert set(z.namelist())==members and len(z.namelist())==len(members)
assert volumes==set(root.glob("*.zip"))
print(len(volumes),total)
