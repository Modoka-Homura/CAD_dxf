"""Parametric equipment elevations. Local units mm, x right y down."""
import math
from collections import Counter
import ezdxf
from ezdxf.enums import TextEntityAlignment as Align

def need(ok,msg):
    if not ok: raise ValueError(msg)

def compile_panels(job,response,out,actor):
    from ai498 import digest,load,save,intact
    from preview498 import preview
    s=load(response)
    need(s['input_sha256']==digest(job/'input.json') and not intact(job)['constraints'],'panel input or constraints')
    need(s['panels'] and set(s)=={'panels','issues','schema','input_sha256'},'panel keys')
    doc=ezdxf.new('R2010',units=4)
    m=doc.modelspace()
    doc.styles.add('CN',font='simhei.ttf')
    layers={'FRAME':(7,40),'CARD':(4,25),'LINK':(4,20),'TERMINAL':(7,20),'PORT':(3,18),
            'CONTACT':(4,18),'PANEL':(7,25),'FITTING':(3,25),'LEADER':(7,18),'NOTE':(2,20),
            'CHECK':(30,20),'DIM':(3,18),'TITLE':(7,35),'STAR':(2,35)}
    layers.update(TABLE=(7,20),AC=(4,25),DC=(7,50),USER_CABLE=(9,13),GROUND=(3,20))
    for k,(color,width) in layers.items():doc.layers.add(k,color=color,lineweight=width)
    layers.update(TICK=(2,13),WALL=(7,18),TRAY=(8,13),RACK=(7,15),HIDDEN=(7,13),NORTH=(7,18),ROUTE=(2,30),SUPPORT=(7,18))
    doc.linetypes.add('SHORT_DASH',pattern=[170,115,-55])
    doc.linetypes.add('CHAIN_Y',pattern=[1000,545,-227.5,0,-227.5])
    for k in ('TICK','WALL','TRAY','RACK','HIDDEN','NORTH','ROUTE','SUPPORT'):
        c,width=layers[k]
        doc.layers.add(k,color=c,lineweight=width,linetype='SHORT_DASH' if k=='HIDDEN' else 'Continuous')
    def calibration(pairs):
        if not pairs:return lambda x:x
        need(len(pairs)>=2 and all(a<c and b<d for (a,b),(c,d) in zip(pairs,pairs[1:])),'invalid scale')
        def transform(value):
            for (a,b),(c,d) in zip(pairs,pairs[1:]):
                if value<=c:break
            return b+(value-a)*(d-b)/(c-a)
        return transform
    labels=[];rotations=[];wiredata=[];checks=[];dims=[];frames={};counts={};unique=set()
    def point(x,y):
        need(math.isfinite(x) and math.isfinite(y),'non finite')
        return round(ox+fx(x),6),round(-oy-fy(y),6)
    def line(k,pts,closed=False,width=0,lt='BYLAYER'):
        ps=[point(x,y) for x,y in pts]
        need(len(ps)>1,'empty stroke')
        for a,b in zip(ps,ps[1:]+ps[:int(closed)]):
            key=tuple(sorted((a,b)))
            need(a!=b and key not in unique,'duplicate or zero segment '+str(key))
            unique.add(key)
        need(width>=0 and lt in ('BYLAYER','CHAIN_Y','SHORT_DASH'),'stroke')
        e=m.add_lwpolyline(ps,close=closed,dxfattribs={'layer':k})
        if width:e.dxf.const_width=width*scale
        if lt!='BYLAYER':e.dxf.linetype=lt;e.dxf.flags|=128
        if k=='ROUTE':wiredata.append((ps,e.dxf.const_width,e.dxf.linetype))
    def label(k,t,x,y,h,angle=0):
        if not t:return
        need(h>0 and isinstance(t,str) and t.isprintable() and (not set(t)&set('□?？�') or (k=='CHECK' and t=='???' and panel.get('literal_unknown') is True)),'invalid text')
        if t=='*':
            for j in range(3):
                a=math.pi*(.5+j/3);dx=.68*h*math.cos(a);dy=.68*h*math.sin(a)
                line('STAR',[(x-dx,y-dy),(x+dx,y+dy)])
            return
        labels.append(t);rotations.append(angle%360)
        if k=='CHECK':checks.append(t)
        m.add_text(t,dxfattribs={'style':'CN','height':h*scale,'rotation':angle%360,'layer':k,'width':.76 if t.isascii() else .88}).set_placement(point(x,y),align=Align.MIDDLE_CENTER)
    def draw(features,u=0,v=0):
        for op,k,*p in features:
            need(k in layers,'layer')
            if op=='L':line(k,[(u+x,v+y) for x,y in p[0]])
            elif op=='P':
                pts,w,lt=p
                line(k,[(u+x,v+y) for x,y in pts],False,w,lt)
            elif op=='F':
                need(len(p[0])==3,'triangle')
                m.add_solid([point(u+x,v+y) for x,y in p[0]],dxfattribs={'layer':k})
            elif op=='S':
                x,y,w,h=p;x+=u;y+=v;need(min(w,h)>0,'fill bounds')
                m.add_solid([point(x,y),point(x+w,y),point(x,y+h),point(x+w,y+h)],dxfattribs={'layer':k})
            elif op=='R':
                x,y,w,h=p;x+=u;y+=v;need(min(w,h)>0,'rect')
                line(k,[(x,y),(x+w,y),(x+w,y+h),(x,y+h)],True)
            elif op in ('C','D'):
                x,y,r=p;r*=scale;need(r>0,'port')
                c=point(x+u,y+v)
                m.add_circle(c,r,dxfattribs={'layer':k})
                if op=='D':m.add_hatch(color=layers[k][0],dxfattribs={'layer':k}).paths.add_edge_path().add_arc(c,r,0,360)
            elif op=='T':
                t,x,y,h,*angle=p;label(k,t,x+u,y+v,h,*angle)
            else:raise ValueError('unknown primitive')
    for panel in s['panels']:
        name=panel['id'];ox,oy=panel['origin'];W,H=panel['size'];h=panel['textsize']
        need(name not in frames and min(W,H,h)>0,'invalid panel')
        layout=panel.get('layout',False)
        fx=calibration(panel.get('xmap'));fy=calibration(panel.get('ymap'))
        scale=(fx(W)-fx(0))/W
        need(scale>0 and (layout or not ('xmap' in panel or 'ymap' in panel)),'layout calibration')
        frames[name]=[point(0,0),point(W,H)]
        draw(([] if layout else [['R','FRAME',0,0,W,H]])+panel['features'])
        for a in panel['arrays']:
            n=a['rows'];cols=a.get('columns',1);origins=a['origins']
            need(n>=1 and cols>=1 and 0<len(origins)*n*cols<=5000,'array limits')
            tag=name+'/'+a['name'];need(tag not in counts,'array id')
            counts[tag]=len(origins)*n*cols
            for col,(x,y) in enumerate(origins):
                for j in range(cols):
                    for i in range(n):
                        u=x+j*a.get('step',0);v=y+i*a['pitch']
                        draw(a.get('features',[]),u,v)
                        for l in a.get('labels',[]):
                            values=l['values'] if 'values' in l else l['values_by_column'][col*cols+j]
                            need(len(values)==n,'slot count')
                            dx,dy=l['at'];label(l.get('layer','NOTE'),values[i],u+dx,v+dy,l['height'])
        for ti,t in enumerate(panel.get('tables',[])):
            x,y=t['start'];widths=t['widths'];cells=t['cells'];rh=t['row'];ht=t['height']
            need(cells and widths and min(widths)>0 and rh>ht>0,'table bounds')
            need(all(len(row)==len(widths) for row in cells),'table row width')
            for i in range(len(cells)+1):
                line('TABLE',[(x,y+i*rh),(x+sum(widths),y+i*rh)])
            for j in range(len(widths)+int(not t.get('open_right',False))):
                a=x+sum(widths[:j]);line('TABLE',[(a,y),(a,y+len(cells)*rh)])
            for i,row in enumerate(cells):
                for j,val in enumerate(row):
                    if val is None or val=='': continue
                    text=str(val)
                    w=ht*.88*sum(.62 if ord(c)<128 else 1 for c in text)
                    need(w<widths[j],'text wider than cell '+text)
                    dx=(.38*ht+w/2 if i and j in t.get('left',[]) else widths[j]/2)
                    label('TABLE',text,x+sum(widths[:j])+dx,y+(i+.5)*rh,ht)
            counts[name+'/table'+str(ti)]=len(cells)*len(widths)
        if not layout:label('TITLE',panel['caption'],W/2,H+2.2*h,h)
        for dy in (() if layout else (3.05,3.35)):line('TITLE',[(W/2-3.5*h,H+dy*h),(W/2+3.5*h,H+dy*h)])
        style=doc.dimstyles.new('PANEL_'+name)
        style.dxf.dimtxsty='CN';style.dxf.dimtxt=h*.8;style.dxf.dimdec=2
        style.dxf.dimzin=8;style.dxf.dimtad=1;style.dxf.dimgap=h*.18
        style.dxf.dimexe=h*.45;style.dxf.dimexo=h*.12;style.dxf.dimtsz=h*.17
        if layout:
            style.dxf.dimtxt=h*scale
            style.dxf.dimexe=h*.5*scale;style.dxf.dimexo=h*.15*scale
            style.dxf.dimtsz=h*.35*scale;style.dxf.dimgap=h*.25*scale
            style.dxf.dimclrd=2;style.dxf.dimclre=3;style.dxf.dimclrt=7
        for row in panel['dimensions']:
            need(len(row) in (4,5),'dimension row')
            axis,start,offset,chain=row[:4];ref=row[4] if len(row)==5 else 0
            need(0<=ref<=(H if axis=='H' else W),'dimension reference')
            need(axis in ('H','V') and start>=0 and min(chain)>0 and start+sum(chain)<=(W if axis=='H' else H)+1e-6,'dimension bounds')
            for length in chain:
                if axis=='H':p,q,b=point(start,ref),point(start+length,ref),point(start,offset)
                else:p,q,b=point(ref,start+length),point(ref,start),point(offset,start)
                d=m.add_linear_dim(base=b,p1=p,p2=q,angle=90 if axis=='V' else 0,dimstyle=style.dxf.name,dxfattribs={'layer':'DIM'})
                d.render();dims.append(round(math.dist(p,q),6) if layout else length);start+=length
    need(labels and dims,'empty drawing')
    pts=[p for pp in frames.values() for p in pp]
    from ezdxf import bbox
    b=bbox.extents(m)
    pts.extend([(b.extmin.x,b.extmin.y),(b.extmax.x,b.extmax.y)])
    left=min(x for x,y in pts);right=max(x for x,y in pts);top=max(y for x,y in pts);bottom=min(y for x,y in pts)
    margin=max(p['textsize'] for p in s['panels'])*5
    m.dxf.extmin=(left-margin,bottom-margin,0);m.dxf.extmax=(right+margin,top+margin,0)
    doc.set_modelspace_vport(height=max(top-bottom,(right-left)*.74)+2*margin,center=((left+right)/2,(top+bottom)/2))
    if wiredata:
        m.set_redraw_order({e.dxf.handle:'0' for e in m if e.dxf.layer in ('ROUTE','TICK')})
    path=out/'candidate.dxf';doc.saveas(path)
    reload=ezdxf.readfile(path);need(not reload.audit().errors,'DXF audit')
    content=reload.modelspace();inventory=Counter(e.dxf.layer for e in content)
    need(inventory==Counter(e.dxf.layer for e in m),'entity loss')
    need([e.dxf.text for e in content.query('TEXT')]==labels,'text loss')
    measured=[round(e.get_measurement(),6) for e in content.query('DIMENSION')]
    need(measured==dims,'measurement mismatch')
    need([e.dxf.rotation for e in content.query('TEXT')]==rotations,'text rotation')
    wires=[([tuple(p) for p in e.get_points('xy')],e.dxf.const_width,e.dxf.linetype) for e in content.query('LWPOLYLINE[layer=="ROUTE"]')]
    need(wires==wiredata,'route style or geometry')
    for f in ('raw','normalized'):save(out/(f+'.json'),dict(s,labels=labels,open={}))
    save(out/'audit.json',dict(actor=actor,status='REVIEW_ONLY',issues=s['issues'],layers=dict(inventory),uncertain_labels=checks,unconfirmed_ends=[],routecheck={'applicable':False},frames=frames,arrays=counts,dimensions=measured,accuracy=None))
    preview(path,out/'preview.png')
