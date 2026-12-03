from common import *
import subprocess,re
p=read(OUT/'publication.json');assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==p['head']
s=subprocess.check_output(['git','diff','--cached','--name-only','-z']).split(b'\0');assert {a.decode() for a in s if a} <= set(p['files'])
wanted=['research_ignore_label_audit_20261114/journal_additions.txt','research_mask_failure_stage_20261114/journal_additions.txt']
check=subprocess.run(['git','-c','core.quotepath=false','diff','--cached','--check'],capture_output=True,text=True);assert check.returncode==2 and set(line.split(':',1)[0] for line in check.stdout.splitlines())==set(wanted)
for name in wanted:
 info=p['files'][name];f=Path(info['source']);assert sha(f)==info['sha256'];raw=f.read_bytes().replace(b'\r\n',b'\n');assert subprocess.check_output(['git','show',':'+name])==raw;clean=raw.rstrip(b'\n')+b'\n';assert raw.startswith(clean)
 dst=OUT/'publication_revision2'/name;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(clean);info.update(source=str(dst),sha256=sha(dst));oid=subprocess.check_output(['git','hash-object','-w','--stdin'],input=clean).decode().strip();subprocess.run(['git','update-index','--cacheinfo','100644',oid,name],check=True)
save('publication_v2.json',p);subprocess.run(['git','diff','--cached','--check'],check=True)
