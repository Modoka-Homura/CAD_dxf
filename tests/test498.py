from ai498 import *
import unittest,tempfile
class Checks(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.dir=Path(self.t.name);self.job=self.dir/'job'
        Image.new('RGB',(100,100),'white').save(self.dir/'test.png')
        prepare(self.dir/'test.png',self.job)
        self.s=dict(input_sha256=digest(self.job/'input.json'),canvas=[300,200],boxes={'A':[10,10,20,80,None],'B':[180,10,20,80,None]},contacts={'A':2,'B':2},routes={'a':[[30,20],[180,20]],'b':[[30,60],[180,60]]},labels={'t':['光交',50,120,9,'NOTE',0]},marks=[['pair','a',0,.6,3]],strokes=[],joints=[],north=None,plain=[],joins=[],open={},issues=[])
    def build(self,k='run',**kw):
        save(self.dir/'r.json',self.s);out=self.dir/k
        compile_job(self.job,self.dir/'r.json',out,**kw);return out
    def blocked(self):
        with self.assertRaises(ValueError):self.build()
        self.assertFalse(list((self.dir/'run').glob('*.dxf')))
        self.assertEqual(load(self.dir/'run/audit.json')['status'],'BLOCKED')
    def test_unexplained(self):
        self.s['routes']['a'][1][0]=160;self.blocked()
    def test_marks(self):
        self.s['marks'][0][1]='missing';self.blocked()
    def test_blank(self):
        self.s['labels']={};self.blocked()
    def test_binding(self):
        self.s['input_sha256']='foreign';self.blocked()
    def test_duplicate(self):
        self.s['routes']['b']=self.s['routes']['a'];self.blocked()
    def test_axis(self):
        self.s['routes']['a']=[[30,20],[80,21],[180,20]]
        self.assertEqual(len(load(self.build()/'audit.json')['axis_edits']),1)
    def test_overlap(self):
        self.s['labels']['t2']=self.s['labels']['t'];self.blocked()
    def test_user(self):
        with self.assertRaises(ValueError):validate(self.s,{'ports':{'A':3}})
    def test_swap(self):
        self.s['boxes']['B']=[180,10,20,20,None]
        self.s['boxes']['C']=[180,50,20,20,None]
        self.s['contacts']={'A':2,'B':1,'C':1}
        r=self.s['routes'];rules={'terminals':{'a:1':'B','b:1':'C'}}
        topology(self.s,r,rules)
        r['a'][1],r['b'][1]=r['b'][1],r['a'][1]
        topology(self.s,r,{})
        with self.assertRaises(ValueError):topology(self.s,r,rules)
    def test_equal_port_count_cut(self):
        self.s['routes']['a']=[[30,20],[80,20]]
        self.s['routes']['extra']=[[86,20],[180,20]]
        self.blocked()
    def test_history(self):
        old=self.build();self.s['labels']['t'][0]='新设光交'
        new=self.build('next',previous=old,actor='human_edit')
        self.assertEqual(load(new/'delta.json')['changes']['labels']['t'][0][0],'光交')
    def test_api_mock(self):
        from unittest.mock import patch
        def fake(req,timeout):
            self.assertEqual(len(json.loads(req.data)['messages'][0]['content']),3)
            return io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=json.dumps(self.s)))])).encode())
        with patch.dict(os.environ,OPENAI_API_KEY='dummy',CAD49_MODEL='mock'):
            compile_job(self.job,api(self.job,fake),self.dir/'mock')
if __name__=='__main__':unittest.main()
