"""One fixed study per process. Never proxy a caller-supplied address or time."""
import json, os, time, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from decimal import Decimal
from analysis import epoch, POOLS, PLAN, ORDER, LOCK, PAIRS, WINDOWS, parse_rows, profile, compare

BASE = {"keyless": "https://api.geckoterminal.com/api/v2",
        "analyst": "https://pro-api.coingecko.com/api/v3/onchain"}
END = int(epoch(PLAN["windows"]["later"][1]))
HOURS = (END - WINDOWS["original"])//3600
TTL = 6*3600

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class SourceError(Exception):
    def __init__(self,reason,wait=None):
        self.wait=wait
        super().__init__(reason)

def retry_seconds(value):
    if value is None:
        return 75
    try:
        if value.strip().isdigit():
            return max(75,int(value))
        at=parsedate_to_datetime(value).timestamp()
        return max(75,int(at-time.time())+2)
    except (TypeError,ValueError,OverflowError,OSError):
        return 301  # An unknown limit stops this study.

def get(mode, path):
    headers = {"Accept":"application/json", "User-Agent":"PoolScope/1.0 Solana study"}
    if mode == "analyst":
        key = os.environ.get("COINGECKO_PRO_API_KEY","").strip()
        if not key:
            raise SourceError("Analyst configuration missing")
        headers["x-cg-pro-api-key"] = key
    req = Request(BASE[mode]+"/networks/solana/pools/"+path, headers=headers)
    try:
        with build_opener(NoRedirect).open(req, timeout=17) as response:
            payload = response.read(1500001)
        if len(payload)>1500000:
            raise ValueError()
        return json.loads(payload, parse_float=Decimal)["data"]
    except HTTPError as exc:
        wait=retry_seconds(exc.headers.get("Retry-After")) if exc.code==429 and exc.headers else None
        exc.close()
        raise SourceError("HTTP "+str(exc.code),wait) from None
    except (OSError, TimeoutError):
        raise SourceError("Network unavailable") from None
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise SourceError("Invalid response") from None

def creation(items):
    if not isinstance(items,list):
        raise ValueError()
    found = {}
    for item in items:
        a = item.get("attributes",{})
        address = a.get("address")
        if address not in POOLS.values() or item.get("id")!="solana_"+address:
            continue
        if address in found:
            found[address] = None
            continue
        try:
            found[address] = epoch(a["pool_created_at"])
        except (TypeError, ValueError, AttributeError, KeyError):
            found[address] = None
    return found

def history(item):
    return parse_rows(item["attributes"]["ohlcv_list"])

def cases(profiles, errors):
    result = {}
    for w in WINDOWS:
        for idx,(a,b) in enumerate(PAIRS):
            code = w+"-"+str(idx)
            key = dict(id=code, window=w, a=a, b=b, fixed=(w=="later" and 2<=idx<=8))
            if a in errors or b in errors:
                reason = " · ".join(name+" / "+errors[name] for name in (a,b) if name in errors)
                result[code] = dict(key,state="insufficient",reason=reason,matched=None,eligible=None,tests=0,flips=0,single=0)
            elif a in profiles and b in profiles:
                result[code] = dict(key,**compare(profiles[a][w],profiles[b][w]))
    return result

class Pacer:
    """Per-worker sliding window. All attempts, including retries, share this gate."""
    def __init__(self,mode,sleep,clock=time.monotonic):
        self.lock=threading.Lock()
        self.sleep,self.clock=sleep,clock
        self.keyless=mode=="keyless"
        self.starts=[]
        self.stop=None

    def start(self):
        with self.lock:
            if self.stop:
                return self.stop
            now=self.clock()
            when=now
            if self.starts:
                gap=15.75 if self.keyless and len(self.starts)>=4 else 0.16
                when=max(when,self.starts[-1]+gap)
            if self.keyless and len(self.starts)>=4:
                when=max(when,self.starts[-4]+63)
            if when>now:
                self.sleep(when-now)
            if self.stop:
                return self.stop
            self.starts.append(max(when,self.clock()))
            return None

def history_path(name):
    return (POOLS[name]+"/ohlcv/hour?aggregate=1&before_timestamp="+str(END-1)
            +"&limit="+str(HOURS)+"&currency=usd&include_empty_intervals=false&token=base")

class Study:
    def __init__(self,mode=None,fetch=get,sleep=time.sleep):
        self.mode = mode or os.getenv("POOLSCOPE_SOURCE","keyless")
        if self.mode not in BASE:
            raise ValueError("Use keyless or analyst")
        self.fetch = fetch
        self.sleep = sleep
        self.mutex = threading.Lock()
        self.phase = "loading"
        self.start = utc()
        self.born = time.monotonic()
        self.updated = self.start
        self.calls = []
        self.results = {}
        self.errors = {}
        self.loaded = 0
        self.pacer=Pacer(self.mode,sleep)
        self.rate_wait=None
        self.retried_limit=False
        self.notice = ""
    def call(self,label,path,parse):
        stop=self.pacer.start()
        if stop:
            return None,"Not requested after "+stop
        started = utc()
        try:
            data = parse(self.fetch(self.mode,path))
            status = "OK"
        except SourceError as exc:
            data, status = None, str(exc)
            if status=="HTTP 429":
                self.rate_wait=exc.wait or 75
            if status in ("HTTP 401","HTTP 403","HTTP 429","Analyst configuration missing"):
                self.pacer.stop=status
        except (TypeError, KeyError, ValueError, ArithmeticError, AttributeError):
            data, status = None, "Invalid response"
        with self.mutex:
            self.calls.append(dict(item=label,start=started,end=utc(),status=status))
        return data,status
    def obtain(self,label,path,parse):
        value,status = self.call(label,path,parse)
        if not self.pacer.stop and (status=="Network unavailable" or status.startswith("HTTP 5")):
            self.sleep(18)
            return self.call(label,path,parse)
        return value,status
    def background(self,name):
        # Only called after all concurrent work has finished. Allow one retry
        # across the entire background queue. No other work can start during it.
        path=history_path(name)
        value,status=self.obtain(name,path,history)
        if (status!="HTTP 429" or self.mode!="keyless" or self.retried_limit
                or self.rate_wait is None or self.rate_wait>300):
            return value,status
        self.retried_limit=True
        with self.mutex:
            self.notice="HTTP 429"
            self.updated=utc()
        self.sleep(max(75,self.rate_wait))
        self.pacer.stop=None
        value,status=self.call(name,path,history)
        with self.mutex:
            self.notice=""
            self.updated=utc()
        return value,status

    def publish(self, profiles, errors, final=False):
        result = cases(profiles,errors)
        with self.mutex:
            self.results, self.errors = result, dict(errors)
            self.loaded, self.updated = len(profiles),utc()
            if final:
                self.phase = ("failed" if not profiles else "partial" if errors else "complete")
                if errors:
                    self.notice = self.pacer.stop or next(iter(errors.values()))
    def run(self):
        profiles, errors, pending = {}, {}, {}
        dates=None
        def accept(name,bins,status):
            address=POOLS[name]
            if bins is None:
                errors[name]=status
                if status=="Network unavailable" or status.startswith("HTTP 5"):
                    self.pacer.stop=self.pacer.stop or status
            elif dates.get(address) is None:
                errors[name]="Missing creation time"
            else:
                profiles[name]={w:profile(dates[address],bins,start) for w,start in WINDOWS.items()}
            self.publish(profiles,errors)

        try:
            # A single launch batch for the two featured pairs. Do not send additional
            # traffic on a denial. Only already-started requests may finish.
            with ThreadPoolExecutor(max_workers=4) as pool:
                jobs={pool.submit(self.obtain,"Pool creation","multi/"+",".join(POOLS.values()),creation):None}
                for name in ORDER[:3]:
                    jobs[pool.submit(self.obtain,name,history_path(name),history)]=name
                for job in as_completed(jobs):
                    name=jobs.pop(job)
                    if name is None:
                        dates,status=job.result()
                        if not dates:
                            issue=status if dates is None else "Missing pool metadata"
                            self.pacer.stop=self.pacer.stop or issue
                            self.publish({},dict.fromkeys(ORDER,issue),True)
                            return
                    else:
                        pending[name]=job.result()
                    if dates:
                        for n in list(pending):
                            accept(n,*pending.pop(n))
                del job

            for name in ORDER[3:]:
                if self.pacer.stop:
                    errors[name]="Not requested after "+self.pacer.stop
                elif dates.get(POOLS[name]) is None:
                    errors[name]="Missing creation time"
                else:
                    accept(name,*self.background(name))
            self.publish(profiles,errors,True)
        except Exception:
            self.publish({},dict.fromkeys(ORDER,"Calculation stopped"),True)
        finally:
            profiles.clear()
            pending.clear()

    def readiness(self,full=False):
        status=self.view("/api/status")
        if status["phase"] in ("failed","expired"):
            return False
        if full and (status["phase"]!="complete" or status["count"]!=182):
            return False
        with self.mutex:
            return all(self.results.get("original-"+str(i),{}).get("tests",0)>0 for i in (0,1))

    def view(self, route):
        with self.mutex:
            if time.monotonic()-self.born >= TTL:
                self.results.clear()
                self.notice = "Session expired"
                self.phase = "expired"
            status = dict(phase=self.phase,mode=self.mode,loaded=self.loaded,started=self.start,
                          updated=self.updated,notice=self.notice,errors=self.errors,lock=LOCK,
                          attempts=len(self.calls),count=len(self.results))
            if route=="/api/status":
                return status
            if route=="/api/study":
                rows = [{k:v for k,v in r.items() if k not in ("grid","retained","partial","share","first","best")}
                        | {"length":r.get("best",{}).get("length")} for r in self.results.values()]
                return dict(status,windows=PLAN["windows"],pools=POOLS,locked=PLAN["locked_at"],
                            pairs=PLAN["pairs"],calls=self.calls[:], rows=rows)
            return self.results.get(route.removeprefix("/api/test/")) if route.startswith("/api/test/") else None
