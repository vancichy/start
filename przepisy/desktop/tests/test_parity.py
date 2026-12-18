"""Program w Pythonie ma rozumieć przepisy dokładnie tak samo jak wersja w przeglądarce."""
import json
from pathlib import Path

import pytest

from przepisy_app.core import category_of, name_key
from przepisy_app.parser import format_q, parse_qty, parse_recipe

FIX = Path(__file__).parent / "fixtures"
CORPUS = json.loads((FIX / "corpus.json").read_text(encoding="utf-8"))
JS = json.loads((FIX / "js_parity.json").read_text(encoding="utf-8"))


def same(a, b):
    """Porównanie z tolerancją na różnice zapisu liczb (3 vs 3.0)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) < 1e-9
    return a == b


@pytest.mark.parametrize("i", range(len(CORPUS["recipes"])))
def test_recipe(i):
    got = json.loads(json.dumps(parse_recipe(CORPUS["recipes"][i])))
    assert same(got, JS["recipes"][i]), json.dumps(got, ensure_ascii=False, indent=1)


@pytest.mark.parametrize("i", range(len(CORPUS["qty"])))
def test_qty(i):
    q = parse_qty(CORPUS["qty"][i])
    exp = JS["qty"][i]
    assert same(json.loads(json.dumps(q)), exp["q"])
    assert format_q(q, 1) == exp["f1"]
    assert format_q(q, 2.37) == exp["f3"]
    assert format_q(q, 1, True) == exp["force"]


@pytest.mark.parametrize("i", range(len(CORPUS["names"])))
def test_names(i):
    n = CORPUS["names"][i]
    assert name_key(n) == JS["names"][i]["key"]
    assert category_of(n) == JS["names"][i]["cat"]
