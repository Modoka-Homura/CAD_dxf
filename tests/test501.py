import unittest
import test498
from workflow501 import *
class Flow(unittest.TestCase):
    setUp=test498.Checks.setUp
    def first(self):
        self.c=self.dir/'case';self.p=self.dir/'ai.json'
        save(self.p,self.s)
        return start(self.job,self.c,self.p,'simulation')
    def vote(self,v='pass',cat='text'):
        r=history(self.c)['runs'][-1]
        save(self.p,dict(parent=r['candidate'],category=cat,verdict=v,evidence='sim F0 t'))
        return review(self.c,self.p)
    def test_closed(self):
        self.assertEqual(self.first(),'WAIT_REVIEW')
        with self.assertRaises(ValueError):retry(self.c,self.p)
        with self.assertRaises(ValueError):patch(self.s,[dict(path=['labels','t',0],old='wrong',new='n')])
        self.assertEqual(self.vote(),'REVIEW_PASSED')
        with self.assertRaises(ValueError):self.vote()
    def test_guard(self):
        self.first();(self.c/'1/received.txt').write_text('changed')
        with self.assertRaisesRegex(ValueError,'attempt changed'):history(self.c)
    def test_source(self):
        self.first();(self.c/'source/input.json').write_text('changed')
        with self.assertRaisesRegex(ValueError,'source changed'):history(self.c)
    def test_unknown(self):
        self.s['issues']=['unresolved'];self.first()
        self.assertEqual(self.vote(),'HUMAN')
    def test_invalid(self):
        self.s['labels']={}
        self.assertEqual(self.first(),'RETRY')
        self.assertFalse(list(self.c.rglob('*.dxf')))
        self.assertEqual(retry(self.c,self.p),'HUMAN')
        with self.assertRaises(ValueError):retry(self.c,self.p)
    def test_fail(self):
        self.first()
        save(self.p,dict(parent='wrong',verdict='pass',evidence='x'))
        with self.assertRaises(ValueError):review(self.c,self.p)
        self.assertEqual(self.vote('fail'),'RETRY')
        with self.assertRaises(ValueError):retry(self.c,self.p,self.p)
        r=history(self.c)['runs'][0]
        save(self.p,dict(parent=r['received'],reason='typo',edits=[dict(path=['labels','t',0],old='光交',new='光分')]))
        self.assertEqual(retry(self.c,self.p),'WAIT_REVIEW')
        self.assertEqual(self.vote('fail'),'HUMAN')
    def test_archive(self):
        self.first();self.vote('fail','unsupported')
        q=self.dir/'never.py';q.write_text('raise RuntimeError()')
        r=history(self.c)['runs'][0]
        self.s['labels']['t'][0]='光分'
        save(self.p,dict(parent=r['received'],reason='simulate',scene=self.s))
        self.assertEqual(retry(self.c,self.p,q),'WAIT_REVIEW')
        self.assertEqual(digest(q),digest(self.c/'2/auxiliary.py.disabled'))
    def test_bad_json(self):
        p=self.dir/'bad';p.write_text('{')
        c=self.dir/'case'
        self.assertEqual(start(self.job,c,p),'RETRY')
        save(p,dict(parent=digest(p),reason='format',scene=self.s))
        self.assertEqual(retry(c,p),'WAIT_REVIEW')
    def test_scan(self):
        from lean499 import scan
        job=self.dir/'scan'
        scan(self.dir/'test.png',job,[[0,0,40,40]])
        self.s['input_sha256']=digest(job/'input.json')
        p=self.dir/'res'
        p.write_text('```json\n'+json.dumps(self.s)+'\n```')
        c=self.dir/'case'
        self.assertEqual(start(job,c,p),'WAIT_REVIEW')
        with zipfile.ZipFile(c/'1/visual.zip') as z:
            self.assertTrue({'overview.png','crop0.png','preview.png'}<=set(z.namelist()))
