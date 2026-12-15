
"""Serve the pinned film study from a separately supplied derived projection."""
import base64
import gzip
import hashlib
import io
import json
import threading
from analysis import LOCK, PLAN, POOLS, PAIRS, WINDOWS
from fixed import BEST, CALL, DETAIL, SUMMARY, keep

# Hash of the canonical comparison document. No provider responses are bundled.
PIN = "63bfbb315552ecf4050b94edc5051948a96c0db84405f918dfb7d56e8923cc9c"


def require(ok):
    if not ok:
        raise ValueError("Invalid comparison set")


def decode(value):
    require(isinstance(value,str) and 0 < len(value) <= 60000)
    blob=base64.b64decode(value,validate=True)
    require(base64.b64encode(blob).decode('ascii')==value)
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as f:
        raw=f.read(150001)
    require(len(raw)<=150000 and hashlib.sha256(raw).hexdigest()==PIN)
    return json.loads(raw)


def build(sample):
    require(set(sample)=={"lock","started","updated","calls","details"} and sample["lock"]==LOCK)
    details,calls=sample["details"],sample["calls"]
    require(len(details)==182 and len(calls)==15)
    require(all(set(c)==set(CALL) and c["status"]=="OK" for c in calls))
    status=dict(mode="snapshot",refresh="fixed",phase="complete",lock=LOCK,
                started=sample["started"],updated=sample["updated"],errors={},notice="",
                loaded=len(POOLS),count=len(details),attempts=len(calls))
    rows=[]
    views={"/api/status":status}
    pairs=[(w+"-"+str(i),w,a,b) for w in WINDOWS for i,(a,b) in enumerate(PAIRS)]
    for r,expected in zip(details,pairs):
        require(set(r)<=set(DETAIL+["best"]) and (r["id"],r["window"],r["a"],r["b"])==expected)
        require(r["fixed"]==(r["window"]=="later" and [r["a"],r["b"]] in PLAN["pairs"]))
        if r["tests"]:
            require(set(r["best"])==set(BEST))
            grid=r["grid"]
            require(len(grid)==r["matched"]//2 and all(
                set(g)<=set("FHT") and len(g)==r["matched"]-i for i,g in enumerate(grid)))
            require(sum(map(len,grid))==r["tests"] and sum(g.count("F") for g in grid)==r["flips"])
            require(grid[0].count("F")==r["single"] and r["state"]==("reversal" if r["flips"] else "holds"))
        else:
            require("grid" not in r and "best" not in r and r["state"]=="insufficient")
        rows.append(dict(keep(r,SUMMARY),length=r.get("best",{}).get("length")))
        views["/api/test/"+r["id"]]=r
    require(all(views["/api/test/original-"+str(i)]["tests"]>0 for i in (0,1)))
    views["/api/study"]=dict(status,windows=PLAN["windows"],pools=POOLS,locked=PLAN["locked_at"],
                             pairs=PLAN["pairs"],rows=rows,calls=calls)
    return views


class Snapshot:
    def __init__(self,value):
        self.stop=threading.Event()
        try:
            self.views=build(decode(value))
        except Exception:
            raise SystemExit("Missing or invalid historical comparison set. No provider request made.") from None

    def readiness(self,full=False):
        return True

    def view(self,path):
        return self.views.get(path)
