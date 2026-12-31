"""V49.6 assisted sheet compiler. All drawing geometry is in the external guide."""
from pathlib import Path
import ezdxf.zoom
import hashlib,json,math,sys
import numpy as np,ezdxf
from scipy.signal import find_peaks
from ezdxf.enums import TextEntityAlignment as Align
from collections import Counter
def require(test,why):
    if not test: raise ValueError(why)
def paper(im):
    import cv2 as cv
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    bg=cv.morphologyEx(gray,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(27,27)))
    return cv.divide(gray,cv.GaussianBlur(bg,(0,0),4),scale=255)
def scans(folder,s):
    import cv2 as cv
    by_sha={hashlib.sha256(p.read_bytes()).hexdigest():p for p in Path(folder).iterdir() if p.suffix.lower() in ('.png','.webp','.jpg','.jpeg')}
    photos=[]
    for key,roi in s['frames']:
        p=by_sha[key];a=cv.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv.IMREAD_COLOR)
        x,y,w,h=roi
        require(0<=x<x+w<=a.shape[1] and 0<=y<y+h<=a.shape[0],'crop')
        photos.append(paper(a[y:y+h,x:x+w]))
    sift=cv.SIFT_create(5000);cv.setRNGSeed(42)
    pts,desc=sift.detectAndCompute(photos[0],None)
    for j,a in enumerate(photos[1:]):
        p,d=sift.detectAndCompute(a,None)
        matches=[m for m,n in cv.BFMatcher().knnMatch(d,desc,k=2) if m.distance<.78*n.distance]
        require(len(matches)>=4,'insufficient matches')
        H,mask=cv.findHomography(np.float32([p[m.queryIdx].pt for m in matches]),np.float32([pts[m.trainIdx].pt for m in matches]),cv.RANSAC,3)
        require(H is not None and mask.sum()>=6,'unregistered detail')
        print('detail',j+1,'inliers',mask.sum())
    return photos
def probe(im,region):
    x,y,w,h=region
    score=255.-im[y:y+h,x:x+w].mean(0)
    peaks=find_peaks(score,distance=9,prominence=12)[0]
    cut=max(45.,.45*max(score))
    return [(int(i+x),round(score[i]),bool(score[i]>=cut)) for i in peaks]
def ticks(im,x,y,h):
    # Ignore route spine, require ink extending to both sides.
    a=255.-im[y:y+h,x-15:x+16].astype(float)
    score=np.minimum(a[:,:10].mean(1),a[:,21:].mean(1))
    return (y+find_peaks(score,prominence=12,distance=7)[0]).tolist()
def xy(p):return float(p[0]),-float(p[1])
def compile_sheet(folder,guide,dst):
    s=json.loads(Path(guide).read_text(encoding='utf8'))
    require(not Path(dst).exists(),'choose a new destination')
    photos=scans(folder,s)
    for z in s['checks']:
        peaks=probe(photos[z['frame']],z['region'])
        print('scan (x,darkness,strong)',peaks)
        detected=sum(k for _,_,k in peaks)
        require(detected==z['observed'],'changed section, recheck correction')
        if detected!=z['keep']:require(z.get('authority')=='user','ambiguous correction')
    render_sheet(s,photos,dst)

def render_sheet(s,photos,dst):
    doc=ezdxf.new('R2010');doc.units=0
    m=doc.modelspace()
    for k,c in dict(ROUTE=4,BOX=7,BOX_X=7,FILL=7,PAIR=7,CUT=7,STAKE=7,NOTE=2,CABLE=3,RED=1,READ_CHECK=30,NORTH=7,JOINT=7,LEADER=7,TRIPLE=7,GRID=7,DASH=7,RED_INK=1,RING=7).items():doc.layers.add(k,color=c)
    doc.styles.new('CN',dxfattribs={'font':'simhei.ttf'}).set_extended_font_data('SimHei')
    def stroke(k,a,b):
        m.add_line(xy(a),xy(b),dxfattribs={'layer':k})
    def triangle(k,v):
        m.add_solid([xy(p)for p in v],dxfattribs={'layer':k})
    for key,(x,y,w,h,side) in s['boxes'].items():
        corners=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
        m.add_lwpolyline(list(map(xy,corners)),close=True,dxfattribs={'layer':'BOX'})
        if key in s.get('plain',[]):continue
        for i in (0,1):stroke('BOX_X',corners[i],corners[i+2])
        if side is not None:triangle('FILL',[corners[side],corners[(side+1)%4],[x+w/2,y+h/2]])
    for uid,path in s['routes'].items():
        pts=[(*xy(p),-p[2] if len(p)>2 else 0) for p in path]
        m.add_lwpolyline(pts,format='xyb',dxfattribs={'layer':'ROUTE'})
    for x,y,r in s['joints']:
        m.add_circle(xy((x,y)),r,dxfattribs={'layer':'JOINT'})
        m.add_hatch(color=7,dxfattribs={'layer':'JOINT'}).paths.add_polyline_path([xy([x+r*math.cos(t),y+r*math.sin(t)]) for t in np.arange(0,6.28,.14)],is_closed=True)
    for k,a,b in s['strokes']:
        if k=='RING':m.add_circle(xy(a),math.dist(a,b),dxfattribs={'layer':k})
        else:stroke(k,a,b)
    for kind,uid,i,t,size,*scan in s['marks']:
        route=s['routes'][uid]
        a,b=[np.array(v[:2],float) for v in route[i:i+2]]
        tangent=(b-a)/np.linalg.norm(b-a);normal=np.array([-tangent[1],tangent[0]])
        center=a+(b-a)*t
        if scan:
            j,x,y,h=scan[0];q=ticks(photos[j],x,y,h)
            print(uid,'transverse peaks',q)
            require(len(q)==2,'ambiguous tick pair')
        if kind=='pair':
            for side in (-1,1):
                p=center+side*.59*size*tangent;v=size*(normal+.32*tangent)
                stroke('PAIR',p-v,p+v)
        elif kind=='x':
            for sign in (-1,1):
                v=size*(normal+sign*tangent)
                stroke('CUT',center-v,center+v)
        elif kind=='bar':stroke('STAKE',center-size*normal,center+size*normal)
        else:raise ValueError(kind)
    if s.get('north'):
        x,y,r=s['north'][:3]
        m.add_circle(xy([x,y]),r,dxfattribs={'layer':'NORTH'})
        ang=math.radians(s['north'][3] if len(s['north'])>3 else 0)
        def at(u,v):
            return [x+r*(u*math.cos(ang)-v*math.sin(ang)),y+r*(u*math.sin(ang)+v*math.cos(ang))]
        tip=at(-1.8,0);base=at(.68,0)
        for sign in (-1,1):
            tail=at(1.28,sign*.76)
            stroke('NORTH',tip,tail);stroke('NORTH',tail,base)
        stroke('NORTH',tip,base)
        for a in (.14,.28,.42):stroke('NORTH',tip,at(.68+a*.73,a))
    for key,txt in s['texts'].items():
        x,y,height,k,angle=s['placement'][key]
        require(txt.strip() and not any(t in txt for t in '□?？�\n'),'bad text')
        e=m.add_text(txt,dxfattribs=dict(layer=k,style='CN',height=height,width=.82,rotation=angle))
        e.set_placement(xy([x,y]),align=Align.MIDDLE_CENTER)
    ezdxf.zoom.extents(m,factor=1.07)
    tmp=Path(dst).with_suffix('.tmp.dxf');doc.saveas(tmp)
    back=ezdxf.readfile(tmp);require(not back.audit().errors,'DXF audit')
    ents=back.modelspace()
    count=Counter(e.dxf.layer for e in ents)
    require([e.dxf.text for e in ents.query('TEXT')]==list(s['texts'].values()),'text mismatch')
    require(count['PAIR']==2*sum(v[0]=='pair' for v in s['marks']),'missing ticks')
    require(count['BOX_X']==2*(len(s['boxes'])-len(s.get('plain',[]))),'missing X')
    wires=list(ents.query('LWPOLYLINE[layer=="ROUTE"]'))
    require(len(wires)==len(s['routes']),'route count')
    for e,path in zip(wires,s['routes'].values()):
        require(np.allclose(e.get_points('xy'),list(map(xy,path))),'route readback')
    actual={uid:e.get_points('xy') for uid,e in zip(s['routes'],wires)}
    for u,i,v,j in s.get('joins',[]):require(actual[u][i]==actual[v][j],'gap '+u)
    for name,expected in s['contacts'].items():
        x,y,w,h,_=s['boxes'][name]
        ends=[(a,-b) for e in wires for a,b in (e.get_points('xy')[0],e.get_points('xy')[-1])]
        hits=[(a,b) for a,b in ends if ((a in (x,x+w) and y<=b<=y+h) or (b in (y,y+h) and x<=a<=x+w))]
        require(len(hits)==len(set(hits))==expected,'contact '+name)
        print(name,len(hits))
    for z in s['checks']:require(s['contacts'][z['box']]==z['keep'],'correction not applied')
    print(count);tmp.rename(dst)
if __name__=='__main__':compile_sheet(*sys.argv[1:])
