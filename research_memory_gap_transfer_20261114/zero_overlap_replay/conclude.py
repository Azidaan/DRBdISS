from pathlib import Path
import hashlib,json,subprocess,sys
from datetime import datetime
from zoneinfo import ZoneInfo
R=Path(__file__).resolve().parent;root=R.parent.parent
def h(b):return hashlib.sha256(b).hexdigest()
def rd(n):return json.loads((R/n).read_bytes())
def git(*a,**kw):return subprocess.check_output(['git',*a],cwd=root,**kw)
assert all(rd(n)['passed'] for n in ['queue_v2_execution.json','queue_presence_execution.json','queue_before_cut_execution.json'])
s=rd('before_cut_receipt.json');assert s['checked_original_traces']==9 and s['inputs_unchanged']
good=[q for q in s['raw_rows'] if q['mode']=='ordinary']
assert sorted(round(q['official_target_overlap'],2) for q in good)==[0,0,.2,.96]
assert all(q['maximum']==-1024 and q['minimum']==-1024 and q['score']<0 for q in s['gate_rows'] if q['mode']=='ordinary')
assert all(q['current_target_iou']>.5 for q in s['records'])
txt="""Почему исчезала маска: четыре случая после естественного пропуска

Повторены все четыре случая, выделенные по нулевому пересечению с каждым текущим кандидатом при обычной памяти SAM 2. Девять покадровых таблиц исходных оценок и назначений воспроизведены полностью. Входы и рабочие решения сохранены. Основание: pixel_receipt.json, presence_receipt.json и before_cut_receipt.json.

На кадре возвращения во всех четырёх случаях SAM 2 выставила отрицательную оценку присутствия. Штатное правило модели заменило всю выходную маску значением −1024, после чего в ней осталось ноль пикселей. Одновременно отдельная модель по рамке дала пригодную текущую маску во всех четырёх случаях. Чтобы отличить неверный запрет от неверного контура, считан неизменённый выход построителя маски до запрета. Обратная связь, пороги и веса не менялись. Результаты ниже относятся к обычной памяти.

"""
for a in good:
 b=next(q for q in s['gate_rows'] if q['case']==a['case'] and q['mode']=='ordinary');c=next(q for q in s['records'] if q['case']==a['case'] and q['mode']=='ordinary')
 txt+=f"{a['case']}: оценка присутствия {b['score']:.3f}; пересечение с размеченной целью до запрета {a['official_target_overlap']:.3f}; площадь восстановленного контура {a['full_raw_pixels']} пикселей, из них на цели {a['pixels_on_target']}. Совпадение доступной текущей маски с целью {c['current_target_iou']:.3f}.\n\n"
txt+="В двух случаях до запрета контур совсем не попадал на цель. В одном попадал лишь на небольшую часть цели. В одном был почти точным: запрет действительно уничтожил пригодный прогноз. Это подтверждённый механизм пустой маски, а не объяснение всех внутренних признаков, из которых модель вывела отсутствие. Не отключать проверку присутствия для всех машин. Следующий опыт: проверять сохранённую до запрета маску независимым текущим наблюдением и измерить ложные выдачи во время отсутствия на новых видео.\n"
(R/'РАЗБОР.md').write_bytes(txt.encode())
now=datetime.now(ZoneInfo('Europe/Moscow')).strftime('%d.%m.%Y, %H:%M MSK')
marker='## Журнал изменений\n'
entry='\n**'+now+'** — Уточнение воспроизведения '+chr(96)+'memory_gap_transfer_20261114'+chr(96)+'. На четырёх возвратах нулевая маска SAM 2 объясняется отрицательной оценкой присутствия: до штатного отсечения совпадение контура с целью около 0,96 в одном, 0,20 в одном и 0 в двух. Все девять архивных покадровых решений повторены. Правила, веса и итог исходной карточки не изменены. Источник: research_memory_gap_transfer_20261114/zero_overlap_replay/before_cut_receipt.json.\n\n'
plan=root/'dissertation/ЕДИНЫЙ_ПЛАН.md'
p0=plan.read_bytes();raw=p0.decode();nl='\r\n' if '\r\n' in raw else '\n';m=marker.replace('\n',nl);assert raw.count(m)==1
head=git('rev-parse','HEAD').decode().strip();original=git('show','HEAD:dissertation/ЕДИНЫЙ_ПЛАН.md').decode();assert original.count(marker)==1
published=original.replace(marker,marker+entry,1).encode()
assert plan.read_bytes()==p0;plan.write_bytes(raw.replace(m,m+entry.replace('\n',nl),1).encode())
(R/'journal_addition.txt').write_bytes(entry.encode());(R/'publication_plan.md').write_bytes(published)
names=['РАЗБОР.md','journal_addition.txt','replay.py','replay_v2.py','presence.py','before_cut.py','protocol.json','protocol_v2.json','protocol_scores.json','protocol_before_cut.json','pixel_receipt.json','presence_receipt.json','before_cut_receipt.json','queue_after_release_execution.json','queue_v2_execution.json','queue_presence_execution.json','queue_before_cut_execution.json','queue_after_release.json','queue_v2.json','queue_presence.json','queue_before_cut.json']
files={str((R/n).relative_to(root).as_posix()):str(R/n) for n in names};files['dissertation/ЕДИНЫЙ_ПЛАН.md']=str(R/'publication_plan.md')
with (R/'publish_selected.json').open('x',encoding='utf8') as f:json.dump(dict(head=head,files={n:dict(path=p,sha256=h(Path(p).read_bytes())) for n,p in files.items()}),f,ensure_ascii=False)
