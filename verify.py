"""Check package files against the supplied inventory. No third-party dependencies."""
from pathlib import Path
import sys,hashlib,subprocess
root=Path(__file__).resolve().parent
expected={}
for line in (root/'MANIFEST.sha256').read_text('utf8').splitlines():
    value,name=line.split('  ',1)
    if '..' in Path(name).parts or Path(name).is_absolute():sys.exit('unsafe manifest')
    expected[name]=value
bad=[]
for name,value in expected.items():
    p=root/name
    if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=value:bad.append(name)
if '--git' in sys.argv:
    if (root/'private').exists():sys.exit('Private archive detected')
    files=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode('utf8').split(chr(0))[:-1]
    bad.extend(sorted(set(files) ^ (set(expected)|{'MANIFEST.sha256'})))
if bad:sys.exit('Check files: '+repr(bad))
print('OK',len(expected),'files')
