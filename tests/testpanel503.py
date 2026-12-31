from pathlib import Path
import unittest,tempfile
from PIL import Image
import ai498 as a
class Panels(unittest.TestCase):
 def setUp(self):
    d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
    self.root=Path(d.name);self.job=self.root/'job'
    Image.new('RGB',(200,200),'white').save(self.root/'s.png')
    a.prepare(self.root/'s.png',self.job)
    self.panel=dict(id='P',origin=[0,0],size=[500,900],caption='侧视图',textsize=20,features=[],dimensions=[['H',0,-45,[500]],['V',0,-45,[900]]],arrays=[dict(name='TEST',origins=[[10,10]],rows=3,pitch=120,features=[['C','PORT',30,30,8]],labels=[dict(at=[90,40],height=18,values=['A','B','*'])])])
 def build(self):
    a.save(self.root/'data.json',dict(schema='panel-1',input_sha256=a.digest(self.job/'input.json'),issues=[],panels=[self.panel]))
    a.compile_job(self.job,self.root/'data.json',self.root/'out')
    return a.load(self.root/'out/audit.json')
 def test_grid(self):
    x=self.build();self.assertEqual(x['dimensions'],[500,900]);self.assertEqual(x['layers']['STAR'],3);self.assertEqual(x['layers']['PORT'],3)
 def test_overrun(self):
    self.panel['dimensions'][0][3]=[500,5]
    with self.assertRaisesRegex(ValueError,'dimension bounds'):self.build()
 def test_short(self):
    self.panel['arrays'][0]['rows']=4
    with self.assertRaisesRegex(ValueError,'slot count'):self.build()
 def test_dup(self):
    self.panel['features']=[['R','FRAME',0,0,500,900]]
    with self.assertRaisesRegex(ValueError,'duplicate'):self.build()
 def test_internal(self):
    self.panel['dimensions']+=[['V',70,600,[201],300]]
    self.panel['features']=[['S','FITTING',40,10,30,20]]
    self.panel['tables']=[dict(start=[700,0],row=100,widths=[110,110],height=28,cells=[['数量','单位'],[2,'台']])]
    r=self.build()
    self.assertEqual(r['dimensions'][-1],201)
    self.assertEqual(r['layers']['TABLE'],10)
    self.assertEqual(r['layers']['FITTING'],1)
    self.assertGreater(a.ezdxf.readfile(self.root/'out/candidate.dxf').header['$EXTMAX'][0],900)
 def test_reject_bad_table(self):
    self.panel['tables']=[dict(start=[700,0],row=100,widths=[120,120],height=25,cells=[['A']])]
    with self.assertRaisesRegex(ValueError,'table row width'):self.build()

 def test_open_plan(self):
    self.panel.update(layout=True,xmap=[[0,0],[500,2500]],ymap=[[0,0],[900,4500]],features=[
        ['L','WALL',[[1,1],[1,100],[200,100]]],['T','NOTE','B',220,320,8,90],
        ['P','ROUTE',[[20,30],[350,30],[350,400]],2,'CHAIN_Y'],['F','NORTH',[[420,20],[430,30],[425,32]]]])
    result=self.build()
    self.assertEqual(result['dimensions'],[2500,4500])
    self.assertNotIn('FRAME',result['layers'])
    self.assertEqual(result['check52']['route_parts'],2)
 def test_bad_map(self):
    self.panel.update(layout=True,xmap=[[0,0],[1,-1]])
    with self.assertRaisesRegex(ValueError,'invalid scale'):self.build()
