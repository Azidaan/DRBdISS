from common import *
reg=(OUT/'register.py').read_text(encoding='utf8')
assert (OUT/'before/project_history.json').read_bytes()==(ROOT/'experiments/project_history.json').read_bytes()
assert (OUT/'before/ЕДИНЫЙ_ПЛАН.md').read_bytes()==(ROOT/'dissertation/ЕДИНЫЙ_ПЛАН.md').read_bytes()
assert not (OUT/'queue_run.json').exists()
criteria=read(OUT/'protocol.json')['criteria'];local=['run.py','evaluate.py']
exec(reg[reg.index("cat=read(ROOT/"):])
