
"""Run entirely offline using synthetic studies. No hosted sample is required."""
import base64,gzip,hashlib,json,unittest
from unittest.mock import patch
from test_release import factory,invoke
from fixed import FixedStudy
from snapshot import Snapshot
from serve import application,settings,select_study


def sample():
    instance=FixedStudy(factory)
    instance.run()
    index=instance.view('/api/study')
    doc={k:index[k] for k in ('started','updated','calls','lock')}
    doc['details']=[instance.view('/api/test/'+row['id']) for row in index['rows']]
    return doc,index


def synthetic(doc):
    raw=json.dumps(doc).encode()
    value=base64.b64encode(gzip.compress(raw)).decode()
    with patch('snapshot.PIN',hashlib.sha256(raw).hexdigest()):
        return select_study('snapshot',{'POOLSCOPE_SAMPLE_B64':value})


class SnapshotTests(unittest.TestCase):
    def test_hosted_without_provider(self):
        doc,index=sample()
        self.assertEqual(settings(dict(POOLSCOPE_BIND='0.0.0.0',POOLSCOPE_SOURCE='snapshot')),
                         ('0.0.0.0',8765,'snapshot'))
        with patch('socket.socket.connect',side_effect=AssertionError()),patch('provider.Study.run',side_effect=AssertionError()):
            obj=synthetic(doc)
            self.assertFalse(hasattr(obj,'run'))
            app=application(obj)
            for url in ('/healthz','/readyz','/readyz/full'):
                self.assertEqual(invoke(app,url)[0],200)
            self.assertEqual(json.loads(invoke(app,'/api/study')[2]),dict(index,mode='snapshot'))
            for detail in doc['details']:
                self.assertEqual(json.loads(invoke(app,'/api/test/'+detail['id'])[2]),detail)
            for uri in ('/api/snapshot','/api/sample','/snapshot.py','/study.json','/.env'):
                self.assertEqual(invoke(app,uri)[0],404)
            self.assertEqual(invoke(app,'/api/study',query='download=1')[0],404)

    def test_reject_missing_or_wrong_pin(self):
        for value in (None,'','x'*60001,'?','AAAA',
                      base64.b64encode(gzip.compress(b'{}')).decode(),
                      base64.b64encode(gzip.compress(b'z'*200000)).decode()):
            with self.assertRaises(SystemExit):
                Snapshot(value)
        with self.assertRaises(SystemExit):
            select_study('keyless',{'POOLSCOPE_SAMPLE_B64':'wrong mode'})

    def test_reject_unexpected_fields_and_partial(self):
        doc,_=sample()
        doc['details'][0]['raw']=[]
        with self.assertRaises(SystemExit):
            synthetic(doc)
        doc['details'][0].pop('raw')
        doc['details'][0]['flips']+=1
        with self.assertRaises(SystemExit):
            synthetic(doc)
        doc['details'].pop()
        with self.assertRaises(SystemExit):
            synthetic(doc)
