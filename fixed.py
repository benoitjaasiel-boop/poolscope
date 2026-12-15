"""One dated, in-process comparison set. No on-demand requests or timers."""
import threading
from provider import Study
from analysis import LOCK, PLAN, POOLS

SUMMARY = "id window a b fixed eligible matched fullRatio state tests flips single length matchedRatio side reason".split()
DETAIL = SUMMARY + "grid retained first share partial".split()
BEST = "start length afterRatio afterShare afterSide".split()
STATUS = "phase loaded started updated notice attempts count".split()
CALL = "item start end status".split()


def keep(item, fields):
    return {k:item[k] for k in fields if k in item}


def projection(study,path):
    if path not in ("/api/status","/api/study") and not path.startswith("/api/test/"):
        return None
    raw = study.view(path)
    if raw is None:
        return None
    if path.startswith("/api/test/"):
        public=keep(raw,DETAIL)
        if raw.get("best"):
            public["best"]=keep(raw["best"],BEST)
        return public
    # Only fixed, published study inputs and our own check outcomes.
    out=dict(keep(raw,STATUS),mode="keyless",lock=LOCK,refresh="once",errors={})
    if path=="/api/study":
        out.update(windows=PLAN["windows"],pools=POOLS,locked=PLAN["locked_at"],pairs=PLAN["pairs"],
                   rows=[keep(r,SUMMARY) for r in raw["rows"]],
                   calls=[keep(c,CALL) for c in raw["calls"]])
    return out


class FixedStudy:
    def __init__(self,factory=Study):
        self.active=factory("keyless")
        self.stop=threading.Event()
        self.lock=threading.Lock()
        self.started=False
        self.views=None

    def run(self):
        with self.lock:
            if self.started:
                return
            self.started=True
            study=self.active
        study.run()
        if not study.readiness(full=True):
            return  # Failed or partial runs retain their ordinary expiry.
        with self.lock:
            status=projection(study,"/api/status")
            index=projection(study,"/api/study")
            if status["phase"]!="complete" or status["loaded"]!=14 or len(index["rows"])!=182:
                return
            status["refresh"]=index["refresh"]="fixed"
            views={"/api/status":status,"/api/study":index}
            for row in index["rows"]:
                path="/api/test/"+row["id"]
                views[path]=projection(study,path)
                if views[path] is None:
                    return
            if len(views)!=184:
                return
            self.views=views
            self.active=None  # Drop the entire acquisition object.

    def readiness(self,full=False):
        with self.lock:
            return self.views is not None or (not full and self.active.readiness())

    def view(self,path):
        with self.lock:
            if self.views is not None:
                return self.views.get(path)
            return projection(self.active,path)
