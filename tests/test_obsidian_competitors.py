from scripts.obsidian_competitors import FOLDER, ROOT_TITLE, SELECTOR, publish, read, sequence
from scripts.obsidian_level_graph import LINK, Tree


def test_competitor_line_is_isolated_and_canvas_has_no_arrows(tmp_path):
    tree=Tree(tmp_path)
    tree.add("Термины","Термины")
    tree.save()
    original=read(tmp_path/".graph-visible.json")
    root=publish(tmp_path)
    manifest=read(tmp_path/".graph-visible.json")
    spine=sequence()
    assert root.relative_to(tmp_path).as_posix()==spine[0]
    assert manifest["sequences"][FOLDER]==spine
    assert set(manifest["files"])-set(original["files"])==set(spine)
    assert manifest["nodes"]==original["nodes"]
    assert manifest["search"].count(SELECTOR)==1
    for n,path in enumerate(spine):
        text=(tmp_path/path).read_text(encoding="utf8")
        links=[m[1]+".md" for m in LINK.finditer(text)]
        assert links==spine[n+1:n+2]
    board=read(tmp_path/(ROOT_TITLE+".canvas"))
    assert board["edges"]==[] and [n["file"] for n in board["nodes"]]==spine
    assert [n["x"] for n in board["nodes"]]==list(range(0,380*len(spine),380))
    assert {n["y"] for n in board["nodes"]}=={0}
    publish(tmp_path)
    assert read(tmp_path/".graph-visible.json")==manifest
    tree.save()
    assert read(tmp_path/".graph-visible.json")==manifest
