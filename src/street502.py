"""Named street network, screen coordinates. Each route terminates on symbol boundaries."""
import math,json,ezdxf
from collections import Counter
from ezdxf.enums import TextEntityAlignment as Align
from ezdxf import bbox
from preview498 import preview
def require(ok,msg):
    if not ok:raise ValueError(msg)
def xy(p):return p[0],-p[1]
def compile_street(job,response,out,actor):
    from ai498 import save,load,digest,intact
    s=load(response)
    require(s['input_sha256']==digest(job/'input.json'),'source')
    require(not intact(job)['constraints'],'street schema requires separate rules')
    require(s['paths'] and s['notes'] and set(s['marks'])<=set(s['paths']),'empty or unbound')
    require(set(s)<=set('schema input_sha256 nodes paths notes dist marks streets dashed leaders dots eyes issues'.split()),'unsupported street field')
    doc=ezdxf.new('R2010',units=0);m=doc.modelspace()
    doc.styles.add('CN',font='simhei.ttf')
    for k,c,w in [('ROAD',8,18),('ROUTE',4,30),('SYMBOL',7,25),('CUT',7,25),('NOTE',2,18),('DIST',3,15),('LEADER',7,18),('DASH',4,20),('JOINT',7,25)]:
        doc.layers.add(k,color=c,lineweight=w)
    def line(ps,k='SYMBOL',closed=False):
        require(len(ps)>1 and all(a!=b for a,b in zip(ps,ps[1:])),'bad stroke')
        m.add_lwpolyline(list(map(xy,ps)),close=closed,dxfattribs={'layer':k})
    def circle(p,r,k='SYMBOL'):
        m.add_circle(xy(p),r,dxfattribs={'layer':k})
    texts=[]
    def txt(t,x,y,h=10,a=0,k='NOTE'):
        require(t.strip() and not any(ch in t for ch in '?？□�') and h>0,'bad text')
        m.add_text(t,dxfattribs={'layer':k,'style':'CN','height':h,'width':.82,'rotation':a}).set_placement(xy((x,y)),align=Align.MIDDLE_CENTER)
        texts.append(t)
    def cross(x,y,r,k='SYMBOL'):
        for i in (-1,1):line([(x-r,y+i*r),(x+r,y-i*r)],k)
    def rect(x,y,w,h):
        corners=[(x-w,y-h),(x+w,y-h),(x+w,y+h),(x-w,y+h)]
        line(corners,closed=True)
        return corners
    nodes={};extent={};degrees=Counter();ends={};routes=[]
    for group,points in s['nodes'].items():
        for key,(x,y) in points.items():
            require(key not in nodes,'duplicate node')
            nodes[key]=(x,y);extent[key]=7
            if group in ('cross','man','circle','split','letterG'):
                circle((x,y),7)
                if group=='cross':cross(x,y,6)
                if group=='man':
                    line([(x-5,y+4),(x-1,y),(x,y-6)])
                    line([(x-1,y),(x+5,y+4)])
                if group=='split':line([(x-6,y-3),(x+6,y-3),(x-6,y+3),(x+6,y+3)])
                if group=='letterG':txt('G',x,y,8,0,'SYMBOL')
            elif group in ('hand','smallbox'):
                extent[key]=(7,7);rect(x,y,7,7)
                if group=='hand':txt('手',x,y,9,0,'SYMBOL')
                else:cross(x,y,5)
            elif group=='module':
                extent[key]=(16,23);rect(x,y,16,23);line([(x+16,y-11),(x-2,y-11),(x-2,y+11),(x+16,y+11)])
            elif group in ('cabN','cabS','cabE','cabW'):
                w,h=(14,7) if group[-1] in 'NS' else (7,14)
                extent[key]=(w,h);v=rect(x,y,w,h)
                line([v[0],v[2]]);line([v[1],v[3]])
                i='NESW'.index(group[-1]);m.add_solid([xy(v[i]),xy(v[(i+1)%4]),xy((x,y))],dxfattribs={'layer':'SYMBOL'})
            elif group=='pin':extent[key]=0
            else:raise ValueError('unknown node kind '+group)
    require(len(set(nodes.values()))==len(nodes),'coincident nodes')
    def trim(k,q):
        x,y=nodes[k];u,v=q[0]-x,q[1]-y;d=extent[k]
        require(u or v,'zero leg')
        t=1/max(abs(u)/d[0],abs(v)/d[1]) if isinstance(d,tuple) else d/math.hypot(u,v)
        require(t<1,'buried bend')
        return x+t*u,y+t*v
    edges=set()
    for name,path in s['paths'].items():
        require(len(path)>1 and path[0] in nodes and path[-1] in nodes,'terminal')
        marks=s['marks'].get(name,[None]*(len(path)-1))
        require(len(marks)==len(path)-1,'mark count '+name)
        ps=[nodes[p] if isinstance(p,str) else tuple(p) for p in path]
        start=0
        for j in range(1,len(path)):
            p,q=ps[j-1:j+1]
            edge=tuple(sorted([p,q]))
            require(edge not in edges and p!=q,'duplicate leg')
            edges.add(edge)
            t=marks[j-1]
            if t is not None:
                require(0<t<1,'mark position')
                cross(p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]),5,'CUT')
            if isinstance(path[j],str):
                a,b=path[start],path[j]
                pts=[trim(a,ps[start+1])]+ps[start+1:j]+[trim(b,ps[j-1])]
                if j==start+1:require(sum((v-u)*(y-x) for u,v,x,y in zip(*pts,p,q))>0,'overlapping symbols')
                line(pts,'ROUTE');routes.append(pts)
                degrees.update([a,b]);ends[str(len(routes))]=[name,a,b];start=j
    require(set(degrees)==set(nodes),'orphan node')
    for k in ('streets','leaders'):
        for ps in s.get(k,[]):line(ps,'ROAD' if k=='streets' else 'LEADER')
    for a,b in s.get('dashed',[]):
        n=max(1,round(math.dist(a,b)/10))
        for i in range(n):line([[x+(y-x)*t/n for x,y in zip(a,b)] for t in (i,i+.68)],'DASH')
    for p in s.get('eyes',[]):circle(p,3)
    for p in s.get('dots',[]):
        m.add_hatch(color=7,dxfattribs={'layer':'JOINT'}).paths.add_edge_path().add_arc(xy(p),3.7,0,360)
        circle(p,3.7,'JOINT')
    for row in s['notes']:txt(*row)
    for t,x,y,*angle in s.get('dist',[]):txt(t,x,y,9,angle[0] if angle else 0,'DIST')
    bounds=bbox.extents(m);m.dxf.extmin=bounds.extmin;m.dxf.extmax=bounds.extmax
    doc.set_modelspace_vport(height=max(bounds.size.y*1.15,bounds.size.x*.64),center=bounds.center.xy)
    dest=out/'candidate.dxf';doc.saveas(dest)
    read=ezdxf.readfile(dest);require(not read.audit().errors,'DXF errors')
    mm=read.modelspace();layers=dict(Counter(e.dxf.layer for e in mm))
    require([e.dxf.text for e in mm.query('TEXT')]==texts,'text loss')
    wires=mm.query('LWPOLYLINE[layer=="ROUTE"]')
    require(len(wires)==len(routes),'missing edges')
    for e,ps in zip(wires,routes):
        require(list(e.vertices())==list(map(xy,ps)),'route mismatch')
    require(layers.get('CUT',0)==2*sum(t is not None for ts in s['marks'].values() for t in ts),'mark loss')
    raw=dict(s,labels=texts,open={})
    for f in ['raw','normalized']:save(out/(f+'.json'),raw)
    save(out/'audit.json',dict(actor=actor,status='REVIEW_ONLY',issues=s['issues'],layers=layers,unconfirmed_ends=[],uncertain_labels=[],routecheck=dict(edges=ends,degrees=dict(degrees),nodes=len(nodes),readback=len(routes)),accuracy=None))
    preview(dest,out/'preview.png')
