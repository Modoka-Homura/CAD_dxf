"""Ordered section reconstruction. Guide supplies topology, never inferred from a hash."""
from scipy.signal import find_peaks
import ezdxf,math

def measure(g,cut):
    axis,c,lo,hi,n=cut
    a={'h':g,'v':g.T}[axis]
    if not (5<=c<=a.shape[1]-5 and 0<=lo<hi<=len(a)):raise ValueError('outside frame')
    s=(246.-a[lo:hi,c-5:c+5]).mean(1)
    return (find_peaks(s,prominence=32,height=44,distance=4)[0]+lo).tolist()

def build(g,f,devices,spec):
    if spec['frame']!=f or spec['scope']!='replace_all_routes':raise ValueError('guide mismatch')
    peaks={k:measure(g,a) for k,a in spec['cuts'].items()}
    for k,p in peaks.items():
        if len(p)!=spec['cuts'][k][-1]:raise ValueError(f'section {k}: {p}')
    ports={d['id']:sorted(d['ports'],key=lambda p:p[1]) for d in devices}
    out=[]
    for group in spec['groups']:
        for i in range(group['n']):
            pts=[]
            if 'start' in group:
                key,index=group['start']
                pts.append(ports[key][index+i])
            def resolve(q):
                if q=='Y':return pts[0][1]
                if isinstance(q,list):
                    name,start,step=q
                    j=start+i*step
                    if j<0:raise ValueError('section index')
                    return peaks[name][j]
                return q
            pts.extend([[resolve(x),resolve(y)] for x,y in group['via']])
            if not all(0<=x<f['w'] and 0<=y<f['h'] for x,y in pts):raise ValueError('route out of bounds')
            out.append(dict(id='LB%04d'%len(out),points=pts,src='derived',frame_id='F0',
                     status='unverified',sources=[group['id']],test='check ordered sections and terminal identity'))
    # Split only explicit endpoint-on-segment contacts. Pass-through crossings stay independent.
    for route in out:
        pts=route['points'];new=[pts[0]]
        for a,b in zip(pts,pts[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            contacts=set()
            for other in out:
                if other is route:continue
                for x,y in other['points'][::len(other['points'])-1]:
                    if abs((x-a[0])*dy-(y-a[1])*dx)<1e-7 and 0<(x-a[0])*dx+(y-a[1])*dy<dx*dx+dy*dy:
                        contacts.add((x,y))
            new.extend(list(q) for q in sorted(contacts,key=lambda q: math.dist(a,q)))
            new.append(b)
        route['points']=new
    for uid,x,y,r in spec.get('terminals',[]):
        connected=False
        for route in out:
            pts=route['points']
            for px,py in (pts[0],pts[-1]):
                if max(abs(px-x),abs(py-y))==r:connected=True
            for a,b in zip(pts,pts[1:]):
                low,high=0,1
                for p,q,center in zip(a,b,(x,y)):
                    if p==q:
                        if abs(p-center)>=r:low=2
                    else:
                        t,u=sorted(((center-r-p)/(q-p),(center+r-p)/(q-p)))
                        low,high=max(low,t),min(high,u)
                if low<high:raise ValueError('line enters terminal '+uid)
        if not connected:raise ValueError('unconnected terminal '+uid)
        devices.append(dict(id=uid,bbox=[x-r,y-r,x+r,y+r],corners=[[x-r,y-r],[x+r,y-r],[x+r,y+r],[x-r,y+r]],
           ports=[],cross=False,src='derived',frame_id='F0',status='unverified',test='confirm terminal on photo'))
    return out,peaks

def overlap(a,b,c,d,tol=2):
    x,y=b[0]-a[0],b[1]-a[1]
    l=math.hypot(x,y)
    if l<3:return False
    x/=l;y/=l
    def project(p):
        u,v=p[0]-a[0],p[1]-a[1]
        return u*x+v*y,v*x-u*y
    (s,h),(t,k)=sorted([project(c),project(d)])
    lo=max(0,s);hi=min(l,t)
    return hi-lo>=3 and abs(k-h)<=.10*(t-s) and max(abs(h+(k-h)*(v-s)/(t-s)) for v in (lo,hi))<=tol

def audit(lines,spec=None):
    cuts=(spec or {}).get('cuts',{})
    hits={k:[] for k in cuts};segments=[];pairs=[];cycles=0;parent={}
    def root(p):
        while p!=parent.setdefault(p,p):
            parent[p]=parent[parent[p]];p=parent[p]
        return p
    for uid,pts in lines.items():
        for a,b in zip(pts,pts[1:]):
            u,v=root(tuple(a)),root(tuple(b))
            if u==v:cycles+=1
            else:parent[u]=v
            for other,c,d in segments:
                if overlap(a,b,c,d):pairs.append([other,uid])
            segments.append((uid,a,b))
            for key,(axis,z,lo,hi,n) in cuts.items():
                (x,y),(s,t)=(a,b) if axis=='h' else (a[::-1],b[::-1])
                if min(x,s)<=z<max(x,s) and lo<=y+(t-y)*(z-x)/(s-x)<hi:hits[key].append(uid)
    errors=[k for k,h in hits.items() if len(set(h))!=cuts[k][-1] or len(h)!=len(set(h))]
    common={}
    for k,l,n in (spec or {}).get('pairs',[]):
        value=len(set(hits[k])&set(hits[l]))
        common[k+'-'+l]=value
        if value!=n:errors.append(k+'-'+l)
    if pairs:errors.append('near_overlap')
    return dict(routes=len(lines),counts={k:len(h) for k,h in hits.items()},continuous=common,
                explicit_vertex_cycles=cycles,engineering_circuits=None,overlaps=pairs,errors=errors,hits=hits)

def read_routes(file,h,spec=None):
    lines={}
    for e in ezdxf.readfile(file).modelspace().query('LWPOLYLINE[layer=="ROUTE"]'):
        p=[(float(x),h-float(y)) for x,y in e.get_points('xy')]
        lines[e.dxf.handle]=p+p[:int(e.closed)]
    return audit(lines,spec)
