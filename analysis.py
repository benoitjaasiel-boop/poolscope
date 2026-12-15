"""Pure comparison functions. No external dependencies or storage."""
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from itertools import combinations
from hashlib import sha256
import json
from pathlib import Path

SOURCE = Path(__file__).with_name("study.json").read_bytes().replace(b"\r\n", b"\n")
LOCK = sha256(SOURCE).hexdigest()
if LOCK != "94ba900cdcda5d14eadd8391c0abd792a49dea1547e2340212923e9f5e8dc7e6":
    raise ValueError("Study design changed. Create and document a separate run.")
PLAN = json.loads(SOURCE)
POOLS = PLAN["pools"]
ORDER = list(dict.fromkeys(["STONK", "LIANG", "RUMORS", *POOLS]))
PAIRS = [tuple(p) for p in PLAN["primary"] + PLAN["pairs"]]
for a, b in combinations(ORDER, 2):
    if (a, b) not in PAIRS and (b, a) not in PAIRS:
        PAIRS.append((a, b))
assert len(PAIRS) == 91 and len({frozenset(x) for x in PAIRS}) == 91

def epoch(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Missing zone")
    return dt.timestamp()

WINDOWS = {k: int(epoch(v[0])) for k, v in PLAN["windows"].items()}
HOUR = 3600
SCALE = 10**18

def parse_rows(items):
    """Invalid, duplicate and empty bins stay unknown. No binary volume arithmetic."""
    bins = {}
    for row in items:
        if not isinstance(row, list) or not row or type(row[0]) != int or row[0] % HOUR:
            raise ValueError("Unexpected UTC bin")
        t = row[0]
        if t in bins or len(row) != 6:
            bins[t] = None
            continue
        bins[t] = None
        if not all(type(x) in (int, Decimal) for x in row[1:]):
            continue
        o, high, low, close, volume = map(Decimal, row[1:])
        if not all(x.is_finite() for x in (o,high,low,close,volume)):
            continue
        if not 0 < low <= min(o,close) <= max(o,close) <= high:
            continue
        if not 0 < volume < 10**22 or volume.as_tuple().exponent < -18:
            continue
        with localcontext() as ctx:
            ctx.prec = 60
            bins[t] = int(volume*SCALE)
    return bins

def profile(created, bins, start):
    partial = 0
    total = 0
    full = {}
    valid = True
    for k in range(24):
        t = start + k*HOUR
        if t + HOUR <= created:
            continue
        amount = bins.get(t)
        if not amount:
            valid = False
        else:
            total += amount
        if t >= created:
            full[k] = amount
        else:
            partial = 1
    return full, total if valid and total else None, partial

def ratio(a, b, factor=1, places=2):
    if not a or not b:
        return None
    with localcontext() as ctx:
        ctx.prec = 64
        return float(round(Decimal(a*factor)/Decimal(b), places))

def compare(p, q):
    (x, tx, px), (y, ty, py) = p, q
    shared = sorted(set(x) & set(y))
    hits = [k for k in shared if x[k] and y[k]]
    n = len(hits)
    a, b = sum(x[k] for k in hits), sum(y[k] for k in hits)
    d = a-b
    out = dict(eligible=len(shared), matched=n, fullRatio=ratio(tx,ty), partial=[px,py],
               state="insufficient", tests=0, flips=0, single=0)
    reason = ("No shared full hours" if not shared else "Missing or invalid shared hours" if n != len(shared)
              else "Fewer than two matches" if n < 2 else "Starting totals tied" if d == 0 else "")
    if reason:
        return dict(out, reason=reason)
    if hits != list(range(hits[0], hits[-1]+1)):
        raise ValueError("Non-contiguous matches")
    margin = [x[k]-y[k] for k in hits]
    prefix = [0]
    for val in margin:
        prefix.append(prefix[-1]+val)
    grid, best, score = [], None, None
    direction = 1 if d > 0 else -1
    for length in range(1, n//2+1):
        row = ""
        for i in range(n-length+1):
            remain = d-(prefix[i+length]-prefix[i])
            # Separate exact sum over the retained observations.
            other = sum(x[k] for j,k in enumerate(hits) if not i <= j < i+length)
            second = sum(y[k] for j,k in enumerate(hits) if not i <= j < i+length)
            if other-second != remain:
                raise ArithmeticError("Retained sum mismatch")
            flip = remain*direction < 0
            row += "F" if flip else "H" if remain else "T"
            out["tests"] += 1
            out["flips"] += int(flip)
            out["single"] += int(flip and length == 1)
            key = (0, length, remain*direction, i) if flip else (1, remain*direction, i, length)
            if score is None or key < score:
                score = key
                best = dict(start=hits[i], length=length, afterRatio=ratio(other,second),
                            afterShare=ratio(other,other+second,100,2), afterSide=(remain>0)-(remain<0))
        grid.append(row)
    # Only one recommended before/after comparison. No hourly values, totals or per-block ratios.
    return dict(out, state="reversal" if out["flips"] else "holds", first=hits[0],
                matchedRatio=ratio(a,b), retained=[ratio(a,tx,100,1),ratio(b,ty,100,1)],
                share=ratio(a,a+b,100,2), side=direction, best=best, grid=grid)
