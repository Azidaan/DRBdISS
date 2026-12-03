"""Publish the measured tracker comparison as a component of the Obsidian graph."""

import csv
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "research_owner_four_full_20261126"
INVENTORY = ROOT / "research_owner_independent_native_20261125/materials.json"
FOLDER = "Отчёт"
SELECTOR = r"path:/^Отчёт\/.+\.md$/"
METHODS = {
    "flyvis": "Авторская сборка FlyVis",
    "cotracker3": "CoTracker3 Online",
    "dam4sam": "DAM4SAM Tiny",
    "mht": "MHT с двумя гипотезами",
    "stock": "Стоковая FlyVis",
}
METRICS = (
    ("IDF1", "IDF1, %"),
    ("IDSW", "Смены номера"),
    ("HOTA", "HOTA, %"),
    ("AssA", "AssA, %"),
    ("CLR_FN", "Пропуски"),
    ("CLR_FP", "Лишние рамки"),
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, content):
    if path.exists() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(path.name + ".report-pending")
    pending.write_bytes(content)
    pending.replace(path)


def write_json(path, data):
    write(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def write_csv(path, fields, rows):
    from io import StringIO

    with StringIO(newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)
        write(path, stream.getvalue().encode("utf-8-sig"))


def link(path, title):
    return f"[{title}]({path.as_uri()})"


def relative(path):
    return path.relative_to(ROOT).as_posix()


def build_archive():
    """Index sealed outputs and original inputs without rerunning the tracker."""
    comparison, audit = read(RUN / "comparison.json"), read(RUN / "audit.json")
    inventory = read(INVENTORY)["inventory"]
    videos, frames, by_video = [], [], []
    artifacts = {}
    if not audit["passed"] or set(comparison["videos"]) != set(inventory):
        raise ValueError("Архив не совпадает с проверенным списком видео")
    for video in comparison["videos"]:
        item = inventory[video]
        inputs = item["sha256"]
        movie, = (k for k in inputs if k.endswith(".mov"))
        labels, = (k for k in inputs if "/labels/" in k)
        alignment, = (k for k in inputs if k.endswith("alignment.json"))
        detections, = (k for k in inputs if k.endswith("raw_video.npz"))
        video_row = dict(video=video, first_video_frame=0, last_video_frame=item["video_frames"]-1,
                         input_frames=item["video_frames"], evaluated_frames=item["labelled_frames"],
                         movie=movie, labels=labels, detections=detections, alignment=alignment)
        matches = read(ROOT / alignment)["matches"]
        truth = read(ROOT / labels)
        if len(matches) != len(truth) or len(matches) != item["labelled_frames"]:
            raise ValueError(f"Число размеченных кадров расходится для {video}")
        for match, label in zip(matches, truth):
            index = match["reference_index"]
            frame = match["video_frame_index"]
            name = match["reference_name"]
            image = ROOT / "data/bdd100k/images/track/val" / video / name
            if label["name"] != name or label["frameIndex"] != index or not (
                0 <= frame < item["video_frames"] and image.is_file()
            ):
                raise ValueError(f"Не совпала привязка изображения {video}/{name}")
            frames.append(dict(video=video, video_frame_index=frame, reference_index=index,
                               jpg_path=relative(image)))
        receipt = read(RUN / "receipts" / f"{video}.json")
        stock = read(RUN / "stock_receipts" / f"{video}.json")
        predictions = {}
        for method in METHODS:
            path = RUN / method / f"{video}.json"
            digest = stock["sha256"] if method == "stock" else receipt["hashes"][method]
            data = path.read_bytes()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Изменился архив траекторий {path}")
            output_frames = [(r["frameIndex"], r["name"]) for r in json.loads(data)]
            if output_frames != [(r["reference_index"], r["reference_name"]) for r in matches]:
                raise ValueError(f"Кадры сохранённых траекторий расходятся для {method}/{video}")
            predictions[method] = {"path": relative(path), "sha256": digest}
            by_video.append(dict(video=video, method=method,
                                 **{k: audit["by_video"][method][video][k] for k,_ in METRICS}))
        artifacts[video] = dict(video_row, sha256={k:inputs[k] for k in (movie, labels, alignment, detections)},
                                trajectories=predictions)
        videos.append(video_row)
    if len(frames) != comparison["evaluated_frames"] or sum(v["input_frames"] for v in videos) != comparison["frames"]:
        raise ValueError("Сумма кадров расходится со сводкой")
    write_csv(RUN / "videos.csv", tuple(videos[0]), videos)
    write_csv(RUN / "frames.csv", tuple(frames[0]), frames)
    write_csv(RUN / "metrics_by_video.csv", tuple(by_video[0]), by_video)
    records = {method: RUN / f"{method}_trackeval.json.gz" for method in METHODS}
    write_json(RUN / "benchmark_index.json", dict(
        inventory=relative(INVENTORY), videos=artifacts,
        aggregate=relative(RUN / "comparison.json"),
        evaluator_records={k:{"path":relative(p), "sha256":sha256(p.read_bytes()).hexdigest()}
                           for k,p in records.items()},
        protocols=[relative(RUN / name) for name in ("protocol.json","stock_protocol.json")],
    ))


def metric_text(key, value):
    if key in {"IDF1", "HOTA", "AssA"}:
        return f"{value:.3f}".replace(".", ",")
    return f"{value:,}".replace(",", " ")


def graph_notes():
    report = read(RUN / "comparison.json")
    visual_calls = read(RUN / "audit.json")["calls"]["flyvis"]
    all_metrics = report["metrics"]
    reference = all_metrics["flyvis"]
    table = ["| Система | " + " | ".join(label for _,label in METRICS) + " |",
             "|---|" + "|".join("---:" for _ in METRICS) + "|"]
    for method, title in METHODS.items():
        table.append("| " + title + " | " + " | ".join(metric_text(k,all_metrics[method][k]) for k,_ in METRICS) + " |")
    notes = {
        "Отчёт": "Сравнение от 26 ноября 2026 года. Пять вариантов обработали "
                  f"{len(report['videos'])} видео BDD100K. "
                  f"Вход содержит {metric_text('frames', report['frames'])} исходных кадров. "
                  f"В расчёт метрик вошли {metric_text('frames', report['evaluated_frames'])} размеченных кадра. "
                  "Все варианты получили одни рамки YOLO26. Оценивались машины.\n\n"
                  + "\n".join(table)
                  + "\n\nIDF1 оценивает сохранение номера, HOTA — обнаружение и сопровождение, "
                  "AssA — качество связывания наблюдений.\n\n"
                  + link(RUN / "РЕЗУЛЬТАТ.md", "Отчёт опыта и состав версий")
    }
    descriptions = {
        "flyvis": "Сборка объединяет историю объекта, восстановление по точкам, защиту соседней машины, "
                  "две гипотезы назначения и проверку владельца по видимому фрагменту. "
                  "Это измеренная сборка от 26 ноября. Её соответствие единому историческому релизу осталось непроверенным.",
        "cotracker3": "Модель переносит точки двух машин в автоматически обнаруженном споре за рамку.",
        "dam4sam": "Модель сопровождает две машины по маскам в автоматически обнаруженном споре за рамку.",
        "mht": "Трекер ведёт две гипотезы назначения и выбирает меньшую геометрическую стоимость.",
        "stock": "Исходные веса flow/0000/000 и штатный декодер дают поле движения. "
                 "Номера назначает исходный FlyVisTracker проекта.",
    }
    for method,title in METHODS.items():
        stats = ", ".join(f"{label} — {metric_text(k,all_metrics[method][k])}" for k,label in METRICS)
        notes[title] = descriptions[method] + "\n\n" + stats + ".\n\n" + link(
            RUN / f"{method}_trackeval.json.gz", "Компоненты оценки по видео")
    notes["Видео и кадры"] = (
        "На вход подавались исходные кадры MOV от первого до последнего. JPG указывает точное "
        "изображение, соответствующее кадру разметки. Индексы исходного видео и разметки считаются с нуля.\n\n"
        + link(RUN / "videos.csv", "26 видео с путями к роликам, разметке, детекциям и привязке")
        + "\n\n" + link(RUN / "frames.csv", "5 263 изображения с номером кадра в MOV и разметке")
        + "\n\n" + "\n".join(f"{i}. {video}" for i,video in enumerate(report["videos"],1))
    )
    notes["Сохранённые результаты"] = (
        "Для следующей версии можно взять исходные материалы из перечня и сопоставить её выходы "
        "с сохранённой авторской сборкой. Повтор базовых запусков для этого не нужен. "
        "Для пересчёта общей оценки используются компоненты TrackEval по видео.\n\n"
        + "\n\n".join(link(RUN / f, t) for f,t in (
            ("benchmark_index.json","Архив входов и траекторий с SHA-256"),
            ("metrics_by_video.csv","Готовые метрики пяти вариантов по каждому видео"),
            ("comparison.json","Сводные метрики"),
            ("audit.json","Парные интервалы и проверка результатов"),
        ))
    )
    notes["Цель улучшения FlyVis"] = (
        "**Работа продолжается.** Цель для следующей сборки — поднять IDF1 выше "
        f"{metric_text('IDF1',reference['IDF1'])}% и снизить число смен номера ниже {reference['IDSW']}. "
        "На тех же видео сравнить пропуски и лишние рамки, чтобы видеть цену изменения. "
        "Сохранённая сборка от 26 ноября служит точкой сравнения.\n\n"
        "Первый предмет проверки — споры, где сравнение по видимой части не получило "
        "пригодного зрительного сигнала. Сводка фиксирует зрительное свидетельство в "
        + f"{visual_calls['computed']} из {visual_calls['conflicts']} споров авторской сборки."
    )
    signal_report = ROOT / "research_owner_missing_signal_20261126/РЕЗУЛЬТАТ.md"
    if signal_report.is_file():
        notes["Цель улучшения FlyVis"] += (
            "\n\nРазобраны все 37 отказов. Проверенные правки на тех же 26 видео "
            "пока не улучшили сохранение номеров.\n\n"
            + link(signal_report,"Почему зрительная проверка пропускает спор и что показали повторы")
        )
    repair_report = ROOT / "research_owner_attribution_20261126/РЕЗУЛЬТАТ.md"
    if (repair_report.parent / "held_comparison.json").is_file():
        notes["Цель улучшения FlyVis"] += (
            "\n\nПроверенная копия с повторным поиском свободной рамки получила "
            "70,753% IDF1 и 881 смену номера на исходных 26 видео. На 12 новых видео "
            "относительно контроля число смен снизилось с 480 до 472. "
            "Цена улучшения на новых видео — восемь лишних рамок при уменьшении пропусков на 22.\n\n"
            + link(repair_report,"Причины 37 отказов и новое сравнение")
        )
    long_report = ROOT / "research_owner_long_id_20261126/РЕЗУЛЬТАТ.md"
    if (long_report.parent / "audit.json").is_file():
        notes["Цель улучшения FlyVis"] += (
            "\n\nПроверка длительных ошибок нашла разрыв на 77 наблюдений и захват номера "
            "на 31 наблюдение. Зрительная проверка активного владельца перед назначением "
            "сохранила прежний номер на всех 31 наблюдениях.\n\n"
            + link(long_report,"Длинные ошибки номера и первые сбои")
        )
    return notes


def create_notes(vault):
    notes = graph_notes()
    paths = {}
    for title, body in notes.items():
        path = vault / FOLDER / f"{title}.md"
        if path.exists() and "generator: obsidian_report\n" not in path.read_text(encoding="utf-8"):
            raise ValueError(f"Занятый путь заметки {path}")
        paths[title] = path
    for title,path in paths.items():
        body = notes[title]
        if title == FOLDER:
            for child in list(notes)[1:]:
                body += f"\n\n[[{FOLDER}/{child}|{child}]]"
        tags = "\ntags: [граф-проекта/в-работе]" if title == "Цель улучшения FlyVis" else ""
        write(path, f"---\ngenerator: obsidian_report{tags}\n---\n\n# {title}\n\n{body}\n".encode())
    return paths[FOLDER]


def include_in_graph(vault, manifest):
    folder = vault / FOLDER
    if not (folder / f"{FOLDER}.md").is_file():
        return
    files = {p.relative_to(vault).as_posix() for p in folder.glob("*.md")}
    manifest["files"] = sorted(set(manifest["files"]) | files)
    if SELECTOR not in manifest["search"]:
        manifest["search"] = f"({manifest['search']}) OR {SELECTOR}"


def publish(vault):
    build_archive()
    root = create_notes(vault)
    visible, settings = vault / ".graph-visible.json", vault / ".obsidian/graph.json"
    manifest, config = read(visible), read(settings)
    include_in_graph(vault, manifest)
    if SELECTOR not in config["search"]:
        config["search"] = f"({config['search']}) OR {SELECTOR}"
    write_json(visible, manifest)
    write_json(settings, config)
    return root
