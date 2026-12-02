import os
import re
import sqlite3
import subprocess
import threading
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from translit import OFFICIAL_APOSTROPHE, OKINA, convert, detect_script

DICTS_DIR = Path(os.environ.get("ALIFBO_DICTS_DIR", "/home/gvazar/uzbek-alifbo/dicts"))
ARCHIVE_DIR = Path(os.environ.get("ALIFBO_ARCHIVE_DIR", "/home/gvazar/alifbo-archive"))
SPELL_DB_PATH = Path(os.environ.get("ALIFBO_SPELL_DB", str(ARCHIVE_DIR / "spell_custom.db")))

LAT_DICT = DICTS_DIR / "uz_UZ"
CYR_DICT = DICTS_DIR / "uz_UZ_Cyrl"

APOSTROPHE_SET = set("'\u2018\u2019\u02BB\u02BC`\u02B9\u02CA\u02CB\u2032\u00B4")
PROTECTED_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"')\]}]+|[a-zA-Z0-9._%+-]+@[^\s<>\"')\]}]+"
)

CYR_WORD_RE = re.compile(r"[А-ЯЁЎҚҒҲа-яёўқғҳ]+(?:-[А-ЯЁЎҚҒҲа-яёўқғҳ]+)*")
LAT_WORD_RE = re.compile(
    r"[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]+"
    r"(?:['\u2018\u2019\u02BB\u02BC\u0060\u02B9\u02CA\u02CB\u2032\u00B4\-]"
    r"[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]*)*"
)

LATIN_1995_DIGRAPH_RE = re.compile(
    r"(?:[OoGg]['\u2018\u2019\u02BB\u02BC`\u2032]|[Ss][Hh]|[Cc][Hh])"
)

_CACHE_LIMIT = 50000
_DB_LOCK = threading.RLock()
_CUSTOM_WORDS: Optional[Set[str]] = None

DEFAULT_MODERN_WORDS = {
    "pdf", "docx", "txt", "json", "jsonl", "csv", "zip", "api", "url", "email",
    "online", "onlayn", "oflayn", "fintex", "startap", "servis", "hubservis",
    "brauzer", "server", "fayl", "fayllar", "faylni", "faylning", "fayllarni",
    "klik", "telegram", "bot", "domen", "veb", "sayt", "sayti", "saytda",
}


class _HunspellPipe:
    def __init__(self, dict_path: Path):
        self.dict_path = dict_path
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._cache: OrderedDict[str, Tuple[bool, List[str]]] = OrderedDict()

    def _ensure_proc(self) -> subprocess.Popen:
        if self._proc is None or self._proc.poll() is not None:
            env = os.environ.copy()
            env["LC_ALL"] = "C.UTF-8"
            env["LANG"] = "C.UTF-8"
            self._proc = subprocess.Popen(
                ["hunspell", "-i", "utf-8", "-a", "-d", str(self.dict_path)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )
            # Consume banner line
            if self._proc.stdout:
                self._proc.stdout.readline()
        return self._proc

    def check_words(self, words: List[str]) -> Dict[str, Tuple[bool, List[str]]]:
        results: Dict[str, Tuple[bool, List[str]]] = {}
        missing: List[str] = []

        with self._lock:
            for w in words:
                if w in self._cache:
                    self._cache.move_to_end(w)
                    results[w] = self._cache[w]
                elif w not in results:
                    missing.append(w)

            if missing:
                unique_missing = list(dict.fromkeys(missing))
                proc = self._ensure_proc()
                for w in unique_missing:
                    assert proc.stdin is not None and proc.stdout is not None
                    try:
                        proc.stdin.write(f"^{w}\n")
                        proc.stdin.flush()
                    except BrokenPipeError:
                        self._proc = None
                        proc = self._ensure_proc()
                        assert proc.stdin is not None and proc.stdout is not None
                        proc.stdin.write(f"^{w}\n")
                        proc.stdin.flush()

                    ok = True
                    suggs: List[str] = []
                    while True:
                        line = proc.stdout.readline()
                        if not line:
                            break
                        stripped = line.rstrip("\r\n")
                        if stripped == "":
                            break
                        if stripped[0] in ("*", "+", "-"):
                            continue
                        if stripped[0] == "&":
                            ok = False
                            colon_idx = stripped.find(": ")
                            if colon_idx != -1:
                                suggs.extend(s.strip() for s in stripped[colon_idx + 2 :].split(",") if s.strip())
                        elif stripped[0] == "#":
                            ok = False

                    res = (ok, list(dict.fromkeys(suggs))[:6])
                    results[w] = res
                    self._cache[w] = res
                    if len(self._cache) > _CACHE_LIMIT:
                        self._cache.popitem(last=False)

        return results


    def close(self) -> None:
        with self._lock:
            if self._proc is not None:
                try:
                    if self._proc.stdin:
                        self._proc.stdin.close()
                except Exception:
                    pass
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=1.5)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
                self._proc = None


_LAT_PIPE = _HunspellPipe(LAT_DICT)
_CYR_PIPE = _HunspellPipe(CYR_DICT)


def _get_spell_conn() -> sqlite3.Connection:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(SPELL_DB_PATH), timeout=15.0)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS custom_words (
            word_lower TEXT PRIMARY KEY,
            original_word TEXT NOT NULL,
            script TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    try:
        os.chmod(SPELL_DB_PATH, 0o600)
    except OSError:
        pass
    return conn


def _load_custom_words() -> Set[str]:
    global _CUSTOM_WORDS
    with _DB_LOCK:
        if _CUSTOM_WORDS is not None:
            return _CUSTOM_WORDS
        words = set(DEFAULT_MODERN_WORDS)
        try:
            conn = _get_spell_conn()
            try:
                for (w,) in conn.execute("SELECT word_lower FROM custom_words"):
                    words.add(w)
            finally:
                conn.close()
        except Exception:
            pass
        _CUSTOM_WORDS = words
        return words


def add_custom_word(word: str, script: str = "auto") -> Dict:
    clean = (word or "").strip()
    if not clean or len(clean) > 80 or any(c.isspace() for c in clean):
        raise ValueError("Yaroqsiz so‘z.")
    effective_script = detect_script(clean) if script == "auto" else script
    # Store both normalized forms if Latin
    variants = {clean.lower()}
    if effective_script in ("latin1995", "latin2026"):
        variants.add(convert(clean, effective_script, "latin1995").lower())
        variants.add(convert(clean, effective_script, "latin2026").lower())

    now = datetime.now(timezone.utc).isoformat()
    with _DB_LOCK:
        words = _load_custom_words()
        conn = _get_spell_conn()
        try:
            for v in variants:
                conn.execute(
                    "INSERT OR IGNORE INTO custom_words (word_lower, original_word, script, created_at) VALUES (?, ?, ?, ?)",
                    (v, clean, effective_script, now),
                )
                words.add(v)
            conn.commit()
        finally:
            conn.close()
    return {"added": True, "word": clean, "custom_count": len(words)}


def get_spell_stats() -> Dict:
    custom = _load_custom_words()
    return {
        "latin_dict_ready": LAT_DICT.with_suffix(".dic").exists(),
        "cyrillic_dict_ready": CYR_DICT.with_suffix(".dic").exists(),
        "latin_stems": 95108,
        "cyrillic_stems": 95994,
        "custom_words_count": len(custom),
    }


def _normalize_lat1995_for_hunspell(word: str) -> str:
    # Convert all apostrophe variants cleanly: o/g + apostrophe -> ʻ, others -> ʼ
    return convert(word, from_script="latin1995", to_script="latin1995", apostrophe=OFFICIAL_APOSTROPHE, preserve_urls=False)


def _extract_tokens(text: str) -> List[Tuple[int, int, str, str]]:
    """Return list of (start, end, word, token_script) skipping URLs/emails."""
    protected_spans = [(m.start(), m.end()) for m in PROTECTED_RE.finditer(text)]

    def _in_protected(s: int, e: int) -> bool:
        for ps, pe in protected_spans:
            if s >= ps and e <= pe:
                return True
        return False

    tokens: List[Tuple[int, int, str, str]] = []
    # Match both Cyrillic and Latin words in order
    combined_re = re.compile(f"({CYR_WORD_RE.pattern})|({LAT_WORD_RE.pattern})")
    for m in combined_re.finditer(text):
        s, e = m.start(), m.end()
        if _in_protected(s, e):
            continue
        w = m.group(0)
        if len(w) <= 1:
            continue
        # Skip short ALL-CAPS acronyms (BMT, AQSH, PDF, ...)
        alpha_only = re.sub(r"[^A-Za-zА-ЯЁЎҚҒҲÇÖĞŞ]", "", w)
        if 2 <= len(alpha_only) <= 5 and alpha_only.isupper():
            continue
        t_script = "cyrillic" if m.group(1) is not None else "latin"
        tokens.append((s, e, w, t_script))
    return tokens


def _make_context(text: str, start: int, end: int) -> str:
    ctx_start = max(0, start - 26)
    ctx_end = min(len(text), end + 26)
    prefix = ("..." if ctx_start > 0 else "") + text[ctx_start:start].replace("\n", " ")
    target = text[start:end]
    suffix = text[end:ctx_end].replace("\n", " ") + ("..." if ctx_end < len(text) else "")
    return f"{prefix}[{target}]{suffix}"


def check_text(
    text: str,
    script: str = "auto",
    max_issues: int = 200,
) -> Dict:
    if not text or not text.strip():
        return {
            "detected_script": "latin1995",
            "total_words": 0,
            "issues_count": 0,
            "issues": [],
            "truncated": False,
        }

    effective_script = detect_script(text) if (not script or script == "auto") else script
    tokens = _extract_tokens(text)
    custom_words = _load_custom_words()

    cyr_queries: List[str] = []
    lat_queries: List[str] = []
    token_records = []

    for start, end, word, tok_script in tokens:
        low = word.lower()
        if low in custom_words:
            continue
        # Strip trailing hyphen if any
        clean_word = word.strip("-")
        if len(clean_word) <= 1:
            continue

        if tok_script == "cyrillic":
            cyr_queries.append(clean_word)
            token_records.append((start, end, word, clean_word, "cyrillic", None))
        else:
            # Check if word contains old 1995 digraphs when user requested latin2026 checking
            has_old_1995 = effective_script == "latin2026" and bool(LATIN_1995_DIGRAPH_RE.search(clean_word))
            lat1995 = convert(
                clean_word,
                from_script="latin1995" if (effective_script != "latin2026" or has_old_1995) else "latin2026",
                to_script="latin1995",
                apostrophe=OFFICIAL_APOSTROPHE,
                preserve_urls=False,
            )
            if lat1995.lower() in custom_words:
                if has_old_1995:
                    converted_2026 = convert(clean_word, "latin1995", "latin2026", apostrophe=OFFICIAL_APOSTROPHE, preserve_urls=False)
                    token_records.append((start, end, word, lat1995, "latin", ("old_alphabet", converted_2026)))
                continue
            lat_queries.append(lat1995)
            token_records.append((start, end, word, lat1995, "latin", ("old_alphabet", convert(clean_word, "latin1995", "latin2026", apostrophe=OFFICIAL_APOSTROPHE, preserve_urls=False)) if has_old_1995 else None))

    cyr_res = _CYR_PIPE.check_words(cyr_queries) if cyr_queries else {}
    lat_res = _LAT_PIPE.check_words(lat_queries) if lat_queries else {}

    issues: List[Dict] = []
    total_issues = 0

    for start, end, orig_word, query_word, tok_script, extra_hint in token_records:
        if tok_script == "cyrillic":
            ok, suggs = cyr_res.get(query_word, (True, []))
            if not ok:
                total_issues += 1
                if len(issues) < max_issues:
                    issues.append({
                        "start": start,
                        "end": end,
                        "word": orig_word,
                        "type": "spelling",
                        "suggestions": suggs,
                        "context": _make_context(text, start, end),
                    })
        else:
            ok, suggs = lat_res.get(query_word, (True, []))
            if not ok:
                total_issues += 1
                if len(issues) < max_issues:
                    out_suggs = (
                        [convert(s, "latin1995", "latin2026", apostrophe=OFFICIAL_APOSTROPHE, preserve_urls=False) for s in suggs]
                        if effective_script == "latin2026"
                        else suggs
                    )
                    # Deduplicate suggestions preserving order
                    out_suggs = list(dict.fromkeys(out_suggs))
                    issues.append({
                        "start": start,
                        "end": end,
                        "word": orig_word,
                        "type": "spelling",
                        "suggestions": out_suggs,
                        "context": _make_context(text, start, end),
                    })
            elif extra_hint and extra_hint[0] == "old_alphabet":
                # Word is valid in 1995 Latin, but contains O‘/G‘/Sh/Ch in a 2026 text
                total_issues += 1
                if len(issues) < max_issues:
                    issues.append({
                        "start": start,
                        "end": end,
                        "word": orig_word,
                        "type": "alphabet_2026",
                        "suggestions": [extra_hint[1]],
                        "context": _make_context(text, start, end),
                    })

    return {
        "detected_script": effective_script,
        "total_words": len(tokens),
        "issues_count": total_issues,
        "issues": issues,
        "truncated": total_issues > max_issues,
    }
