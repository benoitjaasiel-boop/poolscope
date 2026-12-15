"""Inspect a local study. Only the explicit --analyst option contacts CoinGecko."""
import json, os, hashlib, argparse
from urllib.request import urlopen
from analysis import LOCK, WINDOWS, PLAN

def check(test,reason):
    if not test:
        raise ValueError(reason)

def get(route):
    with urlopen("http://127.0.0.1:"+str(int(os.getenv("PORT","8765")))+"/api/"+route,timeout=8) as r:
        return json.load(r)

# References for the 89-second film. These are hashes of derived comparisons only.
# Excluding fetch times and provider mode allows another run of the same design.
FILM = {
    "00:04 RUMORS / LIANG":"2946e55ae583c8c618d4dddd56b342e72911ef3172d6710ac7c39cce9409fa4f",
    "00:37 STONK / LIANG":"fc99d395d49fc8446a51737dcc6480263a3e45eaa2cafde6b4babe278145cac7",
    "01:19 Follow-up":"5d5e017634a4b483d74598f50837530da6954311f97fffbb61b996ee424a36c6"
}

def film_check(results):
    ok = True
    for title,expected in FILM.items():
        compact=json.dumps(results[title],sort_keys=True,separators=(",",":")).encode()
        same=hashlib.sha256(compact).hexdigest()==expected
        print("MATCH" if same else "DIFFERENT",title)
        ok &= same
    return ok

def analyst():
    """A server-operator check only. Never pass credentials as arguments."""
    from urllib.request import Request, build_opener
    from urllib.error import HTTPError
    from provider import NoRedirect
    secret=os.environ.get("COINGECKO_PRO_API_KEY","").strip()
    if not secret:
        print("NO_SERVER_KEY. No request made. The keyless study is unaffected.")
        return 4
    if not secret.isascii() or not secret.isprintable() or any(c.isspace() for c in secret):
        print("BAD_SERVER_CONFIG. No request made.")
        return 4
    try:
        req=Request("https://pro-api.coingecko.com/api/v3/key",
                    headers={"Accept":"application/json","x-cg-pro-api-key":secret})
        with build_opener(NoRedirect).open(req,timeout=12) as r:
            payload=r.read(32769)
        if len(payload)>32768:
            raise ValueError()
        detail=json.loads(payload)
        plan=detail.get("plan")
        quota=detail.get("current_remaining_monthly_calls")
        rpm=detail.get("rate_limit_request_per_minute")
        if not isinstance(plan,str) or type(quota)!=int or type(rpm)!=int:
            raise ValueError()
    except HTTPError as ex:
        ex.close()
        print("API access not confirmed. HTTP",ex.code)
        return 5
    except Exception:
        print("API access not confirmed. Network or response error.")
        return 5
    print("Account metadata read. This does not establish licensing rights.")
    if plan.strip().casefold()!="analyst":
        print("ANALYST_NOT_IDENTIFIED. Verify the project entitlement separately.")
        return 6
    if quota<15 or rpm<15:
        print("ANALYST_IDENTIFIED. Insufficient reported capacity for one normal run.")
        return 7
    print("ANALYST_IDENTIFIED. Account reports capacity for 15 calls before retries.")
    return 0

def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--analyst",action="store_true",help="Optional server-only account check. Does not contact the study UI.")
    group.add_argument("--film",action="store_true",help="Compare the two featured results and seven follow-up summaries with the filmed study")
    args=parser.parse_args()
    if args.analyst:
        return analyst()
    print("Powered by CoinGecko API / GeckoTerminal | https://www.geckoterminal.com/")
    results={}
    study=get("study")
    check(study["lock"]==LOCK,"Study ID mismatch")
    if study["phase"]!="complete":
        print("No full result.",study["phase"],study["notice"],study["loaded"],"of 14 histories received.")
        return 2
    rows=study["rows"]
    for window in WINDOWS:
        batch=[r for r in rows if r["window"]==window]
        check(len(batch)==len({frozenset((r['a'],r['b'])) for r in batch})==91,"Pair list mismatch")
        print(window,[(state,sum(r["state"]==state for r in batch)) for state in ("reversal","holds","insufficient")])
    for i,pair in enumerate(PLAN["primary"]):
        r=get("test/original-"+str(i))
        results[("00:37 STONK / LIANG","00:04 RUMORS / LIANG")[i]]=r
        check([r["a"],r["b"]]==pair,"Pool identity mismatch")
        if r["state"]=="insufficient":
            print(*pair,"insufficient",r["reason"])
            continue
        grid=r["grid"]
        check(all(set(row)<=set("FTH") and len(row)==r['matched']-j for j,row in enumerate(grid)),"Bad grid")
        check(sum(row.count("F") for row in grid)==r["flips"] and sum(map(len,grid))==r["tests"],"Count mismatch")
        print(*pair,"full",r["fullRatio"],"matched",r["matchedRatio"],"reversals",r["flips"],"/",r["tests"],"after",r["best"]["afterRatio"])
    fixed=[r for r in rows if r["fixed"]]
    check([[r['a'],r['b']] for r in fixed]==PLAN["pairs"],"Fixed pair list mismatch")
    for r in fixed:
        print(r["a"],r["b"],r["state"],"matched",r["matched"],"single-hour reversals",r["single"] if r["tests"] else "unknown")
    if args.film:
        results["01:19 Follow-up"]=fixed
        print("Comparing derived outputs, checked at",study["updated"],"via",study["mode"])
        if not film_check(results):
            print("Use current server results. The filmed run differs. Check Method and the source version.")
            return 3
    return 0
if __name__=="__main__":
    try:raise SystemExit(main())
    except OSError:raise SystemExit("Start the local server first.")
