"""Read-only checks for TraceCAD DXF, using screen coordinates (x,-y)."""
from collections import Counter
from pathlib import Path
import math, json, hashlib
import numpy as np
import ezdxf
from PIL import Image
from sections493 import measure

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def point(p):
    return (float(p[0]),-float(p[1]))

def rectangular(e):
    # Adapted from rect494.verify. Never snap or refit the input.
    q=np.asarray(e.get_points('xy'),float)
    if not e.closed or len(q)!=4 or e.has_arc:return False
    edges=np.roll(q,-1,axis=0)-q
    lengths=np.linalg.norm(edges,axis=1)
    if lengths.min()<1.e-7:return False
    unit=edges/lengths[:,None]
    return bool(np.abs((unit*np.roll(unit,1,axis=0)).sum(1)).max()<1.e-8
                and np.max(np.abs(unit+np.roll(unit,2,axis=0)))<1.e-8)

def route_parts(model):
    for e in model:
        if e.dxf.layer!='ROUTE':continue
        if e.dxftype()=='LINE':
            yield e.dxf.handle,point(e.dxf.start),point(e.dxf.end),0.
        elif e.dxftype()=='LWPOLYLINE':
            pts=list(e.get_points('xyb'))
            for a,b in zip(pts,pts[1:]+pts[:int(e.closed)]):
                yield e.dxf.handle,point(a),point(b),float(a[2])

def footprint(e):
    # Centered TEXT in the three native renderers. Width is an estimate.
    x,y=point(e.dxf.get('align_point',e.dxf.insert))
    angle=-math.radians(e.dxf.rotation)
    c,s=math.cos(angle),math.sin(angle)
    h=e.dxf.height
    w=sum(.60 if ord(a)<128 else 1 for a in e.dxf.text)*h*e.dxf.width
    axes=np.array([[c,s],[-s,c]])
    pts=np.array([x,y])+np.array([[-w,-h],[w,-h],[w,h],[-w,h]])@axes*.5
    return pts,axes

def intersects(a,b):
    for axis in np.vstack((a[1],b[1])):
        p,q=a[0]@axis,b[0]@axis
        if min(p.max(),q.max())-max(p.min(),q.min())<1.e-6:return False
    return True

def section(parts,spec,job,frames):
    # Two separate cuts because photo pixels and drawing units can differ.
    idx=spec['frame']
    if type(idx)!=int or not 0<=idx<len(frames):raise ValueError('frame index')
    f=frames[idx]
    name=f['file']
    if Path(name).name!=name:raise ValueError('unsafe image path')
    path=Path(job)/name
    if digest(path)!=f['sha256']:raise ValueError('photo changed')
    turn=spec.get('rotation',0)
    if turn not in (0,90,180,270):raise ValueError('rotation')
    with Image.open(path) as im:
        g=np.rot90(np.asarray(im.convert('L')),int(turn//90))
    axis,z,lo,hi=spec['photo']
    if axis not in ('h','v') or any(type(x)!=int for x in (z,lo,hi)):raise ValueError('photo cut')
    peaks=[measure(g,[axis,z+d,lo,hi,None]) for d in (-6,0,6)]
    counts=list(map(len,peaks))
    axis,z,lo,hi=spec['drawing']
    if axis not in ('h','v') or not all(math.isfinite(x) for x in (z,lo,hi)) or lo>=hi:raise ValueError('drawing cut')
    hits=[];ambiguous=False
    for uid,a,b,bulge in parts:
        (x,y),(u,v)=(a,b) if axis=='h' else (a[::-1],b[::-1])
        if bulge:
            # An arc near a sampling cut must not be counted as its chord.
            margin=math.dist(a,b)*abs(bulge)/2
            if min(x,u)-margin<=z<=max(x,u)+margin and min(y,v)-margin<=hi and max(y,v)+margin>=lo:ambiguous=True
            continue
        if min(x,u)<=z<=max(x,u):
            if x==u:
                if min(v,y)<=hi and max(v,y)>=lo:ambiguous=True
                continue
            at=y+(v-y)*(z-x)/(u-x)
            if lo<=at<=hi:
                if z in (x,u) or at in (lo,hi):ambiguous=True
                else:hits.append([uid,at])
    if len({h[0] for h in hits})!=len(hits) or len({h[1] for h in hits})!=len(hits):ambiguous=True
    state='uncertain' if ambiguous or len(set(counts))>1 or not max(counts) else ('match' if counts[1]==len(hits) else 'mismatch')
    return dict(status=state,spec=spec,photo_sha256=f['sha256'],peaks=peaks,counts=counts,drawing_count=len(hits),hits=hits)

def inspect(path,scene=None,job=None,cuts=None):
    model=ezdxf.readfile(path).modelspace()
    parts=list(route_parts(model));seen={};warnings=[];texts=[];boxes=[];straight=[];frames_found=Counter()
    def warn(kind,*ids,**info):
        warnings.append(dict(kind=kind,handles=list(ids),**info))
    for e in model:
        k=e.dxf.layer;uid=e.dxf.handle
        if k=='ROUTE' and e.dxftype() not in ('LINE','LWPOLYLINE'):warn('unsupported_route',uid)
        if (k=='BOX' or (k=='FRAME' and e.closed)) and e.dxftype()=='LWPOLYLINE':
            if not rectangular(e):warn('non_rectangle',uid)
            elif k=='BOX':boxes.append((uid,[point(p) for p in e.get_points('xy')]))
            else:frames_found[frozenset(point(p) for p in e.get_points('xy'))]+=1
        if e.dxftype()=='TEXT':
            if set('□?？�')&set(e.dxf.text):warn('unreadable',uid)
            if e.dxf.halign!=1 or e.dxf.valign!=2:continue
            region=footprint(e)
            if scene and 'canvas' in scene and ((region[0]<0).any() or (region[0]>scene['canvas']).any()):
                warn('text_bounds',uid,at=point(e.dxf.insert))
            for other,r in texts:
                if intersects(r,region):warn('text_overlap',other,uid,at=point(e.dxf.insert))
            texts.append((uid,region))
    for panel in (scene or {}).get('panels',[]):
        if panel.get('layout'):continue
        x,y=panel['origin'];w,h=panel['size']
        target=frozenset((round(x+i,6),round(y+j,6)) for i in (0,w) for j in (0,h))
        if frames_found[target]!=1:warn('panel_frame',panel=panel['id'])
    for uid,a,b,arc in parts:
        key=(a,b,arc) if a<=b else (b,a,-arc)
        if key in seen:warn('duplicate',seen[key],uid,at=a)
        seen[key]=uid
        length=math.dist(a,b)
        if length<1.e-7:warn('zero_leg',uid,at=a)
        elif not arc:
            if length<2:warn('short_leg',uid,at=a,length=length)
            for other,c,d in straight:
                if {a,b}=={c,d}:continue
                dx,dy=(b[0]-a[0])/length,(b[1]-a[1])/length
                if max(abs((p[0]-a[0])*dy-(p[1]-a[1])*dx) for p in (c,d))>1.e-7:continue
                s,t=sorted((p[0]-a[0])*dx+(p[1]-a[1])*dy for p in (c,d))
                if min(length,t)-max(0,s)>1.e-7:warn('partial_overlap',other,uid,at=a)
            straight.append((uid,a,b))
    wires=list(model.query('LWPOLYLINE[layer=="ROUTE"]'))
    ends=[(e.dxf.handle,point(p)) for e in wires if len(e)>1 for p in (e[0],e[-1])]
    def gap(p,q):
        distances=[]
        for a,b in zip(q,q[1:]+q[:1]):
            x,y=b[0]-a[0],b[1]-a[1]
            t=max(0,min(1,((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y)))
            distances.append(math.dist(p,(a[0]+t*x,a[1]+t*y)))
        return min(distances)
    for uid,p in ends:
        if boxes:
            d,box=min((gap(p,q),name) for name,q in boxes)
            if 1.e-7<d<=2:warn('near_box_gap',uid,box,at=p,distance=d)
    if scene and 'boxes' in scene:
        diagonals=Counter(tuple(sorted([point(e.dxf.start),point(e.dxf.end)])) for e in model.query('LINE[layer=="BOX_X"]'))
        for name,(x,y,w,h,_) in scene['boxes'].items():
            q=[(x,y),(x+w,y),(x+w,y+h),(x,y+h)]
            match=[uid for uid,c in boxes if set(c)==set(q)]
            if len(match)!=1:warn('box_geometry',box=name)
            if name not in scene.get('plain',[]):
                for i in (0,1):diagonals[tuple(sorted((q[i],q[i+2])))]-=1
            ports=[p for _,p in ends if gap(p,q)<1.e-7]
            if len(set(ports))!=len(ports) or len(ports)!=scene['contacts'][name]:
                warn('port_count',*match,box=name,actual=len(ports),expected=scene['contacts'][name])
        if any(diagonals.values()):warn('box_diagonal')
        if len(wires)!=len(scene['routes']):warn('wire_count')
        for e,(name,pathpts) in zip(wires,scene['routes'].items()):
            expected=[(p[0],-p[1],-p[2] if len(p)>2 else 0) for p in pathpts]
            if e.closed or len(e)!=len(expected) or not np.allclose(e.get_points('xyb'),expected,rtol=0,atol=1.e-8):
                warn('wire_geometry',e.dxf.handle,route=name)
    evidence={}
    if cuts:
        frames=json.loads((Path(job)/'input.json').read_text('utf8'))['frames']
        for name,spec in cuts.items():
            result=section(parts,spec,job,frames)
            evidence[name]=result
            if result['status']!='match':warn('section_'+result['status'],section=name)
    if not parts and not texts and not boxes and not frames_found:warn('unsupported_or_empty')
    return dict(dxf_sha256=digest(path),route_parts=len(parts),centered_text=len(texts),boxes=len(boxes),
                sections=evidence,photo_checked=bool(evidence),warnings=warnings,accuracy=None)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['inspect'])
    parser.add_argument('dxf',type=Path)
    parser.add_argument('--scene',type=Path)
    parser.add_argument('--job',type=Path)
    parser.add_argument('--cuts',type=Path)
    args=parser.parse_args()
    if args.cuts and not args.job:parser.error('--cuts requires --job')
    def read(p):return json.loads(p.read_text('utf-8-sig')) if p else None
    print(json.dumps(inspect(args.dxf,read(args.scene),args.job,read(args.cuts)),ensure_ascii=False,indent=2))
