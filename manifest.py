"""Rebuild from the reviewed Git index, never by scanning local directories."""
from pathlib import Path
import hashlib,subprocess
root=Path(__file__).resolve().parent
if (root/'private').exists() or not (root/'.git').exists():raise SystemExit('Requires a separate GitHub checkout')
def git(*args):return subprocess.check_output(['git',*args],cwd=root)
rows=[]
for n in sorted(git('ls-files','-z').decode().strip(chr(0)).split(chr(0))):
    if n=='MANIFEST.sha256':continue
    if not n or n.startswith(('private/','work/','.env')) or (root/n).is_symlink():raise SystemExit('Check index')
    rows.append(hashlib.sha256(git('show',':'+n)).hexdigest()+'  '+n)
(root/'MANIFEST.sha256').write_bytes(('\n'.join(rows)+'\n').encode())
