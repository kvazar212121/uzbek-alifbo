import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

ARCHIVE_DIR = Path(os.environ.get("ALIFBO_ARCHIVE_DIR", "/home/gvazar/alifbo-archive"))
ZIPS_DIR = ARCHIVE_DIR / "zips"
MANIFEST_PATH = ARCHIVE_DIR / "manifest.jsonl"
DB_PATH = ARCHIVE_DIR / "corpus.db"
MAX_ZIP_BYTES = 450 * 1024 * 1024  # roll into -partN.zip before 500MB
INLINE_JSON_TEXT_LIMIT = 256 * 1024  # store inline text inside JSON only up to 256KB
SQLITE_ZLIB_LIMIT = 5 * 1024 * 1024  # store zlib-compressed text in SQLite up to 5MB
FTS_INDEX_CHAR_LIMIT = 500_000  # index up to 500k chars per document in FTS5

_LOCK = threading.Lock()
_SEEN_HASHES: Optional[set] = None
_DB_READY = False


def _ensure_dirs() -> None:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    ZIPS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(ARCHIVE_DIR, 0o700)
        os.chmod(ZIPS_DIR, 0o700)
    except OSError:
        pass


def _get_conn() -> sqlite3.Connection:
    global _DB_READY
    _ensure_dirs()
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    if not _DB_READY:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                ts TEXT NOT NULL,
                source_name TEXT NOT NULL,
                from_script TEXT NOT NULL,
                to_script TEXT NOT NULL,
                chars INTEGER NOT NULL,
                words INTEGER NOT NULL,
                sha256 TEXT NOT NULL UNIQUE,
                zip_file TEXT NOT NULL,
                txt_entry TEXT NOT NULL,
                json_entry TEXT NOT NULL,
                text_zlib BLOB
            );
            CREATE INDEX IF NOT EXISTS idx_docs_ts ON documents(ts);
            CREATE INDEX IF NOT EXISTS idx_docs_sha ON documents(sha256);
            CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
                doc_id UNINDEXED,
                source_name,
                content,
                tokenize='unicode61'
            );
            """
        )
        conn.commit()
        try:
            os.chmod(DB_PATH, 0o600)
        except OSError:
            pass
        _DB_READY = True
    return conn


def _load_seen_hashes() -> set:
    global _SEEN_HASHES
    if _SEEN_HASHES is not None:
        return _SEEN_HASHES
    seen = set()
    try:
        conn = _get_conn()
        try:
            for (h,) in conn.execute("SELECT sha256 FROM documents"):
                seen.add(h)
        finally:
            conn.close()
    except Exception:
        pass
    if MANIFEST_PATH.exists():
        with MANIFEST_PATH.open("r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    if "sha256" in rec:
                        seen.add(rec["sha256"])
                except Exception:
                    continue
    _SEEN_HASHES = seen
    return seen


def _safe_slug(name: str) -> str:
    stem = Path(name or "matn").stem
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-")
    return (slug[:48] or "matn")


def _pick_active_zip() -> Path:
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    base = ZIPS_DIR / f"alifbo-archive-{month}.zip"
    if not base.exists() or base.stat().st_size < MAX_ZIP_BYTES:
        return base
    part = 2
    while True:
        cand = ZIPS_DIR / f"alifbo-archive-{month}-part{part}.zip"
        if not cand.exists() or cand.stat().st_size < MAX_ZIP_BYTES:
            return cand
        part += 1


def compact_line(line: str) -> str:
    return re.sub(r"[ \t]+", " ", line.strip())


def archive_from_compact_file(
    compact_txt_path: Path,
    sha256_hex: str,
    source_name: str,
    from_script: str,
    to_script: str,
    chars: int,
    words: int,
) -> Dict:
    """Store deduplicated compact TXT + JSON in monthly ZIP and SQLite FTS5 corpus DB."""
    if chars <= 0:
        return {"archived": False, "reason": "empty"}

    with _LOCK:
        _ensure_dirs()
        seen = _load_seen_hashes()
        if sha256_hex in seen:
            return {"archived": False, "reason": "duplicate", "sha256": sha256_hex}

        now = datetime.now(timezone.utc)
        item_id = f"{now.strftime('%Y%m%dT%H%M%SZ')}_{sha256_hex[:10]}"
        slug = _safe_slug(source_name)
        zip_path = _pick_active_zip()

        txt_entry = f"data/{item_id}_{slug}.txt"
        json_entry = f"meta/{item_id}_{slug}.json"
        file_size = compact_txt_path.stat().st_size

        inline_text: Optional[str] = None
        if file_size <= INLINE_JSON_TEXT_LIMIT:
            inline_text = compact_txt_path.read_text(encoding="utf-8", errors="ignore")

        meta_obj = {
            "id": item_id,
            "ts": now.isoformat(),
            "source": source_name,
            "from": from_script,
            "to": to_script,
            "chars": chars,
            "words": words,
            "sha256": sha256_hex,
            "txt_entry": txt_entry,
        }
        if inline_text is not None:
            meta_obj["text"] = inline_text

        meta_bytes = json.dumps(meta_obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

        with zipfile.ZipFile(zip_path, mode="a", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.write(compact_txt_path, arcname=txt_entry)
            zf.writestr(json_entry, meta_bytes)

        # Store in SQLite FTS5 corpus database
        text_zlib = None
        if file_size <= SQLITE_ZLIB_LIMIT:
            raw_bytes = compact_txt_path.read_bytes()
            text_zlib = zlib.compress(raw_bytes, level=9)
            fts_snippet = raw_bytes[: FTS_INDEX_CHAR_LIMIT * 2].decode("utf-8", errors="ignore")[:FTS_INDEX_CHAR_LIMIT]
        else:
            with compact_txt_path.open("r", encoding="utf-8", errors="ignore") as fh:
                fts_snippet = fh.read(FTS_INDEX_CHAR_LIMIT)

        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT OR IGNORE INTO documents
                (id, ts, source_name, from_script, to_script, chars, words, sha256, zip_file, txt_entry, json_entry, text_zlib)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item_id,
                    now.isoformat(),
                    source_name,
                    from_script,
                    to_script,
                    chars,
                    words,
                    sha256_hex,
                    zip_path.name,
                    txt_entry,
                    json_entry,
                    text_zlib,
                ),
            )
            conn.execute(
                "INSERT INTO docs_fts (doc_id, source_name, content) VALUES (?, ?, ?)",
                (item_id, source_name, fts_snippet),
            )
            conn.commit()
        finally:
            conn.close()

        manifest_rec = {
            "id": item_id,
            "ts": now.isoformat(),
            "source": source_name,
            "from": from_script,
            "to": to_script,
            "chars": chars,
            "words": words,
            "sha256": sha256_hex,
            "zip": zip_path.name,
            "txt_entry": txt_entry,
            "json_entry": json_entry,
        }
        with MANIFEST_PATH.open("a", encoding="utf-8") as mf:
            mf.write(json.dumps(manifest_rec, ensure_ascii=False, separators=(",", ":")) + "\n")

        seen.add(sha256_hex)
        return {
            "archived": True,
            "id": item_id,
            "zip": zip_path.name,
            "sha256": sha256_hex,
        }


def archive_text(
    text: str,
    source_name: str,
    from_script: str,
    to_script: str,
    temp_dir: Path,
) -> Dict:
    if not text or not text.strip():
        return {"archived": False, "reason": "empty"}

    temp_dir.mkdir(parents=True, exist_ok=True)
    compact_path = temp_dir / f"compact_{int(time.time() * 1000)}.txt"
    hasher = hashlib.sha256()
    chars = 0
    words = 0

    with compact_path.open("w", encoding="utf-8") as out_f:
        for raw_line in text.splitlines():
            c_line = compact_line(raw_line)
            if not c_line:
                continue
            out_line = c_line + "\n"
            out_f.write(out_line)
            hasher.update(out_line.encode("utf-8"))
            chars += len(c_line)
            words += len(c_line.split())

    try:
        return archive_from_compact_file(
            compact_txt_path=compact_path,
            sha256_hex=hasher.hexdigest(),
            source_name=source_name,
            from_script=from_script,
            to_script=to_script,
            chars=chars,
            words=words,
        )
    finally:
        compact_path.unlink(missing_ok=True)


def get_archive_stats() -> Dict:
    with _LOCK:
        _ensure_dirs()
        seen = _load_seen_hashes()
        zip_files = sorted(ZIPS_DIR.glob("*.zip"))
        total_zip_bytes = sum(p.stat().st_size for p in zip_files)
        db_bytes = DB_PATH.stat().st_size if DB_PATH.exists() else 0
        return {
            "items_count": len(seen),
            "zip_count": len(zip_files),
            "total_zip_bytes": total_zip_bytes,
            "db_bytes": db_bytes,
            "archive_dir": str(ARCHIVE_DIR),
        }
