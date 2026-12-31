"""Synthetic two-port test, no project data."""
def scene():
    return dict(canvas=[400,200],boxes={'A':[20,40,40,110,None],'B':[340,40,40,110,None]},
        contacts={'A':2,'B':2},routes={'a':[[60,70],[340,70]],'b':[[60,120],[340,120]]},
        labels={'T001':['N',200,25,11,'NOTE',0],'x':['12D',200,59,9,'CABLE',0],'y':['48D',200,109,9,'CABLE',0]},
        marks=[['pair','a',0,.2,5],['x','b',0,.8,5]],plain=[],strokes=[],north=None,joints=[],joins=[],open={},issues=[])
