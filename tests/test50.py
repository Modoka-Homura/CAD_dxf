import unittest, tempfile, json, math
from pathlib import Path
from param50 import expand,cable
import ai498 as ai
from PIL import Image
class Param(unittest.TestCase):
 def setUp(self):
    self.s={'boxes':{'D':[10,10,40,40,None]},'routes':{},'labels':{},'marks':[],'strokes':[],'joints':[],'joins':[],'ops':{}}
    self.b=dict(ids=dict(prefix='P',count=3),device='D',side='R',length=30,increment=10,to=5)
    self.s['ops']['bundles']=[self.b]
 def runop(self):return expand(self.s)[0]
 def test_edges(self):
    for side,p in [('R',[50,20]),('L',[10,20]),('T',[20,10]),('B',[20,50])]:
        self.b['side']=side;self.assertEqual(self.runop()['routes']['P1'][0],p)
 def test_nested(self):self.assertEqual(self.runop()['routes']['P3'],[[50,40],[100,40],[100,5]])
 def test_free(self):
    self.s['ops']['bundles']=[dict(start=[1,2],step=[0,6],direction='R',length=20,ids=['a','b'])]
    self.assertEqual(self.runop()['routes']['b'],[[1,8],[21,8]])
 def test_limit(self):
    self.b['pitch']=50
    with self.assertRaises(ValueError):self.runop()
 def test_duplicate(self):
    self.s['routes']['P2']=[]
    with self.assertRaises(ValueError):self.runop()
 def test_specs(self):
    self.s['ops']['labels']=[dict(ids=['a','b'],cores=[12,48],start=[2,3],step=[0,12],height=5,angle=90)]
    self.assertEqual(self.runop()['labels']['b'],['GYTA-48D',2,15,5,'CABLE',90])
    with self.assertRaises(ValueError):cable(0)
 def test_table(self):
    self.s['ops']['tables']=[dict(id='Q',start=[0,0],widths=[10,60],height=4,row=10,cells=[[1,'光缆'],[2,None]])]
    s=self.runop();self.assertEqual((len(s['strokes']),len(s['labels'])),(6,3))
    self.s['ops']['tables'][0]['cells'][1]=[1]
    with self.assertRaises(ValueError):self.runop()
 def test_triple(self):
    self.s['ops']['marks']=[dict(ids=['P1','P2'],kind='triple',segment=0,dist=[10,20],size=3)]
    self.assertEqual(len(self.runop()['strokes']),12)
 def test_extra(self):
    self.s['ops'].update(dashed=[[[1,2],[100,2],4]],rings=[[30,30,2]],red=[[[10,25],[30,35]]])
    self.assertEqual([a[0] for a in self.runop()['strokes']],['DASH']*4+['RED_INK','RING'])
 def crossing(self):
    self.s['routes'].update(v=[[65,1],[65,60]],t=[[80,5],[120,5]])
    self.s['ops']['bridges']=[dict(ids=['P1'],segment=0,over=['v'],radius=3,count=1)]
    self.s['joins']=[['P1',2,'t',0]]
    self.s['marks']=[['bar','P1',0,.8,2],['pair','P1',1,.4,2]]
 def test_remap(self):
    self.crossing();s=self.runop()
    self.assertEqual(s['joins'][0][1],4)
    self.assertEqual([r[2] for r in s['marks']],[2,3])
    self.assertAlmostEqual(s['marks'][0][3],.5)
 def test_no_join_arc(self):
    self.crossing();self.s['joints']=[[65,20,2]]
    with self.assertRaises(ValueError):self.runop()
 def test_mark_on_arc(self):
    self.crossing();self.s['marks'][0][3]=.5
    with self.assertRaises(ValueError):self.runop()
 def test_bad_over(self):
    self.crossing();self.s['ops']['bridges'][0]['count']=2
    with self.assertRaises(ValueError):self.runop()
 def test_overlapping_arcs(self):
    self.crossing();self.s['ops']['bridges']=[dict(ids=['P1'],segment=0,at=[64,66],radius=3)]
    with self.assertRaises(ValueError):self.runop()
 def test_open(self):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);im=root/'s.png';Image.new('RGB',(80,80),'white').save(im)
        job=root/'job';ai.prepare(im,job)
        self.s.update(canvas=[200,200],contacts={'D':3},plain=[],issues=[],north=None,open={'P1:1':'out','P2:1':'out','P3:1':'cut'},out_evidence={'P2:1':'F0 visible off sheet'},input_sha256=ai.digest(job/'input.json'))
        self.s['labels']['t']=['光缆',100,100,5,'NOTE',0]
        ai.save(root/'r',self.s);out=root/'out';ai.compile_job(job,root/'r',out)
        self.assertEqual(ai.load(out/'audit.json')['unconfirmed_ends'],['P1:1'])
        self.assertTrue((out/'param.json').is_file())
