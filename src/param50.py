"""Deterministic expansion of a declarative scene. No code in input is executed."""
import math
from copy import deepcopy
from collections import defaultdict

def require(ok,msg):
    if not ok: raise ValueError(msg)

def number(x):
    return type(x) in (int,float) and math.isfinite(x)

def seq(a,n):
    if type(a)==list:
        require(len(a)==n,'vector length mismatch')
        return a
    return [a]*n

def ids(obj):
    names=obj['ids']
    if isinstance(names,dict):
        n=names['count'];require(type(n)==int and 0<n<=1000,'count')
        names=[names['prefix']+str(names.get('start',1)+i).zfill(names.get('pad',0)) for i in range(n)]
    require(type(names)==list and 0<len(names)<=1000 and len(set(names))==len(names),'bad ids')
    return names

def put(dst,k,v):
    require(k not in dst,'duplicate ID '+str(k)); dst[k]=v

def cable(n,code='GYTA'):
    require(type(n)==int and 0<n<=9999 and isinstance(code,str) and code.isascii() and code.isalnum(),'bad cable specification')
    return f'{code}-{n}D'

def bundle(s,b):
    names=ids(b);n=len(names)
    if 'device' in b:
        x,y,w,h,_=s['boxes'][b['device']]
        side=b['side'];require(side in ['R','L','T','B'],'side')
        limit=h if side in 'RL' else w
        pitch=b.get('pitch',limit/(n+1));off=b.get('offset',(limit-(n-1)*pitch)/2)
        require(number(pitch) and pitch!=0 and number(off),'pitch')
        starts=[]
        for i in range(n):
            t=off+pitch*i;require(0<t<limit,'port outside edge')
            starts.append({'R':[x+w,y+t],'L':[x,y+t],'T':[x+t,y],'B':[x+t,y+h]}[side])
        direction=side
    else:
        a=b['start'];d=b['step'];starts=[[a[j]+i*d[j] for j in range(2)] for i in range(n)]
        direction=b['direction']
    require(direction in ('R','L','T','B'),'direction')
    j=0 if direction in 'RL' else 1
    runs=b['runs'] if 'runs' in b else [b['length']+i*b.get('increment',0) for i in range(n)]
    require(len(runs)==n and all(number(z) and z>0 for z in runs),'run length')
    tails=b.get('tails',[[] for _ in names]);require(len(tails)==n,'tails')
    turns=seq(b.get('to'),n)
    for i,k in enumerate(names):
        a=starts[i];p=a.copy();p[j]+=runs[i]*(1 if direction in 'RB' else -1)
        path=[a,p]
        if turns[i] is not None:
            q=p.copy();q[1-j]=turns[i];path.append(q)
        for v in tails[i]:
            require(len(v) in (2,3),'tail point')
            path.append([path[-1][d] if v[d] is None else v[d] for d in range(2)]+v[2:])
        put(s['routes'],k,path)

def labels(s,b):
    keys=ids(b);n=len(keys);x,y=b['start'];dx,dy=b['step']
    items=seq(b['cores'] if 'cores' in b else b['text'],n)
    for i,(k,v) in enumerate(zip(keys,items)):
        t=cable(v,b.get('code','GYTA')) if 'cores' in b else v
        put(s['labels'],k,[t,x+i*dx,y+i*dy,b['height'],b.get('layer','CABLE' if 'cores' in b else 'NOTE'),b.get('angle',0)])

def table(s,t):
    x,y=t['start'];w=t['widths'];h=t['row'];rows=t['cells'];size=t['height']
    require(w and rows and all(number(v) and v>0 for v in w) and 0<size<h,'table dimensions')
    xs=[x]
    for d in w:xs.append(xs[-1]+d)
    for q in xs:s['strokes'].append(['GRID',[q,y],[q,y+h*len(rows)]])
    for j in range(len(rows)+1):s['strokes'].append(['GRID',[x,y+h*j],[xs[-1],y+h*j]])
    for i,row in enumerate(rows):
        require(len(row)==len(w),'table columns')
        for j,v in enumerate(row):
            if v is None or v=='':continue
            text,layer=v if isinstance(v,list) else (str(v),t.get('layer','NOTE'))
            require(sum(0.65 if c.isascii() else 1.1 for c in text)*size<=w[j],'table text too wide')
            put(s['labels'],f"{t['id']}_{i}_{j}",[text,xs[j]+w[j]/2,y+(i+.5)*h,size,layer,0])

def mark_rows(s,b):
    keys=ids(b)
    for k,i in zip(keys,seq(b['segment'],len(keys))):
        path=s['routes'][k];require(type(i)==int and 0<=i<len(path)-1,'marker segment')
        a,c=path[i:i+2];require(len(a)==2,'mark on arc')
        dx,dy=c[0]-a[0],c[1]-a[1];length=math.hypot(dx,dy)
        require(length>0,'zero segment')
        if 'axis' in b:
            j={'x':0,'y':1}[b['axis']];require(c[j]!=a[j],'marker axis')
            ts=[(z-a[j])/(c[j]-a[j]) for z in b['at']]
        elif 'dist' in b:
            ts=[v/length if v>=0 else 1+v/length for v in b['dist']]
        else:ts=b['at']
        require(ts and all(0<=t<=1 for t in ts),'marker outside segment')
        for t in ts:
            size=b['size'];kind=b['kind']
            if kind!='triple':s['marks'].append([kind,k,i,t,size]);continue
            gap=b.get('gap',size*2/3);side=b.get('side',1)
            require(size>0 and side in (-1,1) and 0<gap<=min(t,1-t)*length,'triple outside segment')
            for d in (-gap,0,gap):
                p=[a[0]+dx*(t+d/length),a[1]+dy*(t+d/length)]
                s['strokes'].append(['TRIPLE',p,[p[0]-side*dy*size/length,p[1]+side*dx*size/length]])

def bridges(s,groups):
    # Only selected segments, with pre-expansion indices. Never turn an explicit junction into an arc.
    paths=s['routes'];pending=defaultdict(list);crossings=set()
    for g in groups:
        keys=ids(g);r=g['radius'];side=g.get('side',1)
        require(number(r) and r>0 and side in (-1,1),'bridge dimensions')
        for k,i in zip(keys,seq(g['segment'],len(keys))):
            require(type(i)==int and 0<=i<len(paths[k])-1,'bridge segment')
            a,b=paths[k][i:i+2];j=0 if a[1]==b[1] else 1
            require(len(a)==2 and a[1-j]==b[1-j] and a[j]!=b[j],'bridge needs straight axis')
            spots=[]
            if 'over' in g:
                require('at' not in g and g['over'],'choose over or at')
                for name in g['over']:
                    require(k!=name,'self bridge')
                    for c,d in zip(paths[name],paths[name][1:]):
                        if len(c)==2 and c[j]==d[j] and min(c[1-j],d[1-j])<a[1-j]<max(c[1-j],d[1-j]) and min(a[j],b[j])<c[j]<max(a[j],b[j]):spots.append(c[j])
            else:spots=g['at']
            require(spots and len(spots)==g.get('count',len(spots)),'crossing count '+k)
            for v in spots:
                p=a[:2];p[j]=v;pos=tuple(p)
                require(pos not in crossings and not any(p==q[:2] for q in s['joints']),'duplicate bridge or joint')
                require(not any(paths[u][n][:2]==p for u,n,v,m in s['joins']),'bridge on connection')
                if 'at' in g:
                    require(any(name!=k and len(c)==2 and c[j]==d[j]==v and min(c[1-j],d[1-j])<=a[1-j]<=max(c[1-j],d[1-j]) for name,path in paths.items() for c,d in zip(path,path[1:])),'no perpendicular crossing '+k)
                crossings.add(pos)
                require(min(a[j],b[j])+r<v<max(a[j],b[j])-r,'bridge at end')
                sign=1 if b[j]>a[j] else -1
                p[j]=v-sign*r;q=p.copy();q[j]=v+sign*r
                pending[k,i].append((abs(v-a[j]),r,p+[side*sign],q))
    index={};pieces={}
    for k,path in paths.items():
        result=[]
        for i,a in enumerate(path[:-1]):
            index[k,i]=len(result);result.append(a);dist=0;pieces[k,i]=[]
            for center,r,p,q in sorted(pending.get((k,i),[])):
                require(center-r>dist,'overlapping arches')
                pieces[k,i].append((dist,center-r,len(result)-1))
                result.extend([p,q]);dist=center+r
            pieces[k,i].append((dist,math.dist(a[:2],path[i+1][:2]),len(result)-1))
        index[k,len(path)-1]=index[k,-1]=len(result);result.append(path[-1]);paths[k]=result
    for row in s['marks']:
        _,k,i,t,_=row
        if (k,i) not in pending:
            row[2]=index[k,i];continue
        parts=pieces[k,i];v=t*parts[-1][1]
        hit=next(((n,(v-l)/(h-l)) for l,h,n in parts if l<=v<=h),None)
        require(hit is not None,'mark inside arch');row[2:4]=hit
    for a in s['joins']:a[1]=index[a[0],a[1]];a[3]=index[a[2],a[3]]
    return len(crossings)

def expand(scene):
    s=deepcopy(scene);ops=s.pop('ops',{})
    require(set(ops)<=set('bundles labels tables marks bridges dashed red rings'.split()),'unknown operations')
    keys={'bundles':'ids device side pitch offset start step direction length increment runs to tails',
          'labels':'ids cores text code start step height layer angle','tables':'start widths row cells height id layer',
          'marks':'ids segment kind dist at axis size gap side','bridges':'ids segment over count radius side at'}
    for key,allowed in keys.items():
        for g in ops.get(key,[]):
            require(not set(g)-set(allowed.split()),'unknown '+key+' option')
            if key=='marks':require(('dist' in g)!=('at' in g) and not ('dist' in g and 'axis' in g),'marker position')
            if key=='labels':require(('cores' in g)!=('text' in g),'label source')
            if key=='bundles':
                require(('runs' in g)!=('length' in g) and not ('runs' in g and 'increment' in g),'bundle lengths')
                require(not (set(g)&({'start','step','direction'} if 'device' in g else {'side','pitch','offset'})),'ambiguous port')
    for key,f in [('bundles',bundle),('labels',labels),('tables',table),('marks',mark_rows)]:
        for item in ops.get(key,[]):f(s,item)
    for a,b,n in ops.get('dashed',[]):
        require(type(n)==int and 0<n<=2000 and a!=b,'dash count')
        def point(t):return [a[i]+t*(b[i]-a[i])/n for i in (0,1)]
        for i in range(n):s['strokes'].append(['DASH',point(i),point(i+.65)])
    for a,b in ops.get('red',[]):s['strokes'].append(['RED_INK',a,b])
    for x,y,r in ops.get('rings',[]):
        require(number(r) and r>0,'ring radius')
        s['strokes'].append(['RING',[x,y],[x+r,y]])
    count=bridges(s,ops['bridges']) if ops.get('bridges') else 0
    return s,dict(groups={k:len(v) for k,v in ops.items()},arches=count)
