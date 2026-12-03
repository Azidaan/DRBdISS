from scripts.obsidian_level_graph import ACTIVE, Tree


def test_sarov_chain_stays_visible_alongside_existing_tree_after_rebuild(tmp_path):
    from scripts.audit_obsidian_levels import audit_sarov
    from scripts.obsidian_level_graph import read
    from scripts.obsidian_sarov import create_notes, update_graph_filter

    tree = Tree(tmp_path)
    tree.add('Термины', 'Термины')
    tree.save()
    base = read(tmp_path / '.graph-visible.json')
    root = create_notes(tmp_path)
    update_graph_filter(tmp_path)
    manifest = read(tmp_path / '.graph-visible.json')
    files, edges = audit_sarov(tmp_path, manifest)
    assert root.name == 'Граф 1. Саров.md'
    assert len(files) == 10 and len(edges) == 9
    child = 'Саров/1.6.1 SAM 2 — память при перекрытии.md'
    assert ('Саров/1.6 Диффузия и SAM 3D.md', child) in edges
    assert sum(child in edge for edge in edges) == 1
    assert set(manifest['files']) == set(base['files']) | files
    assert manifest['nodes'] == base['nodes']
    assert read(tmp_path / '.obsidian/graph.json')['search'] == (
        f'({base["search"]}) OR ' + r'path:/^Саров\/.+\.md$/'
    )
    tree.save()
    assert read(tmp_path / '.graph-visible.json') == manifest


def test_new_sibling_keeps_existing_numbers_and_renamed_note_survives(tmp_path):
    def generate(children):
        tree = Tree(tmp_path)
        tree.add('Термины', 'Термины')
        for key, title in children:
            tree.add(key, title, 'Термины')
        tree.save()
        return tree.nodes

    old = generate([('a', 'А'), ('b', 'Б')])
    new = generate([('z', 'Добавление'), ('b', 'Новое название'), ('a', 'А')])
    assert new['z']['number'] == '3.3'
    assert new['b']['number'] == old['b']['number']
    assert new['a']['number'] == old['a']['number']
    assert ACTIVE not in (tmp_path / old['b']['path']).read_text(encoding='utf8')
    assert ACTIVE in (tmp_path / new['b']['path']).read_text(encoding='utf8')


def test_original_keeps_method_limitations_and_external_sources(tmp_path):
    from scripts.obsidian_level_graph import original
    (tmp_path/'Исходник.md').write_text(
        '---\ntags: [архив]\n---\n# Исходник\n\n↑ [[Родитель]]\n\n'
        '**Статус:** кандидат.\n\n## Механизм\nСравниваем историю цели.\n\n'
        '## Ограничения\nНет готовых весов.\n\n[Статья](https://example.org/paper)\n',
        encoding='utf8')
    text=original(tmp_path,'Исходник')
    assert 'Сравниваем историю цели.' in text and 'Нет готовых весов.' in text
    assert '[Статья](https://example.org/paper)' in text
    assert '[[' not in text


def test_color_distinguishes_failed_finished_and_unfinished_work():
    from scripts.obsidian_level_graph import card_color
    assert card_color({'state':'completed_positive'})=='выполнено'
    for state in ['completed_negative','inconclusive','closed']:
        assert card_color({'state':state,'done':'2026-10-01'})=='без-положительного-итога'
    assert card_color({'state':'planned'})=='ожидает'
    assert card_color({'state':'running'})=='в-работе'
    assert card_color({'state':'infrastructure'}) is None


def test_semantic_branch_has_one_owner_and_is_reused(tmp_path):
    from scripts.obsidian_level_graph import semantic_parent
    tree=Tree(tmp_path)
    tree.add('Исследования','Исследования')
    first=semantic_parent(tree,'Исследования',['Память','Внешний вид'])
    second=semantic_parent(tree,'Исследования',['Память','Внешний вид'])
    assert first==second
    assert tree.nodes[first]['number']=='6.1.1'
    assert tree.nodes[tree.nodes[first]['parent']]['title']=='Память'


def test_hypothesis_week_uses_month_and_monday_boundaries():
    from datetime import date
    from scripts.obsidian_level_graph import hypothesis_week
    assert hypothesis_week(date(2026,11,1))==(1,date(2026,11,1),date(2026,11,1))
    assert hypothesis_week(date(2026,11,8))==(2,date(2026,11,2),date(2026,11,8))
    assert hypothesis_week(date(2026,11,9))==(3,date(2026,11,9),date(2026,11,15))
    assert hypothesis_week(date(2026,10,31))==(5,date(2026,10,26),date(2026,10,31))


def test_problem_calendar_assigns_cases_to_own_dates_and_preserves_other_sections(tmp_path, monkeypatch):
    from scripts import obsidian_level_graph as graph

    archive_case = dict(date='2026-09-01', fact='Прежнее наблюдение для истории.')
    chat_case = dict(
        date='2026-11-07', component='Прямая перемотка показала другой кадр',
        fact='Пиксели сверены при последовательном чтении.',
        limitation='Проверка относится к одному ролику.',
        evidence=['runs/decode/verification.json'], chat_source={'message':'test-message'}
    )
    problem = dict(id='С8', title='Время наблюдения', status='partial', first_seen='2026-11-06',
                   fact='Обнаружено расхождение.',
                   next_check='Сопоставить кадры по пикселям.', evidence=[], cases=[archive_case])
    registry = dict(problems=[problem], patterns=[])
    monkeypatch.setattr(graph, 'GROUPS', ())
    monkeypatch.setattr(graph, 'system_problems', lambda: registry)

    tree = Tree(tmp_path)
    tree.add('Проблемы мухи', 'Проблемы мухи')
    preserved = tree.add('Термины', 'Термины')
    graph.problems(tree, tmp_path)
    tree.save()
    graph_filter = (tmp_path/'.obsidian/graph.json').read_bytes()

    problem['cases'].append(chat_case)
    graph.publish_system_problems(tmp_path, ['С8'])
    manifest = graph.read(tmp_path/'.graph-visible.json')
    key = 'sys-case:С8:test-message'
    parent, child = (manifest['nodes'][k] for k in ('sys:С8', key))
    day = manifest['nodes'][child['parent']]
    week = manifest['nodes'][day['parent']]
    month = manifest['nodes'][week['parent']]
    assert day['title'] == '07.11.2026'
    assert week['title'] == 'Неделя №2' and month['title'] == 'Ноябрь 2026'
    assert month['parent'] == 'Проблемы мухи'
    assert child['number'] == day['number']+'.1' and child['date'] == chat_case['date']
    assert child['path'] in manifest['files']
    assert manifest['nodes'][preserved]['path'] == tree.nodes[preserved]['path']
    parent_text = (tmp_path/parent['path']).read_text(encoding='utf8')
    child_text = (tmp_path/child['path']).read_text(encoding='utf8')
    day_text = (tmp_path/day['path']).read_text(encoding='utf8')
    assert '[['+child['path'][:-3]+'|' in day_text
    assert 'obsidian://open?' in child_text and 'obsidian://open?' in parent_text
    assert archive_case['fact'] in parent_text
    assert '#'+ACTIVE in manifest['search'] and ACTIVE in child_text
    assert '07.11.2026' in child_text and chat_case['fact'] in child_text
    assert chat_case['limitation'] in child_text and 'verification.json' in child_text
    assert '[[' not in child_text
    assert (tmp_path/'.obsidian/graph.json').read_bytes() == graph_filter
    graph.publish_system_problems(tmp_path, ['С8'])
    assert graph.read(tmp_path/'.graph-visible.json') == manifest
