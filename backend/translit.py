import re
from typing import Optional

OFFICIAL_APOSTROPHE = "\u02BC"  # ʼ
OKINA = "\u02BB"  # ʻ

APOSTROPHE_CHARS = set("'\u2018\u2019\u02BB\u02BC`\u02B9\u02CA\u02CB\u2032\u00B4")
APOSTROPHE_CLASS = r"[\x27\u2018\u2019\u02BB\u02BC\u0060\u02B9\u02CA\u02CB\u2032\u00B4]"
APOSTROPHE_RE = re.compile(APOSTROPHE_CLASS)

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
CYRILLIC_UPPER_SET = set("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯЎҚҒҲ")
CYRILLIC_VOWEL_SET = set("АЕЁИОУЎЭЮЯЫаеёиоуўэюяы")
LATIN_UPPER_SET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZÇÖĞŞ")
LATIN_2026_MARKERS = set("ÖöĞğŞşÇç")
LATIN_VOWEL_2026_SET = set("aeiouöAEIOUÖ")
LATIN_ALPHA_RE = re.compile(r"[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]")

CYR_SINGLE = {
    "а": "a", "А": "A",
    "б": "b", "Б": "B",
    "в": "v", "В": "V",
    "г": "g", "Г": "G",
    "д": "d", "Д": "D",
    "ж": "j", "Ж": "J",
    "з": "z", "З": "Z",
    "и": "i", "И": "I",
    "й": "y", "Й": "Y",
    "к": "k", "К": "K",
    "л": "l", "Л": "L",
    "м": "m", "М": "M",
    "н": "n", "Н": "N",
    "о": "o", "О": "O",
    "п": "p", "П": "P",
    "р": "r", "Р": "R",
    "с": "s", "С": "S",
    "т": "t", "Т": "T",
    "у": "u", "У": "U",
    "ф": "f", "Ф": "F",
    "х": "x", "Х": "X",
    "э": "e", "Э": "E",
    "қ": "q", "Қ": "Q",
    "ҳ": "h", "Ҳ": "H",
    "ы": "i", "Ы": "I",
}

LAT2026_TO_CYR_SINGLE = {
    "a": "а", "A": "А",
    "b": "б", "B": "Б",
    "d": "д", "D": "Д",
    "f": "ф", "F": "Ф",
    "g": "г", "G": "Г",
    "ğ": "ғ", "Ğ": "Ғ",
    "h": "ҳ", "H": "Ҳ",
    "i": "и", "I": "И",
    "j": "ж", "J": "Ж",
    "k": "к", "K": "К",
    "l": "л", "L": "Л",
    "m": "м", "M": "М",
    "n": "н", "N": "Н",
    "o": "о", "O": "О",
    "ö": "ў", "Ö": "Ў",
    "p": "п", "P": "П",
    "q": "қ", "Q": "Қ",
    "r": "р", "R": "Р",
    "s": "с", "S": "С",
    "ş": "ш", "Ş": "Ш",
    "ç": "ч", "Ç": "Ч",
    "t": "т", "T": "Т",
    "u": "у", "U": "У",
    "v": "в", "V": "В",
    "x": "х", "X": "Х",
    "y": "й", "Y": "Й",
    "z": "з", "Z": "З",
    "c": "ц", "C": "Ц",
}

LAT_TO_CYR_STEMS = [
    ("möjiza", "мўъжиза"),
    ("mötadil", "мўътадил"),
    ("mötabar", "мўътабар"),
    ("kompyuter", "компьютер"),
    ("subyekt", "субъект"),
    ("obyekt", "объект"),
    ("podyezd", "подъезд"),
    ("syezd", "съезд"),
    ("adyutant", "адъютант"),
    ("inyeksiya", "инъекция"),
    ("obyom", "объём"),
    ("karyera", "карьера"),
    ("premyera", "премьера"),
    ("interyer", "интерьер"),
    ("baryer", "барьер"),
    ("kuryer", "курьер"),
    ("batalyon", "батальон"),
    ("bulyon", "бульон"),
    ("medalyon", "медальон"),
    ("pavilyon", "павильон"),
    ("poçtalyon", "почтальон"),
    ("kanyon", "каньон"),
    ("losyon", "лосьон"),
    ("albom", "альбом"),
    ("sentabr", "сентабр"),
    ("oktabr", "октабр"),
    ("budjet", "буджет"),
    ("mayor", "майор"),
    ("rayon", "район"),
    ("yoga", "йога"),
    ("yod", "ёд"),
    ("nyu-york", "нью-йорк"),
    ("matritsa", "матрица"),
    ("tablitsa", "таблица"),
    ("bolnitsa", "больница"),
    ("granitsa", "граница"),
    ("teplitsa", "теплица"),
    ("gostinitsa", "гостиница"),
    ("edinitsa", "единица"),
    ("litsenziya", "лицензия"),
    ("pitsa", "пицца"),
    ("ritsar", "рицар"),
]

PROTECTED_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"')\]}]+|[a-zA-Z0-9._%+-]+@[^\s<>\"')\]}]+"
)

LAT1995_TOKEN_RE = re.compile(
    r"([\x27\u2018])?([A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]+(?:"
    + APOSTROPHE_CLASS
    + r"+[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]*)*)"
)

LAT2026_WORD_RE = re.compile(
    r"[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]+(?:"
    + APOSTROPHE_CLASS
    + r"[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]+)*"
)

INTERNAL_APOS_2026_RE = re.compile(
    r"([A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F])"
    + APOSTROPHE_CLASS
    + r"([A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F])"
)

TS_BORROWED_RE = re.compile(r"^(?:iy|io|in|it|id|ik|ia|iu|ey|er|en|es|ez|el|ep|et|al|ul)")


def detect_script(text: str) -> str:
    if not text:
        return "latin1995"
    sample = text[:20000]
    cyr_count = 0
    lat_count = 0
    lat2026_count = 0
    for ch in sample:
        code = ord(ch)
        if 0x0400 <= code <= 0x04FF:
            cyr_count += 1
        elif (65 <= code <= 90) or (97 <= code <= 122):
            lat_count += 1
        elif ch in LATIN_2026_MARKERS:
            lat2026_count += 1
            lat_count += 1
    if cyr_count > lat_count and cyr_count > 0:
        return "cyrillic"
    if lat2026_count > 0:
        return "latin2026"
    return "latin1995"


def _is_cyr_letter(ch: str) -> bool:
    return bool(ch) and (0x0400 <= ord(ch) <= 0x04FF)


def _is_word_upper_context(s: str, idx: int, upper_set: set) -> bool:
    prev = s[idx - 1] if idx > 0 else ""
    nxt = s[idx + 1] if idx + 1 < len(s) else ""
    return (prev in upper_set) or (nxt in upper_set)


def _apply_digraph_case(lower_pair: str, is_current_upper: bool, is_all_caps: bool) -> str:
    if not is_current_upper:
        return lower_pair
    if is_all_caps:
        return lower_pair.upper()
    return lower_pair[0].upper() + lower_pair[1:]


def _apply_stem_case(original_prefix: str, cyr_stem: str) -> str:
    if not original_prefix or original_prefix[0] not in LATIN_UPPER_SET:
        return cyr_stem
    alpha_count = 0
    all_upper = True
    for c in original_prefix:
        if LATIN_ALPHA_RE.match(c):
            alpha_count += 1
            if c not in LATIN_UPPER_SET:
                all_upper = False
                break
    if alpha_count > 1 and all_upper:
        return cyr_stem.upper()
    return cyr_stem[0].upper() + cyr_stem[1:]


def _cyrillic_to_latin(text: str, target_script: str, apostrophe: str) -> str:
    is_2026 = target_script == "latin2026"
    out = []
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        lower = ch.lower()
        prev = text[i - 1] if i > 0 else ""
        nxt = text[i + 1] if i + 1 < n else ""

        if lower == "ў" and nxt.lower() == "ъ" and prev.lower() in ("м", "с"):
            upper_o = ch in CYRILLIC_UPPER_SET
            if is_2026:
                out.append("Ö" if upper_o else "ö")
            else:
                out.append(("O" if upper_o else "o") + OKINA)
            i += 2
            continue

        if lower == "с" and nxt.lower() == "ҳ":
            out.append("S" if ch in CYRILLIC_UPPER_SET else "s")
            out.append(apostrophe)
            out.append("H" if nxt in CYRILLIC_UPPER_SET else "h")
            i += 2
            continue

        if lower == "ь" and nxt.lower() == "о":
            nxt_upper = nxt in CYRILLIC_UPPER_SET
            caps = nxt_upper and _is_word_upper_context(text, i + 1, CYRILLIC_UPPER_SET)
            out.append(_apply_digraph_case("yo", nxt_upper, caps))
            i += 2
            continue

        if lower in ("ъ", "ь") and nxt.lower() in ("е", "ё", "ю", "я"):
            i += 1
            continue

        if lower == "ъ":
            out.append(apostrophe)
            i += 1
            continue
        if lower == "ь":
            i += 1
            continue

        if lower == "е":
            is_upper_e = ch in CYRILLIC_UPPER_SET
            after_start_or_vowel = (not _is_cyr_letter(prev)) or (prev in CYRILLIC_VOWEL_SET) or (prev.lower() in ("ъ", "ь"))
            if after_start_or_vowel:
                caps_e = is_upper_e and _is_word_upper_context(text, i, CYRILLIC_UPPER_SET)
                out.append(_apply_digraph_case("ye", is_upper_e, caps_e))
            else:
                out.append("E" if is_upper_e else "e")
            i += 1
            continue

        if lower == "ц":
            is_upper_ts = ch in CYRILLIC_UPPER_SET
            if prev in CYRILLIC_VOWEL_SET:
                caps_ts = is_upper_ts and _is_word_upper_context(text, i, CYRILLIC_UPPER_SET)
                out.append(_apply_digraph_case("ts", is_upper_ts, caps_ts))
            else:
                out.append("S" if is_upper_ts else "s")
            i += 1
            continue

        if lower in ("ё", "ю", "я"):
            is_upper_y = ch in CYRILLIC_UPPER_SET
            caps_y = is_upper_y and _is_word_upper_context(text, i, CYRILLIC_UPPER_SET)
            pair = "yo" if lower == "ё" else ("yu" if lower == "ю" else "ya")
            out.append(_apply_digraph_case(pair, is_upper_y, caps_y))
            i += 1
            continue

        if lower in ("ш", "щ"):
            is_upper_sh = ch in CYRILLIC_UPPER_SET
            if is_2026:
                out.append("Ş" if is_upper_sh else "ş")
            else:
                caps_sh = is_upper_sh and _is_word_upper_context(text, i, CYRILLIC_UPPER_SET)
                out.append(_apply_digraph_case("sh", is_upper_sh, caps_sh))
            i += 1
            continue

        if lower == "ч":
            is_upper_ch = ch in CYRILLIC_UPPER_SET
            if is_2026:
                out.append("Ç" if is_upper_ch else "ç")
            else:
                caps_ch = is_upper_ch and _is_word_upper_context(text, i, CYRILLIC_UPPER_SET)
                out.append(_apply_digraph_case("ch", is_upper_ch, caps_ch))
            i += 1
            continue

        if lower == "ў":
            is_upper_o = ch in CYRILLIC_UPPER_SET
            if is_2026:
                out.append("Ö" if is_upper_o else "ö")
            else:
                out.append(("O" if is_upper_o else "o") + OKINA)
            i += 1
            continue

        if lower == "ғ":
            is_upper_g = ch in CYRILLIC_UPPER_SET
            if is_2026:
                out.append("Ğ" if is_upper_g else "ğ")
            else:
                out.append(("G" if is_upper_g else "g") + OKINA)
            i += 1
            continue

        out.append(CYR_SINGLE.get(ch, ch))
        i += 1

    return "".join(out)


def _convert_lat1995_token_to_2026(token: str, apostrophe: str) -> str:
    out = []
    n = len(token)
    i = 0
    while i < n:
        ch = token[i]
        nxt = token[i + 1] if i + 1 < n else ""
        if ch in ("O", "o", "G", "g") and nxt in APOSTROPHE_CHARS:
            if ch == "O":
                out.append("Ö")
            elif ch == "o":
                out.append("ö")
            elif ch == "G":
                out.append("Ğ")
            else:
                out.append("ğ")
            i += 2
            continue
        if ch in ("S", "s") and nxt in ("H", "h"):
            out.append("Ş" if ch == "S" else "ş")
            i += 2
            continue
        if ch in ("C", "c") and nxt in ("H", "h"):
            out.append("Ç" if ch == "C" else "ç")
            i += 2
            continue
        if ch in APOSTROPHE_CHARS:
            out.append(apostrophe)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _latin1995_to_2026(text: str, apostrophe: str) -> str:
    def _repl(match: re.Match) -> str:
        leading_quote = match.group(1) or ""
        core = match.group(2)
        trailing_quote = ""
        if leading_quote and len(core) >= 2:
            last_char = core[-1]
            if (leading_quote == "'" and last_char == "'") or (leading_quote == "\u2018" and last_char == "\u2019"):
                trailing_quote = last_char
                core = core[:-1]
        return leading_quote + _convert_lat1995_token_to_2026(core, apostrophe) + trailing_quote

    return LAT1995_TOKEN_RE.sub(_repl, text)


def _latin2026_to_1995(text: str, apostrophe: str) -> str:
    out = []
    n = len(text)
    for i, ch in enumerate(text):
        if ch == "Ö":
            out.append("O" + OKINA)
        elif ch == "ö":
            out.append("o" + OKINA)
        elif ch == "Ğ":
            out.append("G" + OKINA)
        elif ch == "ğ":
            out.append("g" + OKINA)
        elif ch == "Ş":
            out.append("SH" if _is_word_upper_context(text, i, LATIN_UPPER_SET) else "Sh")
        elif ch == "ş":
            out.append("sh")
        elif ch == "Ç":
            out.append("CH" if _is_word_upper_context(text, i, LATIN_UPPER_SET) else "Ch")
        elif ch == "ç":
            out.append("ch")
        elif ch in APOSTROPHE_CHARS:
            prev = text[i - 1] if i > 0 else ""
            nxt = text[i + 1] if i + 1 < n else ""
            if prev and nxt and LATIN_ALPHA_RE.match(prev) and LATIN_ALPHA_RE.match(nxt):
                out.append(apostrophe)
            else:
                out.append(ch)
        else:
            out.append(ch)
    return "".join(out)


def _should_convert_ts_to_tse(word_lower: str, idx: int) -> bool:
    if idx == 0 or word_lower[idx - 1] not in LATIN_VOWEL_2026_SET:
        return False
    return bool(TS_BORROWED_RE.match(word_lower[idx + 2:]))


def _convert_lat2026_word_to_cyrillic(word: str) -> str:
    lower_word = APOSTROPHE_RE.sub(OFFICIAL_APOSTROPHE, word.lower())
    out = []
    i = 0

    for stem, cyr_stem in LAT_TO_CYR_STEMS:
        if lower_word.startswith(stem):
            out.append(_apply_stem_case(word[:len(stem)], cyr_stem))
            i = len(stem)
            break

    n = len(word)
    while i < n:
        ch = word[i]
        l0 = ch.lower()
        n1 = word[i + 1] if i + 1 < n else ""
        l1 = n1.lower()
        n2 = word[i + 2] if i + 2 < n else ""
        l2 = n2.lower()
        prev = word[i - 1] if i > 0 else ""

        if l0 == "s" and (n1 in APOSTROPHE_CHARS) and l2 == "h":
            out.append("С" if ch in LATIN_UPPER_SET else "с")
            out.append("Ҳ" if n2 in LATIN_UPPER_SET else "ҳ")
            i += 3
            continue

        if l0 == "y" and l1 == "ö":
            out.append("Й" if ch in LATIN_UPPER_SET else "й")
            out.append("Ў" if n1 in LATIN_UPPER_SET else "ў")
            i += 2
            continue

        if l0 == "y" and l1 == "e":
            if i == 0 or prev in LATIN_VOWEL_2026_SET:
                out.append("Е" if ch in LATIN_UPPER_SET else "е")
                i += 2
                continue

        if l0 == "y" and l1 in ("o", "u", "a"):
            is_y_upper = ch in LATIN_UPPER_SET
            if l1 == "o":
                out.append("Ё" if is_y_upper else "ё")
            elif l1 == "u":
                out.append("Ю" if is_y_upper else "ю")
            else:
                out.append("Я" if is_y_upper else "я")
            i += 2
            continue

        if l0 == "t" and l1 == "s":
            if _should_convert_ts_to_tse(lower_word, i):
                out.append("Ц" if ch in LATIN_UPPER_SET else "ц")
                i += 2
                continue

        if l0 == "e":
            if i == 0 or prev in LATIN_VOWEL_2026_SET:
                out.append("Э" if ch in LATIN_UPPER_SET else "э")
            else:
                out.append("Е" if ch in LATIN_UPPER_SET else "е")
            i += 1
            continue

        if ch in APOSTROPHE_CHARS:
            out.append("ъ")
            i += 1
            continue

        out.append(LAT2026_TO_CYR_SINGLE.get(ch, ch))
        i += 1

    return "".join(out)


def _normalize_apostrophes_2026(text: str, apostrophe: str) -> str:
    return INTERNAL_APOS_2026_RE.sub(r"\1" + apostrophe + r"\2", text)


def _latin_to_cyrillic(text: str, source_script: str, apostrophe: str) -> str:
    normalized = (
        _normalize_apostrophes_2026(text, apostrophe)
        if source_script == "latin2026"
        else _latin1995_to_2026(text, apostrophe)
    )
    return LAT2026_WORD_RE.sub(lambda m: _convert_lat2026_word_to_cyrillic(m.group(0)), normalized)


def _convert_segment(text: str, source_script: str, target_script: str, apostrophe: str) -> str:
    if not text:
        return ""
    if source_script == target_script:
        if source_script == "latin2026":
            return _normalize_apostrophes_2026(text, apostrophe)
        if source_script == "latin1995":
            return _latin2026_to_1995(_latin1995_to_2026(text, apostrophe), apostrophe)
        return text

    if source_script == "cyrillic" and target_script in ("latin1995", "latin2026"):
        return _cyrillic_to_latin(text, target_script, apostrophe)
    if source_script == "latin1995" and target_script == "latin2026":
        return _latin1995_to_2026(text, apostrophe)
    if source_script == "latin2026" and target_script == "latin1995":
        return _latin2026_to_1995(text, apostrophe)
    if source_script in ("latin1995", "latin2026") and target_script == "cyrillic":
        return _latin_to_cyrillic(text, source_script, apostrophe)
    return text


def convert(
    text: str,
    from_script: Optional[str] = "auto",
    to_script: str = "latin2026",
    apostrophe: str = OFFICIAL_APOSTROPHE,
    preserve_urls: bool = True,
    detected_from: Optional[str] = None,
) -> str:
    if not text:
        return ""
    apos = "'" if apostrophe == "'" else OFFICIAL_APOSTROPHE
    source_script = detected_from or (detect_script(text) if (not from_script or from_script == "auto") else from_script)

    if not preserve_urls:
        return _convert_segment(text, source_script, to_script, apos)

    out = []
    last_idx = 0
    for m in PROTECTED_RE.finditer(text):
        if m.start() > last_idx:
            out.append(_convert_segment(text[last_idx:m.start()], source_script, to_script, apos))
        out.append(m.group(0))
        last_idx = m.end()
    if last_idx == 0:
        return _convert_segment(text, source_script, to_script, apos)
    if last_idx < len(text):
        out.append(_convert_segment(text[last_idx:], source_script, to_script, apos))
    return "".join(out)
