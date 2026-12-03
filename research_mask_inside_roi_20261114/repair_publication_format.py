from common import *
import subprocess
p=read(OUT/'publication.json');name='research_depth_order_20261114/journal_additions.txt';old=Path(p['files'][name]['source']);assert sha(old)==p['files'][name]['sha256'];raw=old.read_bytes();clean=raw.rstrip(b'\r\n')+b'\n';target=OUT/'publication_text_v2'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(clean);p['files'][name]=dict(source=str(target),sha256=sha(target));save('publication_v2.json',p)
oid=subprocess.check_output(['git','hash-object','-w','--stdin'],input=clean).decode().strip();subprocess.run(['git','update-index','-z','--index-info'],input=('100644 '+oid+'\t'+name+'\0').encode(),check=True)
save('publication_whitespace_receipt.json',dict(passed=True,reason='Remove final blank line from publication copy of depth journal; frozen original and working file unchanged.',file=name,original_sha256=sha(old),publication_sha256=sha(target)))
s=(OUT/'verify_staging.py').read_text(encoding='utf8').replace("read(OUT/'publication.json')","read(OUT/'publication_v2.json')");exec(compile(s,str(OUT/'verify_staging.py'),'exec'),globals())
