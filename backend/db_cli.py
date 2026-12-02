#!/usr/bin/env python3
"""Admin CLI to inspect, search, and export the Uzbek Alifbo SQLite+ZIP corpus."""
import argparse
import json
import sqlite3
import zipfile
import zlib
from pathlib import Path

from archiver import DB_PATH, ZIPS_DIR, get_archive_stats


def cmd_stats(_args):
    print(json.dumps(get_archive_stats(), ensure_ascii=False, indent=2))


def cmd_list(args):
    if not DB_PATH.exists():
        print("Baza hali bo'sh.")
        return
    conn = sqlite3.connect(str(DB_PATH))
    rows = conn.execute(
        "SELECT id, ts, source_name, from_script, to_script, chars, words, zip_file FROM documents ORDER BY ts DESC LIMIT ?",
        (args.limit,),
    ).fetchall()
    conn.close()
    for r in rows:
        print(f"{r[0]} | {r[1][:19]} | {r[2]} | {r[3]}->{r[4]} | {r[5]} chars | {r[7]}")


def cmd_search(args):
    if not DB_PATH.exists():
        print("Baza hali bo'sh.")
        return
    conn = sqlite3.connect(str(DB_PATH))
    rows = conn.execute(
        """
        SELECT d.id, d.source_name, d.from_script, d.to_script, d.chars, d.zip_file,
               snippet(docs_fts, 2, '[', ']', '...', 16)
        FROM docs_fts
        JOIN documents d ON d.id = docs_fts.doc_id
        WHERE docs_fts MATCH ?
        LIMIT ?
        """,
        (args.query, args.limit),
    ).fetchall()
    conn.close()
    for r in rows:
        print(f"[{r[0]}] {r[1]} ({r[2]}->{r[3]}, {r[4]} chars, {r[5]}): {r[6]}")


def cmd_get(args):
    conn = sqlite3.connect(str(DB_PATH))
    row = conn.execute(
        "SELECT zip_file, txt_entry, text_zlib FROM documents WHERE id = ?",
        (args.doc_id,),
    ).fetchone()
    conn.close()
    if not row:
        raise SystemExit(f"Topilmadi: {args.doc_id}")
    zip_file, txt_entry, text_zlib = row
    if text_zlib is not None:
        text = zlib.decompress(text_zlib).decode("utf-8", errors="replace")
    else:
        with zipfile.ZipFile(ZIPS_DIR / zip_file, "r") as zf:
            text = zf.read(txt_entry).decode("utf-8", errors="replace")
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Saqlandi: {args.out}")
    else:
        print(text)


def main():
    p = argparse.ArgumentParser(description="Uzbek Alifbo Corpus DB CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    s1 = sub.add_parser("stats", help="Show DB & ZIP stats")
    s1.set_defaults(func=cmd_stats)

    s2 = sub.add_parser("list", help="List recent archived documents")
    s2.add_argument("--limit", type=int, default=20)
    s2.set_defaults(func=cmd_list)

    s3 = sub.add_parser("search", help="Full-text search in corpus.db")
    s3.add_argument("query")
    s3.add_argument("--limit", type=int, default=20)
    s3.set_defaults(func=cmd_search)

    s4 = sub.add_parser("get", help="Print or export document text by ID")
    s4.add_argument("doc_id")
    s4.add_argument("--out", help="Optional output file path")
    s4.set_defaults(func=cmd_get)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
