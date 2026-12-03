"""Publish an isolated line of previously benchmarked alternatives."""
from scripts.obsidian_report import METHODS, METRICS, RUN, link, metric_text, read, write, write_json


FOLDER = "Конкуренты"
ROOT_TITLE = "Граф 2. Конкуренты"
SELECTOR = r"path:/^Конкуренты\/.+\.md$/"
METHOD_ORDER = ("flyvis", "stock", "cotracker3", "dam4sam", "mht")


def titles():
    return [ROOT_TITLE, *(f"2.{i} {METHODS[k]}" for i,k in enumerate(METHOD_ORDER,1))]


def sequence():
    return [f"{FOLDER}/{title}.md" for title in titles()]


def include_in_graph(vault, manifest):
    if not (vault / FOLDER).is_dir():
        return
    spine=sequence()
    missing=[p for p in spine if not (vault/p).is_file()]
    if missing:
        raise ValueError(f"В цепочке «Конкуренты» отсутствуют заметки: {missing}")
    manifest["sequences"]={**manifest.get("sequences",{}), FOLDER:spine}
    manifest["files"]=sorted(set(manifest["files"]) | set(spine))
    if SELECTOR not in manifest["search"]:
        manifest["search"]=f'({manifest["search"]}) OR {SELECTOR}'


def create_notes(vault):
    comparison=read(RUN/"comparison.json")
    assert read(RUN/"audit.json")["passed"] and len(comparison["videos"])==26
    count=comparison["evaluated_frames"]
    metric_link=link(RUN/"comparison.json","Первичная сравнительная таблица")
    bodies=[f"Парное сравнение пяти конкретных сборок на 26 полных видео BDD100K MOT. В оценку вошли {count:,} размеченных кадров.".replace(",", " ")
            +"\n\nЛиния показывает порядок знакомства со сборками. Описание видео и воспроизводимые траектории сохранены в материалах сравнения.\n\n"
            +metric_link+"\n\n"+link(RUN/"benchmark_index.json","Исходные видео, кадры и траектории")]
    roles={
        "flyvis":"Авторская система с замороженным ядром FlyVis и выбором владельца по видимому фрагменту.",
        "stock":"Штатный модуль FlyVis оценивает движение. Номера объектов выдаёт проектный трекер с исходными настройками сопоставления.",
        "cotracker3":"CoTracker3 Online переносит видимые точки между кадрами. В опыте он решал споры внутри общего трекера.",
        "dam4sam":"DAM4SAM Tiny использует сегментацию SAM 2.1 и память масок. В опыте он решал споры внутри общего трекера.",
        "mht":"MHT (сопровождение с несколькими гипотезами) сравнивает две ветви по накопленной геометрической стоимости."
    }
    for key in METHOD_ORDER:
        record=comparison["metrics"][key]
        table=["| Показатель | Значение |","|---|---:|"]
        table.extend(f"| {title} | {metric_text(metric,record[metric])} |" for metric,title in METRICS)
        path=RUN/("stock_protocol.json" if key=="stock" else "protocol.json")
        bodies.append(roles[key]+"\n\n"
                      +"Показатели измерены для этой сборки на тех же 26 видео.\n\n"
                      +"\n".join(table)+"\n\n"+link(path,"Условия сравнения")+"\n\n"+metric_link)
    spine=sequence()
    names=titles()
    for i,(path,title,body) in enumerate(zip(spine,names,bodies,strict=True)):
        text=f"# {title}\n\n{body}\n"
        if i+1<len(spine):
            text+=f"\n[[{spine[i+1][:-3]}|{names[i+1]}]]\n"
        write(vault/path,text.encode("utf8"))
    board={"nodes":[dict(id=f"{i+1:016x}",type="file",file=path,x=380*i,y=0,width=340,height=200)
                    for i,path in enumerate(spine)],"edges":[]}
    write_json(vault/(ROOT_TITLE+".canvas"),board)
    return vault/spine[0]


def publish(vault):
    index=vault/".graph-visible.json"
    config_path=vault/".obsidian/graph.json"
    manifest,config=read(index),read(config_path)
    root=create_notes(vault)
    include_in_graph(vault,manifest)
    config["search"]=manifest["search"]
    write_json(index,manifest)
    write_json(config_path,config)
    return root
