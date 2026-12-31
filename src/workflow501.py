"""V50.1 offline case runner. No eval, shell or imports from submitted files."""
from pathlib import Path
from ai498 import compile_job, intact, digest, load, save, unique
import json, shutil, argparse, zipfile, csv, copy, contextlib

def need(ok,msg):
    if not ok: raise ValueError(msg)

def delta(a,b,p=()):
    if type(a)==type(b)==dict:
        for k in sorted(a.keys()|b.keys()):
            if k not in a or k not in b:
                yield dict(path=p+(k,),op='add' if k in b else 'remove',value=b.get(k,a.get(k)))
            else: yield from delta(a[k],b[k],p+(k,))
    elif type(a)==type(b)==list and len(a)==len(b):
        for i,(x,y) in enumerate(zip(a,b)):yield from delta(x,y,p+(i,))
    elif a!=b or type(a)!=type(b):yield dict(path=p,old=a,new=b)

def patch(scene,ops):
    need(type(ops)==list and 1<=len(ops)<=100,'1..100 edits')
    scene=copy.deepcopy(scene)
    for op in ops:
        path=op['path']
        need(type(path)==list and path and path[0]!='input_sha256','path')
        obj=scene
        for i,k in enumerate(path):
            need((type(obj)==list and type(k)==int and 0<=k<len(obj)) or
                 (type(obj)==dict and type(k)==str and k in obj),'missing target')
            if i==len(path)-1:
                need(not list(delta(obj[k],op['old'])),'old value mismatch')
                obj[k]=op['new']
            else:obj=obj[k]
    return scene

@contextlib.contextmanager
def guard(c):
    f=c/'.lock'
    f.touch(exist_ok=False)
    try:yield
    finally:f.unlink()

def seal(d):
    return {p.relative_to(d).as_posix():digest(p) for p in d.rglob('*') if p.is_file()}

def history(c):
    state=load(c/'case.json')
    need(seal(c/'source')==state['source'],'source changed')
    for i,row in enumerate(state['runs'],1):
        need(seal(c/str(i))==row['files'],'attempt changed '+str(i))
    return state

def commit(c,s):
    save(c/'state.tmp',s)
    (c/'state.tmp').replace(c/'case.json')
    with (c/'Claude.tsv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter='\t')
        w.writerow(['run','src','result','evidence','next'])
        for i,r in enumerate(s['runs'],1):
            note=r.get('review',{}).get('evidence',r.get('error',''))
            w.writerow([i,s['src'],r['status'],' '+str(note)[:180],str(i)+'/report.json'])
    save(c/'backlog.json',[dict(run=i,category=r['category'],evidence=r.get('review',{}).get('evidence',r.get('error')),merge=False)
        for i,r in enumerate(s['runs'],1) if r.get('category')])
    return s['runs'][-1]['status']

def start(job,c,response,src='external_declared'):
    m=intact(job)
    c.mkdir(parents=True)
    with guard(c):
        d=c/'source';d.mkdir()
        for name in ['input.json','request.txt']+[a['file'] for a in m['frames']]:
            shutil.copyfile(job/name,d/name)
        intact(d)
        for v in m.get('views',[]):
            name=v['file']
            need(Path(name).name==name and name.endswith('.png') and digest(job/name)==v['sha256'],'bad view')
            shutil.copyfile(job/name,d/name)
        with zipfile.ZipFile(d/'request.zip','w',8) as z:
            for p in d.iterdir():
                if p.name!='request.zip':z.write(p,p.name)
        if (job/'api_usage.json').is_file() and (job/'api_response.json').is_file() and digest(response)==digest(job/'api_response.json'):
            shutil.copyfile(job/'api_usage.json',d/'api_usage.json')
        s=dict(version='50.1',src=src,source=seal(d),runs=[],accuracy=None,usage=None)
        return run(c,s,response)

def retry(c,response,script=None):
    with guard(c):
        s=history(c);prev=s['runs'][-1]
        need(len(s['runs'])==1 and prev['status']=='RETRY','retry locked')
        if script:need(prev['category'] in ('program','unsupported','compile'),'auxiliary not justified')
        return run(c,s,response,script)

def run(c,s,response,script=None):
    need(response.is_file() and (not script or script.is_file()),'missing submission')
    n=1+len(s['runs']);prev=c/str(n-1)
    d=c/str(n);out=d/'result';d.mkdir()
    shutil.copyfile(response,d/'received.txt')
    r=dict(received=digest(d/'received.txt'),aux=False,usage=None)
    if (c/'source/api_usage.json').exists() and n==1:
        r['usage']=load(c/'source/api_usage.json')
    if script:
        shutil.copyfile(script,d/'auxiliary.py.disabled')
        r.update(aux=True,aux_sha=digest(d/'auxiliary.py.disabled'))
    stage='response'
    try:
        body=(d/'received.txt').read_text('utf-8-sig').strip()
        r['unwrap']=body.startswith('```json\n') and body.endswith('\n```')
        if r['unwrap']:body=body[8:-4]
        data=json.loads(body,object_pairs_hook=unique)
        need(type(data)==dict,'JSON object required')
        if n>1:
            need(data['parent']==s['runs'][0]['received'],'stale retry')
            need(type(data['reason'])==str and data['reason'].strip(),'reason required')
            r['reason']=data['reason']
            need(('edits' in data)!=('scene' in data),'scene xor edits')
            data=data['scene'] if 'scene' in data else patch(load(prev/'scene.json'),data['edits'])
        need(data['input_sha256']==s['source']['input.json'],'source hash mismatch')
        save(d/'scene.json',data)
        if n>1 and (prev/'scene.json').exists():
            changes=list(delta(load(prev/'scene.json'),data))
            save(d/'delta.json',changes)
            need(changes,'unchanged retry')
        stage='compile'
        compile_job(c/'source',d/'scene.json',out,actor=s['src'] if n==1 else 'repair')
        a=load(out/'audit.json');raw=load(out/'raw.json');norm=load(out/'normalized.json')
        need((a['layers'].get('ROUTE',0)>0 or (norm.get('schema')=='panel-1' and a.get('frames') and a.get('dimensions'))) and norm['labels'],'missing routes or text')
        r.update(candidate=digest(out/'candidate.dxf'),status='WAIT_REVIEW',
            normalization=list(delta(raw,norm)),issues=a['issues'],labels_to_check=a['uncertain_labels'],
            open_end_reason={k:dict(out='out_of_frame',cut='cut',unknown='no_evidence')[v] for k,v in norm['open'].items()},
            warnings=a['check52']['warnings'],unknown=a['unconfirmed_ends'],layers=a['layers'],routecheck=a['routecheck'])
        if n>1 and (prev/'result/normalized.json').exists():
            save(d/'drawing_delta.json',list(delta(load(prev/'result/normalized.json'),norm)))
        save(d/'review_template.json',dict(parent=r['candidate'],verdict='',category='',evidence=''))
        with zipfile.ZipFile(d/'visual.zip','w',8) as z:
            for v in (intact(c/'source').get('views') or intact(c/'source')['frames']):
                z.write(c/'source'/v['file'],v['file'])
            for name in ('preview.png','normalized.json','audit.json'):
                z.write(out/name,name)
            z.write(d/'review_template.json','review_template.json')
            z.writestr('instructions.txt','先看 F0 或 overview 原图和细节，再对照预览。核端点与出口顺序、跳线与接续、双划叉号、文字。逐项看 audit.json 的 check52，未解决的警告转人工。只回模板 JSON。verdict 填 pass/fail/uncertain，evidence 写具体图号和依据。fail 的 category 填 route/text/mark/program/unsupported/source。无法判断请填 uncertain。')
    except Exception as e:
        for p in list(out.glob('*.dxf'))+[d/'visual.zip',d/'review_template.json',out/'recheck.zip']:
            if p.exists():p.unlink()
        r.pop('candidate',None)
        r.update(status='RETRY' if n==1 else 'HUMAN',category=stage,error=type(e).__name__+' '+str(e))
    if r['status']=='RETRY':ticket(d,r)
    save(d/'report.json',r)
    s['runs'].append(dict(r,files=seal(d)))
    return commit(c,s)

def ticket(d,r):
    save(d/'retry_template.json',dict(parent=r['received'],reason='',scene={}))
    with zipfile.ZipFile(d/'repair.zip','w',8) as z:
        for name in ['received.txt','scene.json','retry_template.json','review.json','result/preview.png','result/audit.json']:
            if (d/name).exists():z.write(d/name,name)
        z.writestr('failure.json',json.dumps(r,ensure_ascii=False))
        z.writestr('instructions.txt','沿用原图和原 input_sha256。只修失败处，返回模板并说明 reason。优先将 scene 替换为 edits 数组，每项含 path 数组、old 和 new。无有效场景时提交完整 scene。')

def review(c,answer):
    with guard(c):
        s=history(c);r=s['runs'][-1];d=c/str(len(s['runs']))
        need(r['status']=='WAIT_REVIEW','review locked')
        v=load(answer)
        need(v['parent']==r['candidate'],'wrong DXF')
        need(type(v['evidence'])==str and v['evidence'].strip(),'evidence required')
        need(v['verdict'] in ('pass','fail','uncertain'),'verdict')
        r['review']=v;r['status']='HUMAN'
        if v['verdict']=='fail':
            need(v['category'] in ('route','text','mark','program','unsupported','source'),'category')
            r['category']=v['category']
            if len(s['runs'])==1 and v['category']!='source':r['status']='RETRY'
        elif v['verdict']=='pass' and not (r['issues'] or r['unknown'] or r['labels_to_check'] or r.get('warnings')):
            r['status']='REVIEW_PASSED'
        save(d/'review.json',v)
        if r['status']=='RETRY':ticket(d,{k:x for k,x in r.items() if k!='files'})
        r['files']=seal(d)
        return commit(c,s)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['start','retry','review','status'])
    p.add_argument('case',type=Path);p.add_argument('response',type=Path,nargs='?')
    p.add_argument('--job',type=Path);p.add_argument('--archive',type=Path)
    a=p.parse_args()
    if a.action!='status':need(a.response and a.response.is_file(),'response required')
    if a.action=='start':
        need(a.job and not a.archive,'start needs --job, no script')
        result=start(a.job,a.case,a.response)
    elif a.action=='retry':result=retry(a.case,a.response,a.archive)
    elif a.action=='review':result=review(a.case,a.response)
    else:result=history(a.case)['runs'][-1]['status']
    print(result)
    raise SystemExit({'RETRY':2,'HUMAN':3}.get(result,0))
