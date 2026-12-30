"""Local entry point. All paths relative to caller unless noted otherwise."""
from pathlib import Path
import sys,subprocess,unittest
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'src'
sys.path.insert(0,str(SRC))
def demo(folder):
    import ai498 as a,workflow501 as w
    from sample import scene
    from PIL import Image,ImageDraw
    folder.mkdir(parents=True,exist_ok=False)
    img=Image.new('RGB',(400,200),'white');d=ImageDraw.Draw(img)
    s=scene()
    for x,y,b,h,_ in s['boxes'].values():
        d.rectangle((x,y,x+b,y+h),outline='black')
        for i in [0,1]:d.line((x,y+h*i,x+b,y+h*(1-i)),fill='black')
    for p in s['routes'].values():d.line(list(map(tuple,p)),fill='black')
    for t,x,y,*_ in s['labels'].values():d.text((x,y),t,fill='black',anchor='mm')
    for x in [114,118]:d.line((x,65,x,75),fill='black')
    for i in [-5,5]:d.line((279,120-i,289,120+i),fill='black')
    img.save(folder/'sample.png');j=folder/'job';a.prepare(folder/'sample.png',j,ROOT/'examples/limits52.json')
    s['input_sha256']=a.digest(j/'input.json');p=folder/'response.json';a.save(p,s)
    result=w.start(j,folder/'case',p,'synthetic')
    if result!='WAIT_REVIEW':raise RuntimeError(result)
    report=a.load(folder/'case/1/result/audit.json')['check52']
    if report['warnings'] or report['sections']['middle']['status']!='match':
        raise RuntimeError(report)
    print(folder/'case/1/result/candidate.dxf')
def main():
    cmd,*args=sys.argv[1:] or ['help']
    if cmd=='test':
        suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
        return int(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
    if cmd=='demo':
        demo(Path(args[0] if args else 'work/demo'));return 0
    if cmd=='replay' and (ROOT/'private/replay.py').is_file():
        return subprocess.call([sys.executable,str(ROOT/'private/replay.py')],cwd=ROOT)
    for file,commands in [('check52','inspect'),('ai498','prepare build online'),('lean499','scan focus apply online-focus cost'),('workflow501','start review retry status')]:
        if cmd in commands.split():return subprocess.call([sys.executable,str(SRC/(file+'.py')),cmd,*args])
    print('tracecad.py demo [empty-new-folder] | test | inspect | prepare | scan | focus | apply | online-focus | start | review | retry | status | build | online | cost')
    return 0 if cmd in ('help','-h','--help') else 1
if __name__=='__main__':sys.exit(main())
