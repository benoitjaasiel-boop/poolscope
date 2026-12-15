"""Offline tests. No provider request, environment credential or public binding."""
import threading
import time
import unittest
from provider import Study, SourceError, ORDER, POOLS, WINDOWS, TTL
from rotation import Rotation, REFRESH_AT
from serve import application, settings


def toy(mode, path):
    if path.startswith("multi/"):
        return [{"id":"solana_"+p,"attributes":{"address":p,"pool_created_at":"2025-01-01T00:00:00Z"}}
                for p in POOLS.values()]
    weight=ORDER.index(next(n for n,v in POOLS.items() if path.startswith(v+"/")))+1
    return {"attributes":{"ohlcv_list":[[start+i*3600,1,1,1,1,weight] for start in WINDOWS.values() for i in range(24)]}}


def factory(mode):
    return Study(mode, toy, lambda _:None)


def reject(reason):
    def refused(*_):
        raise SourceError(reason)
    return lambda mode:Study(mode, refused, lambda _:None)


def invoke(app,path,method="GET",query=""):
    lines=[]
    body=b"".join(app({"PATH_INFO":path,"REQUEST_METHOD":method,"QUERY_STRING":query},
                      lambda status, headers:lines.extend([int(status.split()[0]),dict(headers)])))
    return (*lines, body)


class DeploymentTests(unittest.TestCase):
    def test_bind(self):
        self.assertEqual(settings({}),("127.0.0.1",8765,"keyless"))
        for bad in ({"PORT":"0"},{"PORT":"bad"},{"POOLSCOPE_BIND":"::"},{"POOLSCOPE_BIND":"0.0.0.0"},
                    {"POOLSCOPE_SOURCE":"analyst"},{"POOLSCOPE_SOURCE":"analyst","COINGECKO_PRO_API_KEY":"bad\nvalue"}):
            with self.assertRaises(SystemExit):
                settings(bad)
        config={"POOLSCOPE_BIND":"0.0.0.0","POOLSCOPE_SOURCE":"keyless","PORT":"10000",
                "POOLSCOPE_PUBLIC_KEYLESS":"1"}
        self.assertEqual(settings(config),("0.0.0.0",10000,"keyless"))
        for invalid in ({"POOLSCOPE_SOURCE":"analyst"},{"POOLSCOPE_PUBLIC_KEYLESS":"yes"},{"POOLSCOPE_PUBLIC_KEYLESS":"0"}):
            with self.assertRaises(SystemExit):
                settings(config|invalid)

    def test_keyless_never_schedules(self):
        r=Rotation("keyless",factory)
        r.collect(initial=True)
        before=r.active
        r.collect()
        self.assertIs(r.active,before)
        self.assertIsNone(r.next_at)
        self.assertEqual(len(before.calls),15)

    def test_atomic_refresh(self):
        r=Rotation("analyst",factory)
        r.collect(initial=True)
        before=r.active
        self.assertTrue(r.readiness(True))
        self.assertEqual(r.next_at,before.born+REFRESH_AT)
        self.assertLess(r.next_at,before.born+TTL)
        wait=threading.Event()
        release=threading.Event()
        def next_study(mode):
            def blocked(*args):
                wait.set()
                if not release.wait(4): raise SourceError("Network unavailable")
                return toy(*args)
            return Study(mode, blocked, lambda _:None)
        r.factory=next_study
        worker=threading.Thread(target=r.collect)
        worker.start()
        try:
            self.assertTrue(wait.wait(2))
            r.collect()
            self.assertEqual(r.view("/api/status")["refresh"],"checking")
            self.assertTrue(r.readiness(True))
            self.assertIs(r.active,before)
            self.assertEqual(len(r.view("/api/study")["rows"]),182)
        finally:
            release.set()
            worker.join(5)
        self.assertFalse(worker.is_alive())
        self.assertIsNot(r.active,before)
        self.assertTrue(r.readiness(True))
        self.assertEqual(r.stage,"current")

    def test_failed_refresh_then_expiry_and_recovery(self):
        r=Rotation("analyst",factory)
        r.collect(initial=True)
        before=r.active
        r.factory=reject("Network unavailable")
        now=time.monotonic()
        r.collect()
        self.assertIs(r.active,before)
        self.assertEqual(r.stage,"delayed")
        self.assertGreaterEqual(r.next_at,now+600)
        self.assertTrue(r.readiness(True))
        r.active.born-=TTL+1
        self.assertFalse(r.readiness())
        self.assertEqual(r.view("/api/study")["rows"],[])
        self.assertIsNone(r.view("/api/test/original-0"))
        r.factory=factory
        r.collect()
        self.assertTrue(r.readiness(True))

    def test_partial_never_replaces_complete(self):
        r=Rotation("analyst",factory)
        r.collect(initial=True)
        before=r.active
        def partial(mode,path):
            if path.startswith(POOLS[ORDER[-1]]+"/"):
                raise SourceError("HTTP 429",4200)
            return toy(mode,path)
        r.factory=lambda mode:Study(mode,partial,lambda _:None)
        now=time.monotonic()
        r.collect()
        self.assertIs(r.active,before)
        self.assertEqual(r.stage,"delayed")
        self.assertGreaterEqual(r.next_at,now+4200)

    def test_revoked(self):
        r=Rotation("analyst",factory)
        r.collect(initial=True)
        r.factory=reject("HTTP 403")
        r.collect()
        self.assertFalse(r.readiness())
        self.assertEqual(r.stage,"blocked")
        self.assertIsNone(r.next_at)
        self.assertIsNone(r.view("/api/test/original-0"))

    def test_wsgi(self):
        r=Rotation("analyst",factory)
        app=application(r)
        self.assertEqual(invoke(app,"/healthz")[0],200)
        self.assertEqual(invoke(app,"/readyz")[0],503)
        self.assertEqual(invoke(app,"/readyz/full")[0],503)
        r.collect(initial=True)
        self.assertEqual(invoke(app,"/readyz/full")[0],200)
        self.assertEqual(invoke(app,"/",method="HEAD")[2],b"")
        self.assertEqual(invoke(app,"/api/study",query="pool=other")[0],404)
        self.assertEqual(invoke(app,"/api/status",method="POST")[0],405)
        for path in ("/.env","/study.json","/archive.csv","/provider.py","/api/test/nonexistent","/api/candles"):
            self.assertEqual(invoke(app,path)[0],404)
        for path in ["/","/app.js","/style.css","/api/study","/api/test/original-0","/api/status"]:
            code,headers,body=invoke(app,path)
            self.assertEqual(code,200)
            self.assertEqual(headers["Cache-Control"],"no-store")
            self.assertNotIn(b"ohlcv_list",body)
            self.assertNotIn(b"COINGECKO_PRO_API_KEY",body)
            self.assertNotIn(b"x-cg-pro-api-key",body)
        self.assertEqual(len(r.active.calls),15)


if __name__=="__main__":
    unittest.main()
