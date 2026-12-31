"""AI-FIRST. External multimodal response -> deterministic drawing + review history."""
from pathlib import Path
from collections import Counter,defaultdict
from copy import deepcopy
import sys,json,hashlib,zipfile,math,os,base64,urllib.request,argparse
import numpy as np,ezdxf,io
from PIL import Image
from param50 import expand
from detail496 import require as check,render_sheet
import sections493

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def unique(items):
    d=dict(items);check(len(d)==len(items),'duplicate JSON keys');return d
def load(p):return json.loads(Path(p).read_text('utf-8-sig'),object_pairs_hook=unique)
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=1,allow_nan=False),'utf8')
def prepare(src,job,limits=None):
    src=Path(src)
    files=([src] if src.is_file() else sorted((p for p in src.iterdir() if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp')),key=lambda p:(not p.name.startswith('00_main'),p.name)))
    check(0<len(files)<=25,'1..25 photos')
    job.mkdir(parents=True,exist_ok=False);frames=[]
    for i,p in enumerate(files):
        im=Image.open(p);im.load()
        check(im is not None,'bad photo')
        name=f'F{i}'+p.suffix.lower();(job/name).write_bytes(p.read_bytes())
        frames.append(dict(file=name,sha256=digest(job/name),w=im.width,h=im.height,origin='top_left',unit='px',rounding='none'))
    constraint=load(limits) if limits else {}
    check(set(constraint)<=set(['ports','inventory','terminals','instructions','sections','cable_exits','photo_sections']),'unknown local rule')
    save(job/'input.json',dict(version='50',frames=frames,constraints=constraint))
    key=digest(job/'input.json')
    prompt=Path(__file__).with_name('PROMPT498.txt').read_text('utf8')+'\ninput_sha256='+key+'\n'+(job/'input.json').read_text('utf8')
    (job/'request.txt').write_text(prompt,'utf8')
    with zipfile.ZipFile(job/'request.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in ['request.txt','input.json']+[r['file'] for r in frames]:z.write(job/f,f)
    print('WAITING_AI',job/'request.zip')
def intact(job):
    m=load(job/'input.json')
    for i,f in enumerate(m['frames']):
        check(Path(f['file']).stem=='F'+str(i) and Path(f['file']).name==f['file'] and digest(job/f['file'])==f['sha256'],'source changed')
    return m
def api(job,call=urllib.request.urlopen,focus=False):
    m={} if focus else intact(job)
    files=m.get('frames')
    if focus or 'views' in m:
        meta=load(job/'outbound.json')
        files=[load(job/'scope.json')['view']] if focus else m['views']
        check(meta['files']==files and meta['request']==digest(job/'request.txt'),'outbound mismatch')
        for f in files:
            check(Path(f['file']).name==f['file'] and digest(job/f['file'])==f['sha256'],'changed view')
    dst=job/'api_response.json'
    check(not dst.exists() and not (job/'api_usage.json').exists(),'existing response/usage')
    parts=[dict(type='text',text=(job/'request.txt').read_text('utf8'))]
    for f in files:
        im=Image.open(job/f['file']).convert('RGB');buf=io.BytesIO();im.save(buf,format='PNG')
        data=base64.b64encode(buf.getvalue()).decode()
        parts.extend([dict(type='text',text=f['file']),dict(type='image_url',image_url=dict(url='data:image/png;base64,'+data,detail='high'))])
    body=dict(model=os.environ['CAD49_MODEL'],messages=[dict(role='user',content=parts)],response_format=dict(type='json_object'))
    req=urllib.request.Request('https://api.openai.com/v1/chat/completions',data=json.dumps(body).encode(),headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY'],'Content-Type':'application/json'})
    with call(req,timeout=300) as r:resp=json.load(r)
    save(job/'api_usage.json',dict(model=resp.get('model'),usage=resp.get('usage')))
    dst.write_text(resp['choices'][0]['message']['content'],'utf8')
    return dst

def finite(x):return type(x) in (int,float) and math.isfinite(x)
def validate(s,rules):
    fields='input_sha256 canvas routes boxes contacts labels strokes joints joins marks north plain open issues'
    check(set(s)-{'out_evidence'}==set(fields.split()),'wrong scene keys')
    w,h=s['canvas'];check(all(finite(z) and 1<z<100000 for z in (w,h)),'canvas')
    def pt(p):
        check(len(p)==2 and all(map(finite,p)) and 0<=p[0]<=w and 0<=p[1]<=h,'invalid point '+str(p))
    check(s['routes'] and s['labels'],'no routes or no text')
    check(isinstance(s['issues'],list) and all(type(t)==str for t in s['issues']),'issue list')
    for k in ('boxes','routes','labels'):
        check(all(isinstance(x,str) and x and ':' not in x for x in s[k]),'ID')
    check(set(s['plain'])<=set(s['boxes']) and len(s['plain'])==len(set(s['plain'])),'plain')
    check(set(s['contacts'])==set(s['boxes']),'ports missing')
    for name,(x,y,a,b,f) in s['boxes'].items():
        pt([x,y]);pt([x+a,y+b]);check(min(a,b)>0 and f in (None,0,1,2,3),'box')
    for key,path in s['routes'].items():
        check(len(path)>=2,'short route')
        for p in path:
            pt(p[:2]);check(len(p)==2 or len(p)==3 and finite(p[2]) and abs(p[2])<=1,'bulge')
        for a,b in zip(path,path[1:]):
            dx,dy=abs(b[0]-a[0]),abs(b[1]-a[1])
            check(max(dx,dy)>0,'zero length')
            check(min(dx,dy)==0 or min(dx,dy)/max(dx,dy)>=.12,'near-axis drift '+key)
    for k,(text,x,y,size,layer,angle) in s['labels'].items():
        pt([x,y]);check(finite(angle) and finite(size) and 0<size<=h/3,'text size')
        check(layer in ('NOTE','CABLE','READ_CHECK','RED'),'label layer')
        check(type(text)==str and 0<len(text.strip())<=240 and all(c.isprintable() and c not in '□?？�' for c in text),'unreadable label '+k)
    for kind,a,b in s['strokes']:
        check(kind in ('STAKE','LEADER','JOINT','CUT','PAIR','TRIPLE','GRID','DASH','RED_INK','RING') and a!=b,'stroke');pt(a);pt(b)
        if kind=='RING':
            r=math.dist(a,b);pt([a[0]-r,a[1]-r]);pt([a[0]+r,a[1]+r])
    for x,y,r in s['joints']:pt([x,y]);check(finite(r) and r>0,'joint')
    if s['north']:
        pt(s['north'][:2]);check(len(s['north']) in (3,4) and all(map(finite,s['north'])) and s['north'][2]>0,'north')
    check(len(set(map(tuple,s['marks'])))==len(s['marks']),'duplicate mark')
    for kind,uid,i,t,size in s['marks']:
        check(kind in ('pair','bar','x') and uid in s['routes'] and type(i)==int and 0<=i<len(s['routes'][uid])-1 and finite(t) and 0<=t<=1 and finite(size) and size>0,'mark owner')
    inv=dict(routes=len(s['routes']),boxes=len(s['boxes']),labels=len(s['labels']),**Counter(x[0] for x in s['marks']))
    for k,v in rules.get('inventory',{}).items():check(inv.get(k,0)==v,'inventory '+k)
    for name,n in rules.get('ports',{}).items():check(s['contacts'][name]==n,'local port constraint '+name)
    return inv

def topology(s,paths,rules):
    ports=defaultdict(list);ends={};links=defaultdict(list)
    for u,i,v,j in s['joins']:
        check(u!=v and paths[u][i][:2]==paths[v][j][:2],'disconnected join '+u)
        for a,b,c in ((u,i,v),(v,j,u)):
            if b in (0,-1,len(paths[a])-1):links[a+(':1' if b else ':0')].append(c)
    for uid,path in paths.items():
        for n,p in enumerate([path[0],path[-1]]):
            x,y=p[:2];k=uid+':'+str(n);hits=[]
            for name,(l,t,w,h,_) in s['boxes'].items():
                if ((x in (l,l+w) and t<=y<=t+h) or (y in (t,t+h) and l<=x<=l+w)):
                    hits.append(name);ports[name].append((x,y))
            check(len(hits)<=1,'ambiguous device')
            if hits:ends[k]=hits[0]
            elif k in links:ends[k]='join:'+','.join(sorted(links[k]))
            elif any([x,y]==j[:2] for j in s['joints']):ends[k]='joint'
            elif any(a==[x,y] and any(b==j[:2] for j in s['joints']) for kind,a,b in s['strokes'] if kind=='JOINT'):ends[k]='joint'
            else:
                check(s['open'].get(k) in ('cut','out','unknown'),'unexplained endpoint '+k)
                ends[k]=s['open'][k]
    check(set(s['open'])=={k for k,v in ends.items() if v in ('cut','out','unknown')},'extra open endpoint')
    for k,n in s['contacts'].items():check(len(set(ports[k]))==len(ports[k])==n,'port mismatch '+k)
    for k,name in rules.get('terminals',{}).items():check(ends[k]==name,'endpoint changed '+k)
    # Bind the printed cable label to its actual run and BOTH endpoint roles.
    for uid,rule in rules.get('cable_exits',{}).items():
        label,name,src,dst=rule
        check([ends[uid+':0'],ends[uid+':1']]==[src,dst],'cable exit '+uid)
        text,x,y,h,layer,angle=s['labels'][label]
        check(text==name and layer=='CABLE' and angle%180==0,'cable label '+uid)
        nearby=[]
        for k,path in paths.items():
            for a,b in zip(path,path[1:]):
                if a[1]==b[1] and min(a[0],b[0])<x<max(a[0],b[0]) and 0<a[1]-y<=2*h:
                    nearby.append((a[1]-y,k))
        check(len(nearby)==1 and nearby[0][1]==uid,'ambiguous cable run '+uid)
    return ends

def snap_assigned(s,rules):
    """Only move explicitly named device endpoints along the final axial segment."""
    changes=[]
    busy={(u,i%len(s['routes'][u])) for row in s['joins'] for u,i in (row[:2],row[2:])}
    for endpoint,target in rules.get('terminals',{}).items():
        if target not in s['boxes']:continue
        u,j=endpoint.rsplit(':',1);path=s['routes'][u];i=0 if j=='0' else len(path)-1
        if (u,i) in busy or len(path)<2 or len(path[max(i-1,0)])>2:continue
        p,q=path[i],path[1 if i==0 else -2]
        x,y,w,h,_=s['boxes'][target]
        for d,a,b,lo,hi in ((0,x,x+w,y,y+h),(1,y,y+h,x,x+w)):
            if not (lo<p[1-d]<hi and p[1-d]==q[1-d]):continue
            wall=a if q[d]<a else b if q[d]>b else None
            if wall is None or not 0<abs(wall-p[d])<=min(2,.08*min(w,h)):continue
            if any(v[:2]==p[:2] for name,r in s['routes'].items() if name!=u for v in r):continue
            changes.append([endpoint,target,d,p[d],wall]);p[d]=wall
    return changes

def straighten(s):
    # Work only in the proposed drawing. Never move ports, endpoints, joins or measured anchors.
    edits=[]
    locked={(u,i%len(s['routes'][u])) for row in s['joins'] for u,i in (row[:2],row[2:])}
    for u,p in s['routes'].items():
        for dim in (0,1):
            start=0
            while start<len(p)-1:
                end=start
                while end+1<len(p):
                    a,b=p[end:end+2]
                    if len(a)>2 or abs(a[dim]-b[dim])>min(3,.045*abs(a[1-dim]-b[1-dim])):break
                    end+=1
                if end>start:
                    keys=list(range(start,end+1))
                    anchors={p[i][dim] for i in keys if i in (0,len(p)-1) or (u,i) in locked}
                    vals=[p[i][dim] for i in keys]
                    if len(anchors)<=1 and 0<max(vals)-min(vals)<=3:
                        target=next(iter(anchors)) if anchors else round(sum(vals)/len(vals),4)
                        for i in keys:
                            if p[i][dim]!=target:
                                edits.append([u,i,dim,p[i][dim],target]);p[i][dim]=target
                start=max(start+1,end)
    return edits

def clashes(s):
    rects={};conflicts=[]
    for k,(text,x,y,size,_,angle) in s['labels'].items():
        w=sum(.6 if ord(c)<128 else 1 for c in text)*size*.82
        c,d=abs(math.cos(math.radians(angle))),abs(math.sin(math.radians(angle)))
        a,b=(w*c+size*d)/2,(w*d+size*c)/2
        for j,(l,t,r,v) in rects.items():
            if max(l,x-a)<min(r,x+a) and max(t,y-b)<min(v,y+b):conflicts.append([j,k])
        rects[k]=x-a,y-b,x+a,y+b
    return conflicts

def review_pack(job,out):
    with zipfile.ZipFile(out/'recheck.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(job/'request.zip','request.zip')
        for name in ['raw.json','audit.json','preview.png','delta.json','normalized.json','param.json','submitted.json']:
            if (out/name).exists():z.write(out/name,name)
        z.writestr('review.txt','解压 request.zip。先看原始图，再逐线检查两端、文字及双划和叉号。预览是候选，不能充当原件。核对 audit.json、修复 raw.json 并按 request.txt 返回完整 JSON，保留 input_sha256。存疑保留在 issues。')

def compile_job(job,response,out,previous=None,actor='external_ai'):
    from check52 import inspect
    _generate(job,response,out,previous,actor)
    try:
        report=load(out/'audit.json')
        extra=inspect(out/'candidate.dxf',load(out/'normalized.json'),job,load(job/'input.json')['constraints'].get('photo_sections'))
        report['check52']=extra
        report['dxf_sha256']=extra['dxf_sha256']
        save(out/'audit.json',report)
        if 'schema' not in load(out/'normalized.json'):review_pack(job,out)
    except Exception as exc:
        (out/'candidate.dxf').unlink(missing_ok=True)
        (out/'recheck.zip').unlink(missing_ok=True)
        save(out/'audit.json',dict(status='BLOCKED',error='check52 '+str(exc)))
        raise

def _generate(job,response,out,previous,actor):
    check(not out.exists(),'choose fresh output')
    out.mkdir(parents=True)
    try:
        m=intact(job);rules=m['constraints']
        if load(response).get("schema")=="panel-1":
            from panel503 import compile_panels
            return compile_panels(job,response,out,actor)
        if load(response).get("schema")=="street-1":
            from street502 import compile_street
            return compile_street(job,response,out,actor)
        (out/'raw.json').write_bytes(response.read_bytes());s=load(out/'raw.json')
        check(s['input_sha256']==digest(job/'input.json'),'wrong source')
        v50='ops' in s or 'out_evidence' in s or m['version']=='50'
        summary={}
        if 'ops' in s:
            (out/'param.json').write_bytes(response.read_bytes())
            s,summary=expand(s)
            save(out/'raw.json',s)
        if v50:
            evidence=s.get('out_evidence',{})
            check(type(evidence)==dict and all(s['open'].get(k)=='out' for k in evidence),'invalid exit evidence')
            for k,state in list(s['open'].items()):
                if state=='out':
                    reason=evidence.get(k)
                    if not isinstance(reason,str) or not reason.strip():
                        s['open'][k]='unknown';evidence.pop(k,None)
                        s['issues'].append('未给出图外依据 '+k)
            if not (out/'param.json').exists() and s!=load(response):
                (out/'submitted.json').write_bytes(response.read_bytes())
            save(out/'raw.json',s)
        original=deepcopy(s)
        snaps=snap_assigned(s,rules)
        edits=straighten(s)
        save(out/'normalized.json',s)
        report=dict(port_snaps=snaps,axis_edits=edits,status='REVIEW_ONLY',input=s['input_sha256'],response=digest(out/'raw.json'),actor=actor,
            accuracy=None,engineering_circuits=None,issues=s['issues'],inventory=validate(s,rules))
        report['expansion']=summary
        report['legacy_open_policy']=not v50
        report['unconfirmed_ends']=[k for k,v in s['open'].items() if v=='unknown' or (not v50 and v=='out')]
        report['text_box_conflicts']=clashes(s)
        check(not report['text_box_conflicts'],'text overlap '+str(report['text_box_conflicts']))
        report['ends']=topology(s,s['routes'],rules)
        report['uncertain_labels']=[k for k,v in s['labels'].items() if v[4]=='READ_CHECK']
        report['open']=s['open']
        paths={k:[p[:2] for p in v] for k,v in s['routes'].items()}
        spec=rules.get('sections')
        report['routecheck']=sections493.audit(paths,spec)
        check(not report['routecheck']['errors'],'route check '+str(report['routecheck']['errors']))
        if previous:
            old=load(previous/'raw.json')
            check(old['input_sha256']==s['input_sha256'],'unrelated history')
            changes={}
            for k,v in original.items():
                if k not in old:changes[k]=[None,v];continue
                if old[k]==v:continue
                if isinstance(v,dict):
                    changes[k]={i:[old[k].get(i),v.get(i)] for i in sorted(set(old[k])|set(v)) if old[k].get(i)!=v.get(i)}
                else:changes[k]=[old[k],v]
            save(out/'delta.json',dict(parent=digest(previous/'raw.json'),actor=actor,changes=changes))
        data=dict(s,checks=[],texts={k:v[0] for k,v in s['labels'].items()},placement={k:v[1:] for k,v in s['labels'].items()})
        stage=out/'stage.dxf';render_sheet(data,[],stage)
        model=ezdxf.readfile(stage).modelspace()
        lines={key:[[float(x),-float(y)] for x,y in e.get_points('xy')] for key,e in zip(paths,model.query('LWPOLYLINE[layer=="ROUTE"]'))}
        check(lines==paths and topology(s,lines,rules)==report['ends'],'endpoint readback')
        check(len(model.query('TEXT'))==len(s['labels']),'text count mismatch')
        for e,(txt,x,y,height,k,angle) in zip(model.query('TEXT'),s['labels'].values()):
            check(e.dxf.text==txt and e.dxf.layer==k and np.allclose([*tuple(e.dxf.insert)[:2],e.dxf.rotation,e.dxf.height],[x,-y,angle,height]),'text placement')
        layers=Counter(e.dxf.layer for e in model)
        for k,typ,n in [('CUT','x',2),('PAIR','pair',2),('STAKE','bar',1)]:
            check(layers[k]==n*report['inventory'].get(typ,0)+sum(q[0]==k for q in s['strokes']),'mark export '+k)
        for layer in ('GRID','DASH','RED_INK','RING','TRIPLE'):
            check(layers[layer]==sum(row[0]==layer for row in s['strokes']),'export count '+layer)
        for row,e in zip([q for q in s['strokes'] if q[0]=='RING'],model.query('CIRCLE[layer=="RING"]')):
            check(np.allclose([e.dxf.center.x,-e.dxf.center.y,e.dxf.radius],[*row[1],math.dist(*row[1:])]),'ring geometry')
        report.update(layers=dict(layers),dxf_sha256=digest(stage))
        from preview498 import preview
        report['preview']=preview(stage,out/'preview.png')
        save(out/'audit.json',report)
        stage.rename(out/'candidate.dxf')
        print('REVIEW_ONLY',out/'candidate.dxf')
    except Exception as exc:
        for f in out.glob('*.dxf'):f.unlink()
        save(out/'audit.json',dict(status='BLOCKED',error=str(exc)))
        if (out/'raw.json').exists():review_pack(job,out)
        raise

def main(argv=None):
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    z=sub.add_parser('prepare');z.add_argument('source',type=Path);z.add_argument('job',type=Path);z.add_argument('--limits',type=Path)
    for k in ['build','online']:
        z=sub.add_parser(k);z.add_argument('job',type=Path)
        if k=='build':z.add_argument('response',type=Path)
        z.add_argument('out',type=Path);z.add_argument('--previous',type=Path)
        if k=='build':z.add_argument('--actor',choices=['external_ai','human_edit','guided_migration'],default='external_ai')
    a=p.parse_args(argv)
    if a.cmd=='prepare':prepare(a.source,a.job,a.limits)
    elif a.cmd=='online':
        check(not a.out.exists(),'fresh output');compile_job(a.job,api(a.job),a.out,a.previous,'api')
    else:compile_job(a.job,a.response,a.out,a.previous,a.actor)
if __name__=='__main__':main()
