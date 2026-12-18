import json

from przepisy_app import store
from przepisy_app.core import build_combo, default_state, merge_import, normalize, rename_line, hide_line, mk_item


def recipe(rid, name, items, servings=4, people=4):
    return {"id": rid, "name": name, "servings": servings, "servingsKnown": True, "people": people, "text": "", "created": "2026-01-01T00:00:00.000Z",
            "items": [mk_item(n, q) for n, q in items]}


def test_save_load_roundtrip(tmp_path):
    p = tmp_path / "x" / "przepisy.json"
    s = default_state()
    text = store.save(p, s)
    assert p.read_text(encoding="utf-8") == text
    loaded, warn = store.load(p)
    assert warn is None and loaded["recipes"][0]["name"] == s["recipes"][0]["name"]


def test_corrupt_file_is_kept(tmp_path):
    p = tmp_path / "przepisy.json"
    p.write_text("{zepsute", encoding="utf-8")
    s, warn = store.load(p)
    assert warn and (tmp_path / "przepisy.uszkodzony.json").exists()
    assert s["recipes"]


def test_merge_import_by_id():
    s = default_state()
    s["recipes"] = [recipe("a", "A", [("Mąka", "1 kg")])]
    inc = default_state()
    inc["recipes"] = [recipe("a", "A nowa", [("Mąka", "2 kg")]), recipe("b", "B", [("Cukier", "1 szklanka")])]
    added, replaced = merge_import(s, normalize(json.loads(json.dumps(inc))))
    assert (added, replaced) == (1, 1)
    assert [r["name"] for r in s["recipes"]] == ["A nowa", "B"]


def test_combo_sum_rename_merge_hide():
    s = default_state()
    s["recipes"] = [recipe("a", "A", [("Cebula", "2 szt."), ("Mięso wołowe", "500 g")]),
                    recipe("b", "B", [("Cebule", "1"), ("Łopatka wieprzowa", "1 kg")], servings=2, people=4)]
    s["marked"] = ["a", "b"]
    lines = {l["name"]: l for l in build_combo(s)}
    assert lines["Cebula"]["qty"] == "4 szt."
    assert rename_line(s, lines["Mięso wołowe"], "Łopatka wieprzowa", lines["Mięso wołowe"]["qty"]) is True
    names = [l["name"] for l in build_combo(s)]
    assert "Mięso wołowe" not in names
    L = next(l for l in build_combo(s) if l["name"] == "Łopatka wieprzowa")
    assert len(L["sources"]) == 2
    hide_line(s, L["key"], True)
    assert next(l for l in build_combo(s) if l["key"] == L["key"])["hidden"]
