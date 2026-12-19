"""Rozpoznawanie składników z wklejonego przepisu i formatowanie ilości.

Wierne przeniesienie logiki z przepisy/laczona-lista.html (JavaScript), tak aby
program na komputer i wersja w przeglądarce rozumiały przepisy tak samo.
Zgodność sprawdzają testy w tests/test_parity.py.
"""
from __future__ import annotations

import math
import re

# ---------------------------------------------------------------- jednostki

# forms: rozpoznawane zapisy; d: [1, 2–4, 5+, ułamek]; mul: przeliczenie na jednostkę bazową
UNITS: dict[str, dict] = {
    "g": {"forms": ["g", "gr", "gram", "gramy", "gramów", "gramow", "grama"], "d": ["g", "g", "g", "g"]},
    "dag": {"forms": ["dag", "dkg", "deko"], "base": "g", "mul": 10},
    "kg": {"forms": ["kg", "kilogram", "kilogramy", "kilogramów", "kilogramow", "kilograma", "kilo"], "base": "g", "mul": 1000},
    "ml": {"forms": ["ml", "mililitr", "mililitry", "mililitrów", "mililitrow", "mililitra"], "d": ["ml", "ml", "ml", "ml"]},
    "l": {"forms": ["l", "litr", "litry", "litrów", "litrow", "litra"], "base": "ml", "mul": 1000},
    "szklanka": {"forms": ["szklanka", "szklanki", "szklanek", "szkl"], "d": ["szklanka", "szklanki", "szklanek", "szklanki"]},
    "lyzeczka": {"forms": ["łyżeczka", "łyżeczki", "łyżeczek", "łyżeczkę", "lyzeczka", "lyzeczki", "lyzeczek", "łyżecz", "łyżeczk"], "d": ["łyżeczka", "łyżeczki", "łyżeczek", "łyżeczki"]},
    "lyzka": {"forms": ["łyżka", "łyżki", "łyżek", "łyżkę", "łyż", "lyzka", "lyzki", "lyzek", "lyz"], "d": ["łyżka", "łyżki", "łyżek", "łyżki"]},
    "szt": {"forms": ["szt", "sztuka", "sztuki", "sztuk", "sztukę"], "d": ["szt.", "szt.", "szt.", "szt."]},
    "zabek": {"forms": ["ząbek", "ząbki", "ząbków", "ząbka", "zabek", "zabki", "zabkow"], "d": ["ząbek", "ząbki", "ząbków", "ząbka"]},
    "peczek": {"forms": ["pęczek", "pęczki", "pęczków", "pęczka", "peczek", "peczki", "peczkow"], "d": ["pęczek", "pęczki", "pęczków", "pęczka"]},
    "opak": {"forms": ["opakowanie", "opakowania", "opakowań", "opak", "op"], "d": ["opak.", "opak.", "opak.", "opak."]},
    "puszka": {"forms": ["puszka", "puszki", "puszek", "puszkę"], "d": ["puszka", "puszki", "puszek", "puszki"]},
    "sloik": {"forms": ["słoik", "słoiki", "słoików", "słoika", "sloik", "sloiki"], "d": ["słoik", "słoiki", "słoików", "słoika"]},
    "garsc": {"forms": ["garść", "garście", "garści", "garsc"], "d": ["garść", "garście", "garści", "garści"]},
    "szczypta": {"forms": ["szczypta", "szczypty", "szczypt", "szczyptę"], "d": ["szczypta", "szczypty", "szczypt", "szczypty"]},
    "plaster": {"forms": ["plaster", "plastry", "plastrów", "plastra", "plasterek", "plasterki", "plasterków"], "d": ["plaster", "plastry", "plastrów", "plastra"]},
    "glowka": {"forms": ["główka", "główki", "główek", "główkę", "glowka", "glowki"], "d": ["główka", "główki", "główek", "główki"]},
    "kostka": {"forms": ["kostka", "kostki", "kostek", "kostkę"], "d": ["kostka", "kostki", "kostek", "kostki"]},
    "torebka": {"forms": ["torebka", "torebki", "torebek", "torebkę"], "d": ["torebka", "torebki", "torebek", "torebki"]},
    "kawalek": {"forms": ["kawałek", "kawałki", "kawałków", "kawałka", "kawalek"], "d": ["kawałek", "kawałki", "kawałków", "kawałka"]},
    "galazka": {"forms": ["gałązka", "gałązki", "gałązek", "galazka"], "d": ["gałązka", "gałązki", "gałązek", "gałązki"]},
    "kieliszek": {"forms": ["kieliszek", "kieliszki", "kieliszków", "kieliszka"], "d": ["kieliszek", "kieliszki", "kieliszków", "kieliszka"]},
    "but": {"forms": ["butelka", "butelki", "butelek", "butelkę"], "d": ["butelka", "butelki", "butelek", "butelki"]},
}
COUNTABLE = {"", "szt", "zabek", "peczek", "opak", "puszka", "sloik", "glowka", "kostka", "torebka", "kawalek", "galazka", "but", "plaster"}
FORM_TO_UNIT = {f: k for k, u in UNITS.items() for f in u["forms"]}

# JavaScript bez flagi „u”: \w i \b znają tylko litery ASCII – odtwarzamy to dokładnie.
W = "[A-Za-z0-9_]"
B = rf"(?:(?<={W})(?!{W})|(?<!{W})(?={W}))"

UNIT_SRC = "|".join(re.escape(f) for f in sorted(FORM_TO_UNIT, key=len, reverse=True))
FRAC = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 0.125}
NUM_SRC = r"(?:\d+\s+\d+\/\d+|\d+\/\d+|\d+(?:[.,]\d+)?\s?[½¼¾⅓⅔⅛]?|[½¼¾⅓⅔⅛])"
RANGE_SRC = "(" + NUM_SRC + r")(?:\s*[-–—]\s*(" + NUM_SRC + "))?"
APPROX_SRC = r"(?:(?:ok\.?|około|okolo|ca\.?|max\.?|min\.?)\s*)?"
AFTER_UNIT = r"\.?(?=[\s,;:()]|$)"
I = re.IGNORECASE
# ilość na początku: „500 g mięsa”, „2-3 ząbki czosnku”, „½ szklanki mleka”
LEAD_RE = re.compile("^" + APPROX_SRC + RANGE_SRC + r"\s*(?:(" + UNIT_SRC + ")" + AFTER_UNIT + r")?[\s,:–—-]*(.*)$", I)
# ilość na końcu: „kapusta kiszona – 1 kg”, „jajka: 3”, „cebula 2 szt. (duże)”
TRAIL_RE = re.compile(r"^(.+?)[\s:–—-]+" + APPROX_SRC + RANGE_SRC + r"\s*(?:(" + UNIT_SRC + r")\.?)?\s*(\([^)]*\))?\s*$", I)
# jednostka bez liczby na początku: „szczypta soli”, „łyżka cukru” (= 1)
UNIT_LEAD_SRC = "|".join(
    re.escape(f) for f in sorted((f for f in FORM_TO_UNIT if FORM_TO_UNIT[f] not in ("g", "ml", "dag", "kg", "l") and len(f) > 3), key=len, reverse=True)
)
UNIT_LEAD_RE = re.compile("^(" + UNIT_LEAD_SRC + r")\s+(.+)$", I)
# samo pole ilości: „1,5 kg”, „2 łyżki”
QTY_RE = re.compile("^" + APPROX_SRC + RANGE_SRC + r"\s*(?:(" + UNIT_SRC + ")" + AFTER_UNIT + r")?\s*(.*)$", I)


def js_round(x: float) -> float:
    """Math.round z JavaScriptu (połówki w górę)."""
    return math.floor(x + 0.5)


def parse_num(s: str | None) -> float | None:
    if s is None:
        return None
    s = s.strip()
    m = re.match(r"^(\d+)\s+(\d+)\/(\d+)$", s)
    if m:
        return int(m[1]) + int(m[2]) / int(m[3])
    m = re.match(r"^(\d+)\/(\d+)$", s)
    if m:
        return int(m[1]) / int(m[2]) if int(m[2]) > 0 else None
    m = re.match(r"^(\d+(?:[.,]\d+)?)?\s?([½¼¾⅓⅔⅛])?$", s)
    if m and (m[1] or m[2]):
        return (float(m[1].replace(",", ".")) if m[1] else 0) + (FRAC[m[2]] if m[2] else 0)
    return None


def make_q(n1, n2, unit_form, extra) -> dict | None:
    """Obiekt ilości {amount, max, unit, extra} w jednostkach bazowych (g, ml, ...)."""
    amount = parse_num(n1)
    mx = parse_num(n2) if n2 else None
    if amount is None:
        return None
    unit = (FORM_TO_UNIT.get(unit_form.lower()) or "") if unit_form else ""
    u = UNITS.get(unit)
    if u and u.get("base"):
        amount *= u["mul"]
        if mx is not None:
            mx *= u["mul"]
        unit = u["base"]
    return {"amount": amount, "max": mx, "unit": unit, "extra": (extra or "").strip()}


def parse_qty(text: str | None) -> dict | None:
    """Tekst z pola „ilość”. None, gdy nie ma liczby (wtedy tekst zostaje dosłownie)."""
    t = (text or "").strip()
    if not t:
        return None
    m = QTY_RE.match(t)
    if not m:
        return None
    return make_q(m[1], m[2], m[3], m[4])


def plural(n: float, forms: list[str]) -> str:
    if abs(n - round(n)) > 1e-9:
        return forms[3]
    n = int(round(n))
    if n == 1:
        return forms[0]
    d, h = n % 10, n % 100
    if 2 <= d <= 4 and (h < 12 or h > 14):
        return forms[1]
    return forms[2]


def js_num_str(v: float) -> str:
    """String(liczba) z JavaScriptu: 3 → „3”, 1.05 → „1.05”."""
    if v == int(v):
        return str(int(v))
    return repr(float(v))


def fmt_num(n: float) -> str:
    return js_num_str(js_round(n * 100) / 100).replace(".", ",")


def round_for(v: float, unit: str, scaled: bool) -> float:
    if not scaled:
        return v
    if unit in ("g", "ml"):
        if v < 10:
            return max(0.5, js_round(v * 2) / 2)
        if v < 100:
            return js_round(v)
        if v < 1000:
            return js_round(v / 5) * 5
        return js_round(v / 10) * 10
    if unit in COUNTABLE:
        return max(1, math.ceil(v - 1e-9))  # kupuje się w całości
    return max(0.5, js_round(v * 2) / 2)  # łyżki, szklanki, szczypty: do połówki


def format_q(q: dict | None, factor: float = 1, force: bool = False) -> str:
    """Tekst ilości po przeliczeniu (factor = osoby / porcje przepisu); force = zaokrąglij także sumy."""
    if not q or q.get("amount") is None:
        return q.get("extra") or "" if q else ""
    scaled = force or abs(factor - 1) > 1e-9
    a = round_for(q["amount"] * factor, q["unit"], scaled)
    b = round_for(q["max"] * factor, q["unit"], scaled) if q.get("max") is not None else None
    word = ""
    if q["unit"] in ("g", "ml"):
        if (b if b is not None else a) >= 1000:
            a /= 1000
            if b is not None:
                b /= 1000
            word = "kg" if q["unit"] == "g" else "l"
        else:
            word = q["unit"]
    elif q["unit"]:
        word = plural(b if b is not None else a, UNITS[q["unit"]]["d"])
    s = fmt_num(a) + ("–" + fmt_num(b) if b is not None and b != a else "")
    if word:
        s += " " + word
    if q.get("extra"):
        s += " " + q["extra"]
    return s


# ---------------------------------------------------------------- parser przepisu

NOTE_RE = re.compile(r"\s*[,;(]?\s*" + B + r"(do smaku|wg uznania|według uznania|opcjonalnie|do dekoracji|do posypania|do podania|do smażenia|do natłuszczenia)" + B + r"\)?\s*", I)
START_RE = re.compile(r"^(lista\s+)?(potrzebne\s+)?(składniki|skladniki|składników|ingredients)" + B, I)
STOP_RE = re.compile(r"^(sposób przygotowania|sposob przygotowania|przygotowanie|wykonanie|instrukcj[aei]|kroki|krok \d|przepis krok|jak (to )?zrobić|preparation|method|directions|smacznego|uwagi|wskazówki|porady)" + B, I)
META_RE = re.compile(r"^(czas( przygotowania| gotowania| pieczenia)?|kalorie|kcal|trudność|trudnosc|poziom( trudności)?|kategoria|kuchnia|autor|źródło|zrodlo|tagi|wartości odżywcze)" + B, I)
SERV_RES = [
    re.compile(r"(?:porcje|porcji|liczba porcji|ilość porcji|ilosc porcji|porcja|serves|wydajność)\s*[:\-–]?\s*(?:na\s*)?(\d+)(?:\s*[-–]\s*(\d+))?", I),
    re.compile(r"(\d+)(?:\s*[-–]\s*(\d+))?\s*(?:porcj" + W + r"*|osób|osob|osoby|os\.)", I),
]
URL_RE = re.compile(r"(https?:\/\/\S+|www\.\S+)", I)
TITLE_SERV_RE = re.compile(r"\s*[-–—:,(]?\s*(dla|na)?\s*\d+(\s*[-–]\s*\d+)?\s*(porcj" + W + r"*|osób|osob|osoby|os\.)\)?\s*$", I)


def find_servings(line: str) -> int | None:
    for rx in SERV_RES:
        m = rx.search(line)
        if m:
            n = int(m[1])
            if 0 < n < 1000:
                return n
    return None


def word_count(s: str) -> int:
    return len([w for w in re.split(r"\s+", s) if w])


def capitalize(s: str) -> str:
    s = s.strip()
    return s[0].upper() + s[1:] if s else s


def clean_name(s: str) -> str:
    s = re.sub(r"^(stołow" + W + "*|stolow" + W + "*|płask" + W + "*|plask" + W + "*|czubat" + W + "*|kopiast" + W + r"*)\s+", "", s, count=1, flags=I)
    s = re.sub(r"^(x|×)\s+", "", s, count=1, flags=I)
    s = re.sub(r"[\s,;:.–—-]+$", "", s, count=1)
    s = re.sub(r"^[\s,;:–—-]+", "", s, count=1)
    return s.strip()


def parse_ingredient_line(line: str) -> dict | None:
    """Jedna linia → {name, q, raw} albo None."""
    s = re.sub(r"^[\s\-–—*•·▪●◦○□☐✓✔+>]+", "", line, count=1)
    s = re.sub(r"^\d{1,2}[.)]\s+(?=\D)", "", s, count=1).strip()
    if not s:
        return None
    note = ""
    nm = NOTE_RE.search(s)
    if nm:
        note = nm[1].lower()
        s = (s[: nm.start()] + " " + s[nm.end():]).strip()
    s = re.sub(r"\s{2,}", " ", s)
    s = re.sub(r"[,;]+$", "", s, count=1).strip()
    if not s:
        return None

    m = LEAD_RE.match(s)
    if m and clean_name(m[4] or ""):
        name = clean_name(m[4])
        if word_count(name) > 9:
            return None  # to raczej zdanie z instrukcji
        return {"name": capitalize(name), "q": make_q(m[1], m[2], m[3], note), "raw": ""}
    m = UNIT_LEAD_RE.match(s)
    if m and word_count(m[2]) <= 5:
        return {"name": capitalize(clean_name(m[2])), "q": make_q("1", None, m[1], note), "raw": ""}
    m = TRAIL_RE.match(s)
    if m and not re.search(B + r"(typ|typu|nr)\s*$", m[1], I):
        name = clean_name(m[1]) + (" " + m[5] if m[5] else "")
        if word_count(name) <= 7:
            return {"name": capitalize(name), "q": make_q(m[2], m[3], m[4], note), "raw": ""}
    # sama nazwa składnika — odrzuć zdania (instrukcje, opisy)
    wc = word_count(s)
    if wc > 7 or (re.search(r"[.!?]$", s) and wc > 3) or len(s) > 70:
        return None
    return {"name": capitalize(re.sub(r"\.$", "", s, count=1)), "q": None, "raw": note}


# Opis przygotowania: zdania zamiast pozycji listy („Mięso pokroić w kostkę i obsmażyć.”)
def clean_step(s: str) -> str:
    s = re.sub(r"^[\s\-–—*•·▪●◦○]+", "", s, count=1)
    return re.sub(r"^(krok\s*)?\d{1,2}\s*[.):]\s*", "", s, count=1, flags=I).strip()


def looks_like_sentence(s: str) -> bool:
    wc = word_count(s)
    if wc > 12 or re.search(r"[.!?]\s+[A-ZĄĆĘŁŃÓŚŹŻ]", s):
        return True
    if re.search(r"[.!?]$", s) and wc >= 4:
        m = LEAD_RE.match(s)
        return not (m and m[3] and wc <= 8)  # „500 g mąki typ 450.” to nadal składnik
    return False


def parse_recipe(text: str) -> dict:
    out = {"title": "", "servings": None, "items": [], "steps": [], "onlyUrl": False, "hadUrl": False}

    def add_step(t: str) -> None:
        t = capitalize(clean_step(t))
        if t and not re.match(r"^smacznego", t, I):
            out["steps"].append(t)

    out["hadUrl"] = bool(URL_RE.search(text))
    without_urls = URL_RE.sub("", text).strip()
    if out["hadUrl"] and len(re.sub(r"\s+", "", without_urls)) < 15:
        out["onlyUrl"] = True
        return out

    lines = [l.replace("\u00a0", " ").strip() for l in re.split(r"\r?\n", text)]
    has_start = any(START_RE.search(l) for l in lines)
    capture = not has_start
    first_text = True
    group = ""
    in_steps = False  # po nagłówku „Przygotowanie”, „Sposób przygotowania”…

    for raw in lines:
        if not raw:
            continue
        if URL_RE.search(raw):
            continue
        plain = re.sub(r"^[#*\s]+|[*\s]+$", "", raw)
        serv = find_servings(plain)

        if START_RE.search(plain):
            if serv and not out["servings"]:
                out["servings"] = serv
            capture, first_text, group, in_steps = True, False, "", False
            after = ":".join(plain.split(":")[1:]).strip()
            if after and not find_servings(after):
                for p in re.split(r"[;,](?![^(]*\))", after):
                    it = parse_ingredient_line(p)
                    if it:
                        it["group"] = ""
                        out["items"].append(it)
            continue
        if STOP_RE.search(plain):
            capture, first_text = False, False
            in_steps = not re.match(r"^smacznego", plain, I)
            i = plain.find(":")
            after = plain[i + 1:].strip() if i >= 0 else ""
            if word_count(plain) > 6:
                add_step(after or plain)
            elif after and in_steps:
                add_step(after)
            continue
        lead = LEAD_RE.match(plain)
        if serv and word_count(plain) <= 8 and not (lead and lead[3]):  # „Porcje: 6”, „Na 4 osoby”
            if not out["servings"]:
                out["servings"] = serv
            if first_text and not out["title"]:  # „Gulasz (4 porcje)” → tytuł „Gulasz”
                t = TITLE_SERV_RE.sub("", plain, count=1).strip()
                if len(t) >= 3 and not re.match(r"^(porcj|liczba|ilość|ilosc|wydajność|serves)", t, I):
                    out["title"] = t
            first_text = False
            continue
        if META_RE.search(plain):
            first_text = False
            continue

        # tytuł: pierwsza krótka linia przed listą składników, bez ilości
        if first_text:
            first_text = False
            if has_start and not capture and len(plain) <= 80:
                out["title"] = re.sub(r"[:.]$", "", plain, count=1)
                continue
            if (not has_start and len(plain) <= 60 and not re.match(r"^[\s\-–—*•]", raw)
                    and not LEAD_RE.match(plain) and not TRAIL_RE.match(plain) and word_count(plain) <= 6):
                out["title"] = re.sub(r"[:.]$", "", plain, count=1)
                continue
        if not capture:
            if in_steps:
                add_step(plain)
            continue
        if re.search(r":$", plain) and not re.search(r"\d", plain):  # podsekcja, np. „Na sos:”
            group = capitalize(re.sub(r":$", "", plain, count=1))
            continue
        it = None if looks_like_sentence(plain) else parse_ingredient_line(plain)
        if it:
            it["group"] = group
            out["items"].append(it)
        else:
            add_step(plain)  # zdanie = opis przygotowania
    return out
