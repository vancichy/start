"""Dane aplikacji i łączona lista zakupów.

Format danych jest ten sam co w przepisy/laczona-lista.html, więc kopię danych
można przenosić między programem a wersją w claude.ai (Eksport / Import).
"""
from __future__ import annotations

import itertools
import re
import time
import unicodedata
from datetime import datetime, timezone

from .parser import capitalize, format_q, parse_qty, plural

# ---------------------------------------------------------------- identyfikatory i daty

_counter = itertools.count()


def _b36(n: int) -> str:
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        n, r = divmod(n, 36)
        out = chars[r] + out
        if n == 0:
            return out


def new_id() -> str:
    return "i" + _b36(int(time.time() * 1000)) + _b36(next(_counter))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


MONTHS = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]


def fmt_date(iso: str | None) -> str:
    try:
        d = datetime.fromisoformat((iso or "").replace("Z", "+00:00")).astimezone()
        return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    except ValueError:
        return ""


def recipe_word(n: int) -> str:
    return plural(n, ["przepis", "przepisy", "przepisów", "przepisu"])


# ---------------------------------------------------------------- pozycje i przepisy

def mk_item(name: str, qty: str = "", group: str = "") -> dict:
    q = parse_qty(qty)
    return {"id": new_id(), "name": name, "q": q, "raw": "" if q else (qty or ""), "group": group or "", "checked": False}


def factor_of(r: dict | None) -> float:
    return r["people"] / r["servings"] if r and r.get("servings", 0) > 0 else 1


def qty_text(it: dict, r: dict | None) -> str:
    return format_q(it["q"], factor_of(r)) if it.get("q") else (it.get("raw") or "")


def bigos_recipe() -> dict:
    """Przykładowy przepis w archiwum: bigos na 15 osób."""
    groups = [
        ("Mięsa", [("Łopatka wieprzowa", "1,05 kg"), ("Kiełbasa", "900 g"), ("Boczek wędzony", "450 g")]),
        ("Kapusta", [("Kapusta kiszona", "3 kg"), ("Kapusta biała", "1,5 kg")]),
        ("Grzyby", [("Grzyby suszone", "45 g")]),
        ("Warzywa i owoce", [("Cebula", "600 g"), ("Śliwki suszone", "225 g")]),
        ("Płyny i przetwory", [("Koncentrat pomidorowy", "225 g"), ("Olej rzepakowy", "75 ml")]),
        ("Przyprawy", [("Majeranek", "8 g"), ("Liść laurowy", "4 szt."), ("Ziele angielskie", "8 szt."), ("Sól i pieprz", "do smaku")]),
        ("Do podania", [("Chleb", "1,2 kg")]),
    ]
    text = ("Bigos (15 porcji)\n\nSkładniki:\nMięsa:\n1,05 kg łopatki wieprzowej\n900 g kiełbasy\n450 g boczku wędzonego\n"
            "Kapusta:\n3 kg kapusty kiszonej\n1,5 kg kapusty białej\nGrzyby:\n45 g grzybów suszonych\nWarzywa i owoce:\n"
            "600 g cebuli\n225 g śliwek suszonych\nPłyny i przetwory:\n225 g koncentratu pomidorowego\n75 ml oleju rzepakowego\n"
            "Przyprawy:\n8 g majeranku\n4 liście laurowe\n8 ziaren ziela angielskiego\nsól i pieprz do smaku\nDo podania:\n1,2 kg chleba")
    return {
        "id": "bigos", "name": "Bigos", "servings": 15, "servingsKnown": True, "people": 15, "created": now_iso(), "text": text,
        "items": [mk_item(n, q, g) for g, lst in groups for n, q in lst],
    }


def empty_combo() -> dict:
    return {"alias": {}, "names": {}, "edits": {}, "extras": [], "group": True, "doneLast": False}


def default_state() -> dict:
    return {"recipes": [bigos_recipe()], "activeId": None, "marked": [], "combo": empty_combo(), "comboOpen": False, "lastPeople": 4}


def normalize(s) -> dict | None:
    """Sprawdza i uzupełnia dane (z pliku albo z kopii). None = to nie są dane aplikacji."""
    if not isinstance(s, dict) or not isinstance(s.get("recipes"), list):
        return None
    s["recipes"] = [r for r in s["recipes"] if isinstance(r, dict)]
    for r in s["recipes"]:
        r.setdefault("id", new_id())
        if not isinstance(r.get("name"), str):
            r["name"] = "Przepis"
        if not isinstance(r.get("items"), list):
            r["items"] = []
        if not (isinstance(r.get("people"), (int, float)) and r["people"] > 0):
            r["people"] = 15
        if not (isinstance(r.get("servings"), (int, float)) and r["servings"] > 0):
            r["servings"] = r["people"]
            r["servingsKnown"] = False
        r.setdefault("text", "")
        r.setdefault("created", now_iso())
        for it in r["items"]:
            it.setdefault("id", new_id())
            it.setdefault("q", None)
            it.setdefault("raw", "")
            it.setdefault("group", "")
            it["checked"] = bool(it.get("checked"))
    ids = {r["id"] for r in s["recipes"]}
    if s.get("activeId") not in ids:
        s["activeId"] = None
    s["marked"] = [i for i in s.get("marked", []) if i in ids] if isinstance(s.get("marked"), list) else []
    c = s.get("combo") if isinstance(s.get("combo"), dict) else {}
    combo = empty_combo()
    combo.update(c)
    for k in ("alias", "names", "edits"):
        if not isinstance(combo.get(k), dict):
            combo[k] = {}
    if not isinstance(combo.get("extras"), list):
        combo["extras"] = []
    s["combo"] = combo
    s["comboOpen"] = bool(s.get("comboOpen"))
    if not (isinstance(s.get("lastPeople"), (int, float)) and s["lastPeople"] > 0):
        s["lastPeople"] = 4
    return s


def merge_import(state: dict, incoming: dict) -> tuple[int, int]:
    """Dokłada przepisy z kopii: nowe dopisuje, te same (po id) zastępuje. Zwraca (dodane, zastąpione)."""
    added = replaced = 0
    by_id = {r["id"]: i for i, r in enumerate(state["recipes"])}
    for r in incoming["recipes"]:
        if r["id"] in by_id:
            state["recipes"][by_id[r["id"]]] = r
            replaced += 1
        else:
            state["recipes"].append(r)
            added += 1
    for k in ("alias", "names"):
        for key, val in incoming["combo"][k].items():
            state["combo"][k].setdefault(key, val)
    return added, replaced


# ---------------------------------------------------------------- łączenie składników

def norm_txt(s: str) -> str:
    s = s.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


SUFFIXES = ["ego", "emu", "ych", "ymi", "ami", "ach", "kow", "ow", "om", "ek", "ki", "ka", "ku", "ko", "ej", "ym", "ie", "ce", "i", "y", "e", "a", "u", "o"]
STOP_WORDS = {"i", "oraz", "lub", "albo", "z", "ze", "do", "na", "w"}


def stem(w: str) -> str:
    for s in SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= 3:
            return w[: -len(s)]
    return w


def name_key(name: str) -> str:
    """„Cebuli”, „cebule”, „Cebula” → „cebul”; „Kapusty kiszonej” = „Kapusta kiszona”."""
    words = [w for w in re.split(r"[^a-z0-9]+", norm_txt(re.sub(r"\([^)]*\)", " ", name))) if w]
    kept = [w for w in words if w not in STOP_WORDS]
    return " ".join(stem(w) for w in (kept or words)) or norm_txt(name).strip()


CATS = [
    ("Warzywa i owoce", "cebul czosn marchew marchw ziemnia pomidor ogor papryk salat kapust pietrusz seler por brokul kalafior cukini baklazan dyni dynia szpinak rzodkiew burak buracz jabl banan cytryn limon pomarancz grusz truskaw malin borowk awokado szczypior koper natk imbir pieczark grzyb boczniak fasolk groszek rukol roszponk kalarep jarmuz rabarbar winogron kiwi mango ananas brzoskwin morel wisni czeresn sliwk rodzynk orzech migdal"),
    ("Mięso i ryby", "mies wolow wieprz schab lopat karkow boczek boczk kielbas szynk kurczak kurcz indyk piers udk udzik skrzyd mielon watrob ryb losos dorsz tunczyk krewet parowk salami kabanos pasztet golonk zeberk polendwic makrel sledz pstrag mintaj kaczk gesi cielec baranin rosolow"),
    ("Nabiał i jajka", "mlek mleko masl ser serk twarog smietan jogurt kefir maslank jaj jajk mozzarell fet parmezan mascarpone ricott"),
    ("Pieczywo", "chleb bulk bulecz bagiet tortill pieczyw rogal grzank buleczk lavash pita"),
    ("Spiżarnia", "mak cukier cukr ryz makaron spaghett kasz platk olej oliw ocet koncentrat passat przecier fasol ciecierzyc soczewic kukurydz groch drozdz proszek sod kakao czekolad miod dzem musztard majonez ketchup sos bulion kostk wino piwo wod skrobi zelatyn bulka tart panierk mleczko kokos konserw pomidory krojon"),
    ("Przyprawy", "sol pieprz majeranek majerank lisc laur ziel kmin oregano bazyli tymianek tymiank rozmaryn curry cynamon gozdzik galk chili kurkum przypraw vegeta ziol wanili lubczyk estragon kolendr"),
]
CAT_ORDER = ["Warzywa i owoce", "Pieczywo", "Mięso i ryby", "Nabiał i jajka", "Spiżarnia", "Przyprawy", "Inne"]
CAT_WORDS = [(c, w.split()) for c, w in CATS]


def category_of(name: str) -> str:
    n = norm_txt(name)
    if re.search(r"\b(papryka|papryki) (slodk|ostr|wedzon|mielon)", n) or re.search(r"\b(kostk\w* rosol|liscie? laur)", n, re.ASCII):
        return "Spiżarnia" if "kostk" in n else "Przyprawy"
    if re.search(r"\bbulk\w* tart", n, re.ASCII):
        return "Spiżarnia"
    for w in (w for w in re.split(r"[^a-z0-9]+", n) if w):
        for c, keys in CAT_WORDS:
            if any(w.startswith(k) for k in keys):
                return c
    return "Inne"


def combo_recipes(state: dict) -> list[dict]:
    by_id = {r["id"]: r for r in state["recipes"]}
    return [by_id[i] for i in state["marked"] if i in by_id]


def resolve_key(state: dict, k: str) -> str:
    alias = state["combo"]["alias"]
    for _ in range(20):
        if k not in alias:
            break
        k = alias[k]
    return k


def build_combo(state: dict) -> list[dict]:
    """Linie łączonej listy: składniki zaznaczonych przepisów zsumowane po nazwie, plus pozycje dopisane ręcznie."""
    C, lines_by_key = state["combo"], {}
    for r in combo_recipes(state):
        f = factor_of(r)
        for it in r["items"]:
            k = resolve_key(state, name_key(it["name"]))
            L = lines_by_key.get(k)
            if not L:
                L = lines_by_key[k] = {"key": k, "name": it["name"], "parts": {}, "notes": [], "sources": [], "extra": None}
            q = it.get("q")
            if q and q.get("amount") is not None:
                p = L["parts"].setdefault(q["unit"] or "szt", {  # „2 cebule” i „2 szt. cebuli” razem
                    "amount": 0, "max": 0, "range": False})
                p["amount"] += q["amount"] * f
                p["max"] += (q["max"] if q.get("max") is not None else q["amount"]) * f
                if q.get("max") is not None:
                    p["range"] = True
                if q.get("extra") and q["extra"] not in L["notes"]:
                    L["notes"].append(q["extra"])
            else:
                t = (q.get("extra") if q else "") or it.get("raw")
                if t and t not in L["notes"]:
                    L["notes"].append(t)
            L["sources"].append((r, it))
    lines = []
    for L in lines_by_key.values():
        e = C["edits"].get(L["key"], {})
        L["name"] = C["names"].get(L["key"]) or L["name"]
        L["auto"] = " + ".join(
            [format_q({"amount": p["amount"], "max": p["max"] if p["range"] else None, "unit": u or "szt", "extra": ""}, 1, True) for u, p in L["parts"].items()]
            + L["notes"])
        L["manual"] = bool(e.get("manual"))
        L["qty"] = (format_q(e["q"]) if e.get("q") else (e.get("raw") or "")) if L["manual"] else L["auto"]
        L["hidden"] = bool(e.get("hidden"))
        L["checked"] = all(it["checked"] for _, it in L["sources"])
        lines.append(L)
    for x in C["extras"]:
        lines.append({"key": "x:" + x["id"], "name": x["name"], "qty": format_q(x["q"]) if x.get("q") else (x.get("raw") or ""),
                      "auto": "", "sources": [], "extra": x, "hidden": False, "manual": False, "checked": bool(x.get("checked"))})
    for L in lines:
        L["cat"] = category_of(L["name"])
    return lines


def source_text(L: dict) -> str:
    if L["extra"]:
        return "dopisane ręcznie"
    s = " · ".join(r["name"] + (" " + qty_text(it, r) if qty_text(it, r) else "") for r, it in L["sources"])
    return ("z przepisów: " + (L["auto"] or "—") + " · " if L["manual"] else "") + s


def sorted_lines(state: dict, lines: list[dict]) -> list[tuple[str, list[dict]]]:
    C = state["combo"]

    def key(l):
        return ((l["checked"] if C.get("doneLast") else 0), norm_txt(l["name"]))

    if not C.get("group"):
        return [("", sorted(lines, key=key))]
    return [(c, sorted([l for l in lines if l["cat"] == c], key=key)) for c in CAT_ORDER if any(l["cat"] == c for l in lines)]


def set_line_checked(L: dict, on: bool) -> None:
    if L["extra"]:
        L["extra"]["checked"] = on
    else:
        for _, it in L["sources"]:
            it["checked"] = on


def rename_line(state: dict, L: dict, name: str, qty: str) -> bool:
    """Zmiana nazwy/ilości pozycji łączonej listy. Zwraca True, gdy pozycja połączyła się z inną."""
    C = state["combo"]
    name = capitalize(name.strip())
    qty = qty.strip()
    if L["extra"]:
        q = parse_qty(qty)
        L["extra"].update({"name": name, "q": q, "raw": "" if q else qty})
        return False
    key, merged = L["key"], False
    new_key = name_key(name)
    if name != L["name"]:
        if new_key != key:
            exists = any(not x["extra"] and x["key"] == resolve_key(state, new_key) and x["key"] != key for x in build_combo(state))
            C["alias"].pop(new_key, None)  # nowa nazwa staje się główną (bez pętli przy powrocie do starej nazwy)
            C["alias"][key] = new_key
            e = C["edits"].pop(key, None)
            if exists:
                merged = True
                C["edits"].get(new_key, {}).pop("hidden", None)
            elif e:
                C["edits"][new_key] = e
            key = new_key
        C["names"][key] = name
    e = C["edits"].setdefault(key, {})
    if not merged:
        if not qty:
            for f in ("manual", "q", "raw"):
                e.pop(f, None)
        elif qty != L["qty"] or e.get("manual"):
            if qty != L["auto"]:
                q = parse_qty(qty)
                e.update({"manual": True, "q": q, "raw": "" if q else qty})
            else:
                for f in ("manual", "q", "raw"):
                    e.pop(f, None)
    if not e:
        C["edits"].pop(key, None)
    return merged


def hide_line(state: dict, key: str, hidden: bool) -> None:
    e = state["combo"]["edits"].setdefault(key, {})
    if hidden:
        e["hidden"] = True
    else:
        e.pop("hidden", None)
    if not e:
        state["combo"]["edits"].pop(key, None)


def combo_text(state: dict) -> str:
    """Łączona lista do skopiowania (bez kupionych i usuniętych)."""
    todo = [l for l in build_combo(state) if not l["hidden"] and not l["checked"]]
    head = "Zakupy: " + (", ".join(f"{r['name']} ({r['people']} os.)" for r in combo_recipes(state)) or "lista własna")
    out = [head]
    for g, ls in sorted_lines(state, todo):
        if g:
            out += ["", g.upper()]
        out += ["- " + l["name"] + (" — " + l["qty"] if l["qty"] else "") for l in ls]
    if not todo:
        out.append("(wszystko kupione)")
    return "\n".join(out)


def recipe_text(r: dict) -> str:
    todo = [i for i in r["items"] if not i["checked"]]
    body = "\n".join("- " + i["name"] + (" — " + qty_text(i, r) if qty_text(i, r) else "") for i in todo) or "(wszystko kupione)"
    return f"{r['name']} (na {r['people']} os.):\n{body}"
