from lean499 import *
from unittest.mock import patch
import unittest,tempfile
class Lean(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.d=Path(self.temp.name);self.j=self.d/'job';self.prev=self.d/'prev';self.scope=self.d/'scope'
        im=Image.new('RGB',(2100,1200),'white');im.putpixel((24,58),(12,13,14));im.save(self.d/'test.png')
        scan(self.d/'test.png',self.j,[[20,50,80,120]])
        self.prev.mkdir()
        from sample import scene; s=scene();s['input_sha256']=digest(self.j/'input.json')
        save(self.prev/'raw.json',s)
        inquire(self.j,self.prev,self.scope,['labels:T001'],[20,50,80,120])
        self.p=dict(parent=digest(self.prev/'raw.json'),set={'labels:T001':['北',*s['labels']['T001'][1:]]})
    def apply(self):
        save(self.d/'p.json',self.p)
        apply_delta(self.j,self.prev,self.scope,self.d/'p.json',self.d/'new')
    def test_pixels(self):
        self.assertEqual(Image.open(self.j/'crop0.png').getpixel((4,8)),(12,13,14))
        self.assertEqual(set(zipfile.ZipFile(self.j/'request.zip').namelist()),{'request.txt','overview.png','crop0.png'})
        with self.assertRaises(ValueError):clip(source(self.j),[-1,0,2,3],self.d/'bad.png')
    def test_change(self):
        self.apply()
        self.assertEqual(set(load(self.d/'new/delta.json')['changes']),{'labels'})
        self.assertEqual(load(self.prev/'raw.json')['labels']['T001'][0],'N')
    def test_scope(self):
        self.p['set']['routes:N1']=[];self.assertRaises(ValueError,self.apply)
    def test_moved(self):
        self.p['set']['labels:T001'][1]+=1;self.assertRaises(ValueError,self.apply)
    def test_version(self):
        self.p['parent']='old';self.assertRaises(ValueError,self.apply)
    def test_cost(self):
        save(self.d/'bill',dict(model='dummy',usage=dict(prompt_tokens=10000,completion_tokens=1000,prompt_tokens_details=dict(cached_tokens=4000))))
        self.assertAlmostEqual(costs([self.d/'bill'],[2.5,.25,15],100,1)['usd'],.031)
    def test_send(self):
        for folder,n in [(self.j,2),(self.scope,1)]:
            def fake(req,timeout):
                self.assertEqual(len(json.loads(req.data)['messages'][0]['content']),1+2*n)
                return io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content='{}'))])).encode())
            with patch.dict(os.environ,OPENAI_API_KEY='fake',CAD49_MODEL='test'):api(folder,fake,folder==self.scope)
