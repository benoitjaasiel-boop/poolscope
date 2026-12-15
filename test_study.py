"""Offline unit tests. Toy inputs here never appear in the live application."""
import io, unittest, os, json
from unittest.mock import patch
from decimal import Decimal as D
from analysis import parse_rows,profile,compare,POOLS,ORDER,PLAN,WINDOWS,PAIRS
from provider import Study,SourceError,get,BASE,TTL,Pacer,retry_seconds

def synthetic(a,b):
    def side(q):
        return dict(enumerate(q)),sum(q) if all(q) else None,0
    return compare(side(a),side(b))

class StudyTests(unittest.TestCase):
    def test_fixed(self):
        ns=sorted(POOLS,key=POOLS.get)
        self.assertEqual([ns[i:i+2] for i in range(0,14,2)],PLAN["pairs"])
        self.assertEqual(len(set(tuple(sorted(p)) for p in PAIRS)),91)
    def test_states(self):
        for a,b,want in [([1],[2],"insufficient"),([2,1],[1,2],"insufficient"),
                          ([2,None,2],[3,4,7],"insufficient"),([3,3,3],[1,1,1],"holds"),
                          ([18,3,3],[2,7,8],"reversal")]:
            r=synthetic(a,b)
            self.assertEqual(r["state"],want)
            if want=="insufficient":self.assertEqual(r["tests"],0)
    def test_exact(self):
        a=parse_rows([[0,1,2,1,1,D("0.123456789123456789")],[3600,1,2,1,1,0],[7200,1,2,1,1,9],[7200,1,2,1,1,2]])
        self.assertEqual(a,{0:123456789123456789,3600:None,7200:None})
    def test_tie(self):
        r=synthetic([2,1,1,1],[1,1,1,1])
        self.assertEqual(r["grid"][0],"THHH")
        self.assertEqual((r["tests"],r["single"],r["state"]),(7,0,"holds"))
    def test_partial(self):
        events={i*3600:2 for i in range(24)}
        r=compare(profile(90,events,0),profile(0,events,0))
        self.assertEqual((r["eligible"],r["fullRatio"],r["partial"]),(23,1.0,[1,0]))
    def test_precision(self):
        r=synthetic([10**18+2,10**18,10**18],[10**18,10**18+1,10**18])
        self.assertEqual((r["single"],r["best"]["start"]),(1,0))
    def test_rate_limit(self):
        def refused(*args):raise SourceError("HTTP 429")
        s=Study("keyless",refused,lambda _:None)
        s.run()
        self.assertEqual((s.phase,len(s.calls),len(s.results)),("failed",1,182))
        self.assertFalse(s.readiness())
        self.assertTrue(all(r['state']=='insufficient' and r['tests']==0 for r in s.results.values()))
        self.assertIsNone(s.view('/api/test/other'))
    def test_outage(self):
        waits=[]
        def outage(*args):raise SourceError("Network unavailable")
        s=Study("keyless",outage,waits.append)
        s.run()
        self.assertEqual(s.phase,"failed")
        self.assertTrue(2<=len(s.calls)<=8)
        self.assertTrue(all(c["item"] in {"Pool creation",*ORDER[:3]} for c in s.calls))
        for item in set(c["item"] for c in s.calls):
            self.assertLessEqual(sum(c["item"]==item for c in s.calls),2)
        self.assertIn(18,waits)
    def test_account_status(self):
        from contextlib import redirect_stdout
        from check import analyst
        from urllib.error import HTTPError
        marker="offline-test-placeholder"
        with patch.dict(os.environ,{"COINGECKO_PRO_API_KEY":""}),patch("urllib.request.build_opener") as opener,redirect_stdout(io.StringIO()):
            self.assertEqual(analyst(),4)
            opener.assert_not_called()
        with patch.dict(os.environ,{"COINGECKO_PRO_API_KEY":marker}):
            for value,code in [(("Analyst",90,500),0),(("Other",400,500),6),(("Analyst",10,500),7),(None,5)]:
                buf=io.StringIO()
                with patch("urllib.request.build_opener") as setup,redirect_stdout(buf):
                    if value:
                        payload=dict(zip(["plan","current_remaining_monthly_calls","rate_limit_request_per_minute"],value))
                        payload["extra"]=marker
                        setup.return_value.open.return_value=io.BytesIO(json.dumps(payload).encode())
                    else:
                        setup.return_value.open.side_effect=HTTPError('unused',403,marker,None,None)
                    self.assertEqual(analyst(),code)
                    req=setup.return_value.open.call_args.args[0]
                    self.assertEqual(req.full_url,"https://pro-api.coingecko.com/api/v3/key")
                    self.assertEqual(req.get_header("X-cg-pro-api-key"),marker)
                    self.assertNotIn(marker,buf.getvalue())
    def test_budget(self):
        clock=[0]
        def advance(dt):clock[0]+=dt
        p=Pacer('keyless',advance,lambda:clock[0])
        for _ in range(25):p.start()
        self.assertLess(p.starts[3],1)
        self.assertGreaterEqual(min(b-a for a,b in zip(p.starts,p.starts[4:])),62.99)
        p.stop="HTTP 429"
        self.assertEqual(p.start(),"HTTP 429")
        self.assertEqual(len(p.starts),25)
    def test_readiness(self):
        s=Study("keyless")
        self.assertFalse(s.readiness())
        s.results={f"original-{i}":{"tests":84} for i in range(2)}
        self.assertTrue(s.readiness())
        self.assertFalse(s.readiness(full=True))
        s.born-=TTL+1
        self.assertFalse(s.readiness())
    def test_no_key(self):
        with patch.dict(os.environ,{"COINGECKO_PRO_API_KEY":""}):
            with self.assertRaisesRegex(SourceError,"configuration missing"):get("analyst","unused")
    def test_headers(self):
        class Sender:
            def open(self,req,timeout):
                self.request=req
                return io.BytesIO(b'{"data":[]}')
        sender=Sender()
        with patch("provider.build_opener",return_value=sender),patch.dict(os.environ,{"COINGECKO_PRO_API_KEY":"test-only"}):
            for mode in ("analyst","keyless"):
                get(mode,"sample")
                req=sender.request
                self.assertTrue(req.full_url.startswith(BASE[mode]))
                self.assertNotIn("test-only",req.full_url)
                self.assertEqual("test-only" in dict(req.header_items()).values(),mode=="analyst")
    def test_backoff(self):
        waits=[]
        calls=[]
        def limited(mode,path):
            calls.append(path)
            if len(calls)==2:
                return {"attributes":{"ohlcv_list":[]}}
            raise SourceError("HTTP 429",97)
        s=Study("keyless",limited,waits.append)
        self.assertEqual(s.background(ORDER[3]),({},"OK"))
        self.assertIn(97,waits)
        self.assertEqual(calls[0],calls[1])
        self.assertEqual(s.background(ORDER[4]),(None,"HTTP 429"))
        self.assertEqual(s.pacer.stop,"HTTP 429")
        self.assertEqual(len(calls),3)
        self.assertEqual(retry_seconds('102'),102)
        self.assertEqual(retry_seconds('2'),75)
        self.assertEqual(retry_seconds(None),75)
        self.assertGreater(retry_seconds('later'),300)
    def test_long_backoff(self):
        def refused(*args):raise SourceError("HTTP 429",1800)
        waits=[]
        s=Study("keyless",refused,waits.append)
        self.assertEqual(s.background(ORDER[3]),(None,"HTTP 429"))
        self.assertEqual(len(s.calls),1)
        self.assertEqual(waits,[])
    def test_fixed_provider(self):
        def fake(mode,path):
            if path.startswith("multi/"):
                return [dict(id="solana_"+a,attributes=dict(address=a,pool_created_at="2020-01-01T00:00:00Z")) for a in POOLS.values()]
            if path.startswith(POOLS[ORDER[3]]):raise SourceError("HTTP 429")
            k=3 if path.startswith(POOLS[ORDER[0]]) else 2
            return {"attributes":{"ohlcv_list":[[w+i*3600,1,1,1,1,k] for w in WINDOWS.values() for i in range(24)]}}
        s=Study("keyless",fake,lambda _:None)
        s.run()
        self.assertEqual((s.phase,s.loaded,len(s.calls)),("partial",3,6))
        self.assertEqual(s.results["original-0"]["tests"],222)
        self.assertEqual(len([x for x in s.results.values() if x["fixed"]]),7)
        self.assertNotIn('ohlcv_list',json.dumps(s.view('/api/study')))
        s.born-=TTL+1
        self.assertEqual(s.view('/api/study')['rows'],[])
        self.assertIsNone(s.view('/api/test/original-0'))
if __name__=="__main__":
    unittest.main()
