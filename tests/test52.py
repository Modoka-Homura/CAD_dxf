from pathlib import Path
import tempfile,unittest
import ezdxf
from ezdxf.enums import TextEntityAlignment
from PIL import Image, ImageDraw
from ai498 import prepare,save,digest,load
from workflow501 import start,review
from check52 import inspect
from sample import scene

class Readback(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.d=self.root/'candidate.dxf'
        self.doc=ezdxf.new()
        self.m=self.doc.modelspace()
    def wire(self,*points):
        return self.m.add_lwpolyline(points,format='xyb',dxfattribs={'layer':'ROUTE'})
    def check(self,s=None):
        self.doc.saveas(self.d)
        before=digest(self.d)
        data=inspect(self.d,s)
        self.assertEqual(before,digest(self.d))
        return {w['kind'] for w in data['warnings']}
    def test_backtrack(self):
        self.wire((2,0),(5,0),(2,0))
        self.assertIn('duplicate',self.check())
    def test_nested_and_short(self):
        self.wire((0,0),(8,0))
        self.wire((4,0),(5,0))
        self.assertEqual(self.check(),{'short_leg','partial_overlap'})
    def test_endpoint_not_overlap(self):
        self.wire((0,0),(8,0),(12,0))
        self.wire((4,-5),(4,5))
        self.assertFalse(self.check())
    def test_bridge_not_chord(self):
        self.wire((0,0,1),(8,0))
        self.wire((8,0),(0,0))
        self.assertFalse(self.check())
    def test_rotated_rectangle(self):
        self.m.add_lwpolyline([(0,0),(3,3),(4,2),(1,-1)],close=True,dxfattribs={'layer':'BOX'})
        self.assertFalse(self.check())
    def test_skew(self):
        self.m.add_lwpolyline([(0,0),(3,3),(4,2),(1,-2)],close=True,dxfattribs={'layer':'FRAME'})
        self.assertIn('non_rectangle',self.check())
    def test_float(self):
        self.m.add_lwpolyline([(0,0),(3,0),(3,3),(0,3)],close=True,dxfattribs={'layer':'BOX'})
        self.wire((4,2),(12,2))
        self.assertIn('near_box_gap',self.check())
    def test_changed_bridge(self):
        self.wire((60,-70,1),(340,-70))
        self.assertTrue({'wire_geometry','wire_count','box_diagonal','port_count'}<=self.check(scene()))
    def test_labels(self):
        for t in ['AB','CD']:
            self.m.add_text(t,dxfattribs={'height':10,'rotation':90}).set_placement((2,-2),align=TextEntityAlignment.MIDDLE_CENTER)
        self.assertEqual(self.check({'canvas':[100,100]}),{'text_overlap','text_bounds'})
    def compare(self,draw,expected):
        img=Image.new('L',(400,200),255)
        pen=ImageDraw.Draw(img)
        for x,y in draw:pen.line((0,y,x,y),fill=0,width=2)
        img.save(self.root/'in.png')
        save(self.root/'limits.json',dict(photo_sections={'test':dict(frame=0,photo=['h',190,40,160],drawing=['h',190,40,160])}))
        job=self.root/'job';case=self.root/'case'
        prepare(self.root/'in.png',job,self.root/'limits.json')
        s=scene();s['input_sha256']=digest(job/'input.json')
        p=self.root/'response.json';save(p,s)
        self.assertEqual(start(job,case,p),'WAIT_REVIEW')
        a=load(case/'1/result/audit.json')['check52']
        self.assertEqual(a['sections']['test']['status'],expected)
        save(p,dict(parent=a['dxf_sha256'],verdict='pass',evidence='test'))
        self.assertEqual(review(case,p),'REVIEW_PASSED' if expected=='match' else 'HUMAN')
    def test_stable(self):self.compare([(390,70),(390,120)],'match')
    def test_missing(self):self.compare([(390,70),(390,120),(390,140)],'mismatch')
    def test_noise(self):self.compare([(390,70),(190,120)],'uncertain')
    def test_blank(self):self.compare([],'uncertain')
    def test_divider_and_frame(self):
        panel={'panels':[dict(id='A',origin=[0,0],size=[40,50])]}
        self.m.add_lwpolyline([(0,-20),(40,-20)],dxfattribs={'layer':'FRAME'})
        frame=self.m.add_lwpolyline([(0,0),(40,0),(40,-50),(0,-50)],close=True,dxfattribs={'layer':'FRAME'})
        self.assertFalse(self.check(panel))
        frame.closed=False
        self.assertIn('panel_frame',self.check(panel))
    def test_partial_diagonal(self):
        self.wire((0,0),(8,8))
        self.wire((10,10),(6,6))
        self.assertIn('partial_overlap',self.check())
