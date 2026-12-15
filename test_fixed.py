"""Offline coverage of opt-in keyless snapshots."""
import unittest
import time
from fixed import FixedStudy, projection
from test_release import factory,reject
from provider import TTL


class FixedTests(unittest.TestCase):
    def test_readiness_and_age(self):
        study=FixedStudy(factory)
        self.assertFalse(study.readiness())
        self.assertFalse(study.readiness(True))
        before=study.active
        study.run()
        self.assertTrue(study.readiness(True))
        self.assertIsNone(study.active)
        status=study.view("/api/status")
        self.assertEqual(status["refresh"],"fixed")
        self.assertEqual(status["attempts"],15)
        self.assertNotIn("expiresIn",status)
        before.born=time.monotonic()-3*TTL
        self.assertFalse(before.readiness())
        study.run()
        for _ in range(100):
            self.assertEqual(study.view("/api/status"),status)
            self.assertTrue(study.readiness(True))
            self.assertEqual(len(study.view("/api/study")["rows"]),182)
        self.assertIsNone(study.view("/api/history"))
        self.assertEqual(len(before.calls),15)

    def test_no_extension_on_failure(self):
        study=FixedStudy(reject("HTTP 429"))
        study.run()
        self.assertFalse(study.readiness(True))
        self.assertEqual(study.view("/api/status")["phase"],"failed")
        self.assertEqual(study.view("/api/status")["refresh"],"once")
        study.active.born-=TTL+1
        self.assertEqual(study.view("/api/status")["phase"],"expired")
        self.assertIsNone(study.view("/api/test/original-0"))

    def test_allowlist(self):
        class Bad:
            def view(self,path):
                return {"id":"original-0","fullRatio":1.01,"amount":1,"raw":[],"meta":{},
                        "best":{"length":1,"price":42},"ohlcv_list":[1]}
        self.assertEqual(projection(Bad(),"/api/test/original-0"),
                         {"id":"original-0","fullRatio":1.01,"best":{"length":1}})
        self.assertIsNone(projection(Bad(),"/api/history"))


if __name__=="__main__":
    unittest.main()
