import unittest
from ai498 import topology,snap_assigned
from sample import scene
class Cases(unittest.TestCase):
    def test_swap_labels(self):
        s=scene();r={'cable_exits':{'a':['x','12D','A','B'],'b':['y','48D','A','B']}}
        topology(s,s['routes'],r)
        s['labels']['x'][2],s['labels']['y'][2]=109,59
        with self.assertRaises(ValueError):topology(s,s['routes'],r)
    def test_snap(self):
        s=scene();r={'terminals':{'a:0':'A'}}
        p=s['routes']['a'][0];p[0]+=1
        self.assertFalse(snap_assigned(s,{}))
        self.assertTrue(snap_assigned(s,r));self.assertEqual(p,[60,70])
        p[0]+=6;self.assertFalse(snap_assigned(s,r))
