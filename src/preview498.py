"""Render vector candidates to an offline review image. Output is never a source frame."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import ezdxf,math
from functools import lru_cache
def preview(src,dst):
    m=ezdxf.readfile(src).modelspace()
    layout=bool(m.query('LWPOLYLINE[layer=="WALL"]'))
    if m.query('DIMENSION'):
        from types import SimpleNamespace
        items=list(m)
        for dim in m.query('DIMENSION'):
            for e in dim.virtual_entities():
                if e.dxftype()=='MTEXT':
                    attrs=SimpleNamespace(text=e.plain_text(),height=e.dxf.char_height,insert=e.dxf.insert,rotation=e.get_rotation(),layer='DIM')
                    items.append(SimpleNamespace(dxftype=lambda:'TEXT',dxf=attrs))
                else:items.append(e)
        m=items
    coords=[]
    for e in m:
        if e.dxftype()=='TEXT':coords.append(e.dxf.insert)
        elif e.dxftype()=='LWPOLYLINE':coords.extend(e.vertices())
        elif e.dxftype()=='LINE':coords.extend([e.dxf.start,e.dxf.end])
    x,y=zip(*[(p[0],-p[1]) for p in coords]);dx=max(x)-min(x);dy=max(y)-min(y)
    pad=max(dx,dy)*.13+5;z=2600/(max(dx,dy)+2*pad)
    def pt(p):return (round((p[0]-min(x)+pad)*z),round((-p[1]-min(y)+pad)*z))
    im=Image.new('RGB',(round((dx+2*pad)*z),round((dy+2*pad)*z)),'#152330');draw=ImageDraw.Draw(im)
    fonts=['C:/Windows/Fonts/simhei.ttf','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/System/Library/Fonts/PingFang.ttc']
    font=next((p for p in fonts if Path(p).is_file()),None)
    if not font:return False
    @lru_cache(100)
    def get(n):return ImageFont.truetype(font,n)
    if layout:
        from ezdxf.render.linetypes import LineTypeRenderer
        m=sorted(m,key=lambda e:{'TRAY':-1,'ROUTE':2,'TICK':3}.get(e.dxf.layer,0))
    for e in m:
        color={'DIM':'#9ae7b8','CHECK':'#ffac51','CONTACT':'#53dedb','CARD':'#53dedb','PORT':'#9ae7b8','ROUTE':'#53dedb','RED':'#ff8484','RED_INK':'#ff8484','NOTE':'#ffe799','CABLE':'#91ec91','READ_CHECK':'#ffaa4d'}.get(e.dxf.layer,'#f6faff')
        if layout:color={'TRAY':'#717983','ROUTE':'#fff600','TICK':'#ffff00','DIM':'#e3e86d'}.get(e.dxf.layer,'#ebf1f4')
        k=e.dxftype()
        if k=='LINE':draw.line([pt(e.dxf.start),pt(e.dxf.end)],color,2)
        if k=='LWPOLYLINE':
            if layout:
                width=max(1,round(z*e.dxf.const_width))
                lt=e.dxf.linetype
                if lt=='BYLAYER':lt=e.doc.layers.get(e.dxf.layer).dxf.linetype
                if lt in ('CHAIN_Y','SHORT_DASH'):
                    pattern=e.doc.linetypes.get(lt).simplified_line_pattern()
                    for a,b in LineTypeRenderer(pattern).line_segments(e.vertices()):
                        draw.line([pt(a),pt(b)],color,width)
                    continue
                if not e.has_arc:
                    points=list(map(pt,e.vertices()))
                    draw.line(points+points[:int(e.closed)],color,width,joint='curve')
                    continue
            for l in e.virtual_entities():
                if l.dxftype()=='LINE':draw.line([pt(l.dxf.start),pt(l.dxf.end)],color,2)
                else:draw.line([pt(v) for v in l.flattening(.15)],color,2)
        if k=='SOLID':draw.polygon([pt(p) for p in e.wcs_vertices()],color)
        if k=='CIRCLE':
            a,b=pt(e.dxf.center);r=e.dxf.radius*z;draw.ellipse((a-r,b-r,a+r,b+r),fill=color if e.dxf.layer=='JOINT' else None,outline=color,width=2)
        if k=='TEXT':
            f=get(max(7,min(256,round(e.dxf.height*z*1.13))))
            text=e.dxf.text;l,t,r,b=f.getbbox(text);a,c=pt(e.dxf.insert)
            part=Image.new('RGBA',(max(1,r-l+4),max(1,b-t+4)));ImageDraw.Draw(part).text((2-l,2-t),text,font=f,fill=color)
            part=part.resize((max(1,round(part.width*.82)),part.height)).rotate(e.dxf.rotation,expand=True)
            im.paste(part,(a-part.width//2,c-part.height//2),part)
    if layout:
        im=im.crop((round(pad*z)-24,round(pad*z)-48,round((pad+dx)*z)+55,round((pad+dy)*z)+30))
    im.save(dst);return True
