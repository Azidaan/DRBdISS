"""Remove extra final blank lines in publication-only journal snippets."""
from common import *
import subprocess
def git(*args,**kw):return subprocess.check_output(['git',*args],cwd=ROOT,**kw)
p=read(OUT/'prepared.json');actual=set(filter(None,git('diff','--cached','--name-only','-z').decode().split('\0')))
assert actual==set(p['files']) and git('rev-parse','HEAD').decode().strip()==p['base_head']
rows=[]
for leaf in ['registration_entry.md','result_entry.md']:
    path=OUT/leaf;raw=path.read_bytes().rstrip()+b'\n';path.write_bytes(raw)
    name=path.relative_to(ROOT).as_posix();p['files'][name]['sha256']=sha(path)
    oid=git('hash-object','-w','--stdin',input=raw.replace(b'\r\n',b'\n')).decode().strip()
    rows.append(('100644 '+oid+'\t'+name+'\0').encode())
git('update-index','-z','--index-info',input=b''.join(rows))
(OUT/'prepared.json').write_bytes((json.dumps(p,ensure_ascii=False,indent=2)+'\n').encode())
git('diff','--cached','--check');print('PUBLICATION_WHITESPACE_PASS')
