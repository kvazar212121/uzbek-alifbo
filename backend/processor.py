import codecs
import difflib
import html
import json
import os
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import pymupdf  # PyMuPDF
from docx import Document
from pdf2docx import Converter as Pdf2DocxConverter
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from translit import OFFICIAL_APOSTROPHE, convert, detect_script

FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_FONT_READY = False

XML_TEXT_NODE_RE = re.compile(r"(<(?:w|a):t(?:\s+[^>]*)?>)([\s\S]*?)(</(?:w|a):t>)")
XML_PROBE_RE = re.compile(r"<(?:w|a):t(?:\s+[^>]*)?>([\s\S]*?)</(?:w|a):t>")

XLSX_T_RE = re.compile(r"(<t(?:\s+[^>]*)?>)([\s\S]*?)(</t>)")
XLSX_PROBE_RE = re.compile(r"<t(?:\s+[^>]*)?>([\s\S]*?)</t>")

MAX_DOCX_UNCOMPRESSED_BYTES = 300 * 1024 * 1024
MAX_DOCX_ENTRIES = 5000
MAX_PDF_PAGES = 15000
MAX_PDF_TO_PDF_PAGES = 1500
MAX_PDF2DOCX_PAGES = 300
MAX_STRUCTURED_JSON_BYTES = 100 * 1024 * 1024
MAX_PREVIEW_PAGES = 20

LEGACY_UNSUPPORTED_EXTS = {".doc", ".xls", ".ppt", ".pps", ".rtf"}

STREAM_TEXT_EXTS = {
    ".txt", ".md", ".csv", ".tsv", ".srt", ".vtt", ".log", ".html", ".htm", ".xml", ".jsonl"
}


def _ensure_pdf_fonts() -> None:
    global _FONT_READY
    if _FONT_READY:
        return
    if Path(FONT_REGULAR).exists():
        pdfmetrics.registerFont(TTFont("DejaVuUz", FONT_REGULAR))
        if Path(FONT_BOLD).exists():
            pdfmetrics.registerFont(TTFont("DejaVuUz-Bold", FONT_BOLD))
        _FONT_READY = True


def _convert_or_keep(
    text: str,
    detected_from: str,
    to_script: str,
    apostrophe: str,
    preserve_urls: bool,
) -> str:
    if not text or to_script == "keep" or to_script == detected_from:
        return text
    return convert(
        text,
        from_script=detected_from,
        to_script=to_script,
        apostrophe=apostrophe,
        preserve_urls=preserve_urls,
        detected_from=detected_from,
    )


def estimate_changed_chars(src: str, dst: str) -> int:
    if not src or not dst or src == dst:
        return 0
    s_sample = src[:30000]
    d_sample = dst[:30000]
    sm = difflib.SequenceMatcher(None, s_sample, d_sample, autojunk=False)
    changed = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            changed += max(i2 - i1, j2 - j1)
        elif tag == "delete":
            changed += i2 - i1
        elif tag == "insert":
            changed += j2 - j1
    if len(src) > 30000 and len(s_sample) > 0:
        changed = int(changed * (len(src) / len(s_sample)))
    return changed


def _paginate_paragraphs(paragraphs: List[str], max_chars_per_page: int = 1650, max_pages: int = MAX_PREVIEW_PAGES) -> Tuple[List[List[str]], int]:
    """Group paragraphs into realistic preview pages and compute estimated total pages."""
    clean_paras = [p for p in paragraphs if p is not None]
    if not clean_paras:
        return [[""]], 1
    pages: List[List[str]] = []
    cur_page: List[str] = []
    cur_len = 0
    total_pages = 1
    for p in clean_paras:
        if p == "\f":
            if len(pages) < max_pages:
                pages.append(cur_page if cur_page else [""])
            cur_page = []
            cur_len = 0
            total_pages += 1
            continue
        p_len = len(p) + 1
        if cur_page and cur_len + p_len > max_chars_per_page:
            if len(pages) < max_pages:
                pages.append(cur_page)
            cur_page = [p]
            cur_len = p_len
            total_pages += 1
        else:
            cur_page.append(p)
            cur_len += p_len
    if cur_page or not pages:
        if len(pages) < max_pages:
            pages.append(cur_page if cur_page else [""])
    return pages, max(len(pages), total_pages)


def detect_file_encoding(file_path: Path) -> str:
    with file_path.open("rb") as fh:
        head = fh.read(65536)
    if head.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if head.startswith(codecs.BOM_UTF16_LE) or head.startswith(codecs.BOM_UTF16_BE):
        return "utf-16"
    try:
        head.decode("utf-8", errors="strict")
        return "utf-8"
    except UnicodeDecodeError:
        for trim in (1, 2, 3):
            try:
                head[:-trim].decode("utf-8", errors="strict")
                return "utf-8"
            except UnicodeDecodeError:
                continue
        return "cp1251"


def _detect_script_from_text_file(file_path: Path, encoding: str) -> str:
    with file_path.open("r", encoding=encoding, errors="replace") as fh:
        sample = fh.read(24000)
    return detect_script(sample)


def _convert_json_obj(obj, detected_from: str, to_script: str, apostrophe: str, preserve_urls: bool):
    if isinstance(obj, str):
        return _convert_or_keep(obj, detected_from, to_script, apostrophe, preserve_urls)
    if isinstance(obj, list):
        return [_convert_json_obj(x, detected_from, to_script, apostrophe, preserve_urls) for x in obj]
    if isinstance(obj, dict):
        return {
            k: _convert_json_obj(v, detected_from, to_script, apostrophe, preserve_urls)
            for k, v in obj.items()
        }
    return obj


def _collect_json_sample(obj, buf: list, limit: int = 12000) -> int:
    total = sum(len(x) for x in buf)
    if total >= limit:
        return total
    if isinstance(obj, str):
        buf.append(obj[: limit - total])
    elif isinstance(obj, list):
        for item in obj:
            if _collect_json_sample(item, buf, limit) >= limit:
                break
    elif isinstance(obj, dict):
        for val in obj.values():
            if _collect_json_sample(val, buf, limit) >= limit:
                break
    return sum(len(x) for x in buf)


def _write_text_to_docx(txt_path: Path, docx_path: Path) -> None:
    doc = Document()
    with txt_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            clean = line.rstrip("\r\n")
            if clean == "\f":
                doc.add_page_break()
            else:
                doc.add_paragraph(clean)
    doc.save(str(docx_path))


def _write_text_to_pdf(txt_path: Path, pdf_path: Path) -> None:
    _ensure_pdf_fonts()
    font_name = "DejaVuUz" if _FONT_READY else "Helvetica"
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "UzBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=10.5,
        leading=14.5,
    )
    story = []
    with txt_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            clean = raw_line.rstrip("\r\n")
            if clean == "\f":
                story.append(PageBreak())
            elif not clean.strip():
                story.append(Spacer(1, 4 * mm))
            else:
                story.append(Paragraph(html.escape(clean), body_style))

    if not story:
        story.append(Paragraph("", body_style))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    doc.build(story)


def _decode_xml(s: str) -> str:
    return (
        s.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&apos;", "'")
        .replace("&amp;", "&")
    )


def _encode_xml(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _join_spans_text(spans: List[Dict]) -> str:
    ordered = sorted((sp for sp in spans if sp.get("text")), key=lambda s: s["bbox"][0])
    if not ordered:
        return ""
    parts: List[str] = []
    prev_x1: Optional[float] = None
    for sp in ordered:
        txt = sp["text"]
        x0 = float(sp["bbox"][0])
        x1 = float(sp["bbox"][2])
        size = max(float(sp.get("size") or 10.0), 6.0)
        if prev_x1 is not None:
            gap = x0 - prev_x1
            prev_ends_space = parts and parts[-1].endswith((" ", "\t"))
            curr_starts_space = txt.startswith((" ", "\t"))
            if not prev_ends_space and not curr_starts_space:
                if gap > size * 2.2:
                    parts.append("    ")
                elif gap > size * 0.22:
                    parts.append(" ")
        parts.append(txt)
        prev_x1 = max(prev_x1 or x1, x1)
    return "".join(parts).strip()


def _extract_pdf_page_text_ordered(page: pymupdf.Page) -> str:
    """Extract PDF page text preserving visual reading order, rows, columns, and paragraphs."""
    d = page.get_text("dict", sort=True)
    raw_lines: List[Tuple[float, float, float, float, float, str]] = []
    for block in d.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            txt = _join_spans_text(line.get("spans", []))
            if not txt:
                continue
            x0, y0, x1, y1 = line["bbox"]
            sizes = [float(sp.get("size") or 10.0) for sp in line.get("spans", []) if sp.get("text")]
            avg_size = sum(sizes) / len(sizes) if sizes else 10.0
            raw_lines.append((float(y0), float(x0), float(y1), float(x1), avg_size, txt))

    if not raw_lines:
        return ""

    raw_lines.sort(key=lambda item: (round(item[0], 1), item[1]))
    rows: List[List[Tuple[float, float, float, float, float, str]]] = []
    for item in raw_lines:
        y0, x0, y1, x1, size, txt = item
        if not rows:
            rows.append([item])
            continue
        last_row = rows[-1]
        ref_y0 = last_row[0][0]
        ref_y1 = last_row[0][2]
        tol = max(3.0, min(y1 - y0, ref_y1 - ref_y0) * 0.45)
        if abs(y0 - ref_y0) <= tol:
            last_row.append(item)
        else:
            rows.append([item])

    out_lines: List[str] = []
    prev_row_bottom: Optional[float] = None
    prev_row_height: float = 12.0

    for row in rows:
        row.sort(key=lambda item: item[1])
        row_top = min(it[0] for it in row)
        row_bottom = max(it[2] for it in row)
        row_height = max(8.0, row_bottom - row_top)

        if prev_row_bottom is not None and (row_top - prev_row_bottom) > max(prev_row_height, row_height) * 0.85:
            out_lines.append("")

        pieces: List[str] = []
        prev_x1: Optional[float] = None
        for y0, x0, y1, x1, size, txt in row:
            if prev_x1 is not None:
                gap = x0 - prev_x1
                pieces.append("    " if gap > size * 1.5 else " ")
            pieces.append(txt)
            prev_x1 = x1
        row_text = "".join(pieces).rstrip()

        if out_lines and out_lines[-1].endswith("-") and len(out_lines[-1]) > 2 and row_text and row_text[0].islower():
            out_lines[-1] = out_lines[-1][:-1] + row_text
        else:
            out_lines.append(row_text)

        prev_row_bottom = row_bottom
        prev_row_height = row_height

    return "\n".join(out_lines)


def _int_color_to_rgb(color_int: int) -> Tuple[float, float, float]:
    r = ((color_int >> 16) & 0xFF) / 255.0
    g = ((color_int >> 8) & 0xFF) / 255.0
    b = (color_int & 0xFF) / 255.0
    return (r, g, b)


def _convert_pdf_in_place(
    input_path: Path,
    final_path: Path,
    detected_from: str,
    to_script: str,
    apostrophe: str,
    preserve_urls: bool,
    progress_cb: Optional[Callable[..., None]] = None,
) -> Tuple[int, int, str, List[List[str]], List[List[str]], int]:
    """Preserve PDF layout, tables, images, and vector graphics while replacing text spans."""
    if to_script == "keep" or to_script == detected_from:
        shutil.copy2(input_path, final_path)
        doc = pymupdf.open(str(input_path))
        total_chars = 0
        total_words = 0
        preview_parts: List[str] = []
        preview_len = 0
        src_pages: List[List[str]] = []
        out_pages: List[List[str]] = []
        page_count = len(doc)
        for idx, page in enumerate(doc):
            txt = _extract_pdf_page_text_ordered(page)
            total_chars += len(txt)
            total_words += len(txt.split())
            if preview_len < 60000:
                take = txt[: 60000 - preview_len]
                preview_parts.append(take + "\n")
                preview_len += len(take) + 1
            if idx < MAX_PREVIEW_PAGES:
                paras = [line for line in txt.split("\n") if line.strip()] or [""]
                src_pages.append(paras)
                out_pages.append(list(paras))
            if progress_cb:
                progress_cb(min(92, int(((idx + 1) / max(1, page_count)) * 88)), idx + 1, page_count, stage="converting")
        doc.close()
        return total_chars, total_words, "".join(preview_parts), src_pages, out_pages, page_count

    doc = pymupdf.open(str(input_path))
    page_count = len(doc)
    has_reg = Path(FONT_REGULAR).exists()
    has_bold = Path(FONT_BOLD).exists()
    font_obj_reg = pymupdf.Font(fontfile=FONT_REGULAR) if has_reg else pymupdf.Font("helv")
    font_obj_bold = pymupdf.Font(fontfile=FONT_BOLD) if has_bold else font_obj_reg
    total_chars = 0
    total_words = 0
    preview_parts = []
    preview_len = 0
    src_pages: List[List[str]] = []
    out_pages: List[List[str]] = []

    for idx, page in enumerate(doc):
        ordered_txt = _extract_pdf_page_text_ordered(page)
        conv_ordered = _convert_or_keep(ordered_txt, detected_from, to_script, apostrophe, preserve_urls)
        total_chars += len(conv_ordered)
        total_words += len(conv_ordered.split())
        if preview_len < 60000:
            take = conv_ordered[: 60000 - preview_len]
            preview_parts.append(take + "\n")
            preview_len += len(take) + 1
        if idx < MAX_PREVIEW_PAGES:
            src_paras = [line for line in ordered_txt.split("\n") if line.strip()] or [""]
            out_paras = [line for line in conv_ordered.split("\n") if line.strip()] or [""]
            src_pages.append(src_paras)
            out_pages.append(out_paras)

        d = page.get_text("dict", sort=True)
        replacements = []
        for block in d.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                spans = [sp for sp in line.get("spans", []) if sp.get("text")]
                if not spans:
                    continue
                raw_line = _join_spans_text(spans)
                if not raw_line.strip():
                    continue
                conv_line = _convert_or_keep(raw_line, detected_from, to_script, apostrophe, preserve_urls)
                first_sp = spans[0]
                size = max(float(first_sp.get("size") or 10.0), 5.0)
                flags = int(first_sp.get("flags") or 0)
                is_bold = bool(flags & 16)
                color_rgb = _int_color_to_rgb(int(first_sp.get("color") or 0))
                line_rect = pymupdf.Rect(line["bbox"])
                redact_rect = pymupdf.Rect(
                    line_rect.x0 - 0.5,
                    line_rect.y0 - 0.3,
                    line_rect.x1 + 0.5,
                    line_rect.y1 + 0.3,
                )
                page.add_redact_annot(redact_rect, fill=None)
                origin_y = float(first_sp.get("origin", (line_rect.x0, line_rect.y1 - size * 0.2))[1])
                replacements.append((line_rect, origin_y, conv_line, size, is_bold, color_rgb))

        if replacements:
            page.apply_redactions(
                images=pymupdf.PDF_REDACT_IMAGE_NONE,
                graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
            )

            for line_rect, origin_y, conv_line, size, is_bold, color_rgb in replacements:
                use_bold = is_bold and has_bold
                fname = "uzbold" if use_bold else ("uzreg" if has_reg else "helv")
                fpath = FONT_BOLD if use_bold else (FONT_REGULAR if has_reg else None)
                fobj = font_obj_bold if use_bold else font_obj_reg
                try:
                    needed_w = fobj.text_length(conv_line, fontsize=size)
                except Exception:
                    needed_w = len(conv_line) * size * 0.55
                adj_size = size
                if needed_w > max(line_rect.width, 1.0) * 1.03:
                    adj_size = max(4.5, size * max(0.70, (line_rect.width * 1.02) / needed_w))
                page.insert_text(
                    pymupdf.Point(line_rect.x0, origin_y),
                    conv_line,
                    fontname=fname,
                    fontfile=fpath,
                    fontsize=adj_size,
                    color=color_rgb,
                )

        if progress_cb:
            progress_cb(min(90, int(((idx + 1) / page_count) * 85)), idx + 1, page_count, stage="converting")

    try:
        doc.subset_fonts()
    except Exception:
        pass
    doc.save(str(final_path), garbage=3, deflate=True)
    doc.close()
    return total_chars, total_words, "".join(preview_parts), src_pages, out_pages, page_count


def _extract_docx_paragraphs(xml_str: str) -> List[str]:
    paras: List[str] = []
    for p_chunk in xml_str.split("</w:p>"):
        texts = [_decode_xml(m.group(1)) for m in XML_PROBE_RE.finditer(p_chunk)]
        joined = "".join(texts).strip()
        if joined:
            paras.append(joined)
        if "<w:br w:type=\"page\"" in p_chunk or "<w:br w:type='page'" in p_chunk:
            paras.append("\f")
    return paras


def _translit_docx_zip(
    src_docx: Path,
    dst_docx: Path,
    detected_from: str,
    to_script: str,
    apostrophe: str,
    preserve_urls: bool,
    progress_cb: Optional[Callable[..., None]] = None,
) -> Tuple[int, int, str, List[str], List[str], List[str]]:
    total_chars = 0
    total_words = 0
    preview_parts: List[str] = []
    preview_len = 0
    compact_lines: List[str] = []
    src_paragraphs: List[str] = []
    out_paragraphs: List[str] = []

    with zipfile.ZipFile(src_docx, "r") as zin:
        infos = zin.infolist()
        if len(infos) > MAX_DOCX_ENTRIES:
            raise ValueError(".docx ichidagi fayllar soni xavfsizlik limitidan oshdi.")
        total_uncompressed = sum(info.file_size for info in infos)
        if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
            raise ValueError(".docx arxiv ochilgandagi hajmi 300 MB limitdan oshdi.")
        names = [info.filename for info in infos]
        xml_targets = {
            n for n in names
            if re.match(r"^word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$", n, re.I)
        }

        def _tx_xml(xml_str: str, is_main: bool) -> str:
            nonlocal total_chars, total_words, preview_len

            def _sub(m: re.Match) -> str:
                nonlocal total_chars, total_words, preview_len
                open_tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
                if not inner:
                    return m.group(0)
                decoded = _decode_xml(inner)
                conv = _convert_or_keep(decoded, detected_from, to_script, apostrophe, preserve_urls)
                total_chars += len(conv)
                total_words += len(conv.split())
                if preview_len < 60000:
                    take = conv[: 60000 - preview_len]
                    preview_parts.append(take)
                    preview_len += len(take)
                compact_lines.append(conv)
                return open_tag + _encode_xml(conv) + close_tag

            new_xml = XML_TEXT_NODE_RE.sub(_sub, xml_str)
            if is_main:
                src_paragraphs.extend(_extract_docx_paragraphs(xml_str))
                out_paragraphs.extend(_extract_docx_paragraphs(new_xml))
            return new_xml

        with zipfile.ZipFile(dst_docx, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for idx, name in enumerate(names):
                data = zin.read(name)
                if name in xml_targets:
                    xml_str = data.decode("utf-8", errors="replace")
                    new_xml = _tx_xml(xml_str, name.lower() == "word/document.xml")
                    zout.writestr(name, new_xml.encode("utf-8"))
                else:
                    zout.writestr(name, data)
                if progress_cb:
                    progress_cb(min(82, int(((idx + 1) / max(1, len(names))) * 78)), idx + 1, len(names), stage="converting")

    return total_chars, total_words, "".join(preview_parts), compact_lines, src_paragraphs, out_paragraphs


def _translit_xlsx_zip(
    src_xlsx: Path,
    dst_xlsx: Path,
    detected_from: str,
    to_script: str,
    apostrophe: str,
    preserve_urls: bool,
    progress_cb: Optional[Callable[..., None]] = None,
) -> Tuple[int, int, str, List[str], List[str], List[str]]:
    total_chars = 0
    total_words = 0
    preview_parts: List[str] = []
    preview_len = 0
    src_rows: List[str] = []
    out_rows: List[str] = []

    with zipfile.ZipFile(src_xlsx, "r") as zin:
        infos = zin.infolist()
        if len(infos) > MAX_DOCX_ENTRIES:
            raise ValueError(".xlsx ichidagi fayllar soni xavfsizlik limitidan oshdi.")
        total_uncompressed = sum(info.file_size for info in infos)
        if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
            raise ValueError(".xlsx arxiv ochilgandagi hajmi 300 MB limitdan oshdi.")
        names = [info.filename for info in infos]
        xml_targets = {
            n for n in names
            if n == "xl/sharedStrings.xml" or re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I)
        }

        def _tx_xlsx_xml(xml_str: str, capture_rows: bool) -> str:
            nonlocal total_chars, total_words, preview_len

            def _sub(m: re.Match) -> str:
                nonlocal total_chars, total_words, preview_len
                open_tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
                if not inner:
                    return m.group(0)
                decoded = _decode_xml(inner)
                conv = _convert_or_keep(decoded, detected_from, to_script, apostrophe, preserve_urls)
                total_chars += len(conv)
                total_words += len(conv.split())
                if preview_len < 60000:
                    take = conv[: 60000 - preview_len]
                    preview_parts.append(take + "\n")
                    preview_len += len(take) + 1
                if capture_rows and decoded.strip():
                    if len(src_rows) < 600:
                        src_rows.append(decoded.strip())
                        out_rows.append(conv.strip())
                return open_tag + _encode_xml(conv) + close_tag

            return XLSX_T_RE.sub(_sub, xml_str)

        with zipfile.ZipFile(dst_xlsx, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for idx, name in enumerate(names):
                data = zin.read(name)
                if name in xml_targets:
                    xml_str = data.decode("utf-8", errors="replace")
                    new_xml = _tx_xlsx_xml(xml_str, capture_rows=(name == "xl/sharedStrings.xml"))
                    zout.writestr(name, new_xml.encode("utf-8"))
                else:
                    zout.writestr(name, data)
                if progress_cb:
                    progress_cb(min(82, int(((idx + 1) / max(1, len(names))) * 78)), idx + 1, len(names), stage="converting")

    return total_chars, total_words, "".join(preview_parts), out_rows, src_rows, out_rows


def _convert_office_to_pdf_via_libreoffice(src_path: Path, out_pdf_path: Path, work_dir: Path) -> bool:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return False
    lo_profile = work_dir / "lo_profile"
    lo_profile.mkdir(parents=True, exist_ok=True)
    out_dir = work_dir / "lo_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["HOME"] = str(work_dir)
    env["LC_ALL"] = "C.UTF-8"
    env["LANG"] = "C.UTF-8"
    cmd = [
        soffice,
        "--headless",
        "--nologo",
        "--nofirststartwizard",
        f"-env:UserInstallation=file://{lo_profile}",
        "--convert-to",
        "pdf",
        "--outdir",
        str(out_dir),
        str(src_path),
    ]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=180)
        if proc.returncode != 0:
            return False
        produced = out_dir / f"{src_path.stem}.pdf"
        if produced.exists() and produced.stat().st_size > 0:
            produced.replace(out_pdf_path)
            return True
        pdfs = list(out_dir.glob("*.pdf"))
        if pdfs:
            pdfs[0].replace(out_pdf_path)
            return True
        return False
    except Exception:
        return False
    finally:
        shutil.rmtree(lo_profile, ignore_errors=True)
        shutil.rmtree(out_dir, ignore_errors=True)


def _available_formats_for_ext(ext: str) -> List[str]:
    if ext == ".pdf":
        return ["pdf", "docx", "txt"]
    if ext == ".docx":
        return ["docx", "pdf", "txt"]
    if ext == ".xlsx":
        return ["xlsx", "pdf", "txt"]
    if ext == ".json":
        return ["json", "txt"]
    if ext in STREAM_TEXT_EXTS:
        clean = ext.lstrip(".")
        if clean == "txt":
            return ["txt", "pdf", "docx"]
        return [clean, "txt"]
    return ["txt"]


def process_file(
    input_path: Path,
    original_name: str,
    work_dir: Path,
    from_script: str = "auto",
    to_script: str = "latin2026",
    output_format: str = "auto",
    apostrophe: str = OFFICIAL_APOSTROPHE,
    preserve_urls: bool = True,
    progress_cb: Optional[Callable[..., None]] = None,
) -> Dict:
    work_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    ext = Path(original_name).suffix.lower() or ".txt"
    total_bytes = input_path.stat().st_size

    if ext in LEGACY_UNSUPPORTED_EXTS:
        raise ValueError(
            f"Fayl formati ({ext}) qo‘llab-quvvatlanmaydi — bu eski format. "
            "Iltimos, hujjatni .docx yoki .xlsx formatida saqlab qayta yuklang."
        )

    preview_parts: List[str] = []
    preview_len = 0
    total_chars = 0
    total_words = 0
    warnings: List[str] = []
    src_pages: List[List[str]] = []
    out_pages: List[List[str]] = []
    total_pages = 1
    detected_from = "latin1995"
    available_formats = _available_formats_for_ext(ext)

    def _add_preview(s: str):
        nonlocal preview_len
        if preview_len < 60000:
            take = s[: 60000 - preview_len]
            preview_parts.append(take)
            preview_len += len(take)

    def _emit(pct: int, done_val: int, total_val: int, stage: str = "converting", det: Optional[str] = None, s_pages: Optional[List[List[str]]] = None, t_pages: Optional[int] = None):
        if progress_cb:
            progress_cb(
                pct,
                done_val,
                total_val,
                stage=stage,
                detected_script=det,
                source_pages=s_pages,
                total_pages=t_pages,
            )

    # 1. PDF input
    if ext == ".pdf":
        with input_path.open("rb") as fh:
            if b"%PDF-" not in fh.read(1024):
                raise ValueError("Yaroqsiz PDF fayl (PDF sarlavhasi topilmadi — fayl shikastlangan bo‘lishi mumkin).")
        target_ext = output_format if output_format in ("txt", "docx", "pdf") else "pdf"
        doc = pymupdf.open(str(input_path))
        if doc.needs_pass:
            doc.close()
            raise ValueError("Bu PDF parol bilan himoyalangan. Parolni olib tashlab, faylni qayta yuklang.")
        page_count = len(doc)
        if page_count == 0:
            doc.close()
            raise ValueError("PDF faylda sahifalar topilmadi.")
        if page_count > MAX_PDF_PAGES:
            doc.close()
            raise ValueError(f"PDF sahifalar soni ruxsat etilgan limitdan ({MAX_PDF_PAGES}) oshdi.")
        if target_ext == "pdf" and page_count > MAX_PDF_TO_PDF_PAGES:
            doc.close()
            raise ValueError(f"PDF→PDF eksporti {MAX_PDF_TO_PDF_PAGES} sahifagacha; kattaroq PDF uchun TXT yoki DOCX tanlang.")

        probe = []
        early_src_pages: List[List[str]] = []
        for idx in range(min(MAX_PREVIEW_PAGES, page_count)):
            page_txt = _extract_pdf_page_text_ordered(doc[idx])
            if idx < 5:
                probe.append(page_txt)
            early_src_pages.append([ln for ln in page_txt.split("\n") if ln.strip()] or [""])
        detected_from = detect_script(" ".join(probe)) if (not from_script or from_script == "auto") else from_script
        if not "".join(probe).strip():
            has_text = any((p.get_text("text") or "").strip() for p in doc)
            if not has_text:
                doc.close()
                raise ValueError("Bu PDF faylda matn qatlami topilmadi (skanerlangan rasm bo‘lishi mumkin).")
        doc.close()

        _emit(12, 0, page_count, stage="detected", det=detected_from, s_pages=early_src_pages, t_pages=page_count)

        base_stem = Path(original_name).stem
        suffix = "orig" if to_script == "keep" else to_script
        out_filename = f"{base_stem}-{suffix}.{target_ext}"
        final_path = work_dir / out_filename

        if target_ext == "pdf":
            c_chars, c_words, c_preview, src_pages, out_pages, total_pages = _convert_pdf_in_place(
                input_path, final_path, detected_from, to_script, apostrophe, preserve_urls, progress_cb
            )
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)

        elif target_ext == "docx" and page_count <= MAX_PDF2DOCX_PAGES:
            raw_docx = work_dir / "pdf2docx_raw.docx"
            cv = Pdf2DocxConverter(str(input_path))
            try:
                cv.convert(str(raw_docx), multi_processing=False)
            finally:
                cv.close()
            _emit(65, page_count, page_count, stage="converting")
            c_chars, c_words, c_preview, _c_lines, s_paras, o_paras = _translit_docx_zip(
                raw_docx, final_path, detected_from, to_script, apostrophe, preserve_urls, None
            )
            raw_docx.unlink(missing_ok=True)
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)
            src_pages = early_src_pages
            out_pages, _ = _paginate_paragraphs(o_paras)
            total_pages = page_count

        else:
            out_txt_path = work_dir / "converted.txt"
            doc = pymupdf.open(str(input_path))
            total_pages = page_count
            with out_txt_path.open("w", encoding="utf-8") as out_f:
                for idx, page in enumerate(doc):
                    raw_page = _extract_pdf_page_text_ordered(page)
                    conv_page = _convert_or_keep(raw_page, detected_from, to_script, apostrophe, preserve_urls)
                    total_chars += len(conv_page)
                    total_words += len(conv_page.split())
                    _add_preview(conv_page + "\n")
                    if idx < MAX_PREVIEW_PAGES:
                        src_pages.append([ln for ln in raw_page.split("\n") if ln.strip()] or [""])
                        out_pages.append([ln for ln in conv_page.split("\n") if ln.strip()] or [""])
                    out_f.write(conv_page)
                    if idx < page_count - 1:
                        out_f.write("\n\f\n" if target_ext == "docx" else "\n\n")
                    pct = min(90, int(((idx + 1) / page_count) * 85))
                    _emit(pct, idx + 1, page_count, stage="converting")
            doc.close()
            _emit(92, page_count, page_count, stage="packaging")
            if target_ext == "txt":
                out_txt_path.replace(final_path)
            else:
                _write_text_to_docx(out_txt_path, final_path)
                out_txt_path.unlink(missing_ok=True)

    # 2. DOCX input
    elif ext == ".docx":
        if not zipfile.is_zipfile(input_path):
            raise ValueError("Yaroqsiz .docx fayl (ZIP strukturasi topilmadi — fayl shikastlangan bo‘lishi mumkin).")
        target_ext = output_format if output_format in ("docx", "txt", "pdf") else "docx"
        base_stem = Path(original_name).stem
        suffix = "orig" if to_script == "keep" else to_script
        out_filename = f"{base_stem}-{suffix}.{target_ext}"
        final_path = work_dir / out_filename

        with zipfile.ZipFile(input_path, "r") as zin:
            infos = zin.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise ValueError(".docx ichidagi fayllar soni xavfsizlik limitidan oshdi.")
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ValueError(".docx arxiv ochilgandagi hajmi 300 MB limitdan oshdi.")
            names = [info.filename for info in infos]
            xml_targets = [
                n for n in names
                if re.match(r"^word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$", n, re.I)
            ]
            if not xml_targets:
                raise ValueError(".docx faylda Word hujjat matni topilmadi.")

            probe_parts = []
            early_paras: List[str] = []
            for xn in xml_targets:
                xml_str = zin.read(xn).decode("utf-8", errors="replace")
                if xn.lower() == "word/document.xml":
                    early_paras = _extract_docx_paragraphs(xml_str)
                for m in XML_PROBE_RE.finditer(xml_str):
                    probe_parts.append(_decode_xml(m.group(1)))
                    if sum(len(x) for x in probe_parts) >= 12000:
                        break
                if sum(len(x) for x in probe_parts) >= 12000:
                    break
            detected_from = detect_script(" ".join(probe_parts)) if (not from_script or from_script == "auto") else from_script

        early_src_pages, total_pages = _paginate_paragraphs(early_paras)
        _emit(12, 0, total_pages, stage="detected", det=detected_from, s_pages=early_src_pages, t_pages=total_pages)

        if target_ext == "docx":
            c_chars, c_words, c_preview, _c_lines, s_paras, o_paras = _translit_docx_zip(
                input_path, final_path, detected_from, to_script, apostrophe, preserve_urls, progress_cb
            )
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)
            src_pages, total_pages = _paginate_paragraphs(s_paras)
            out_pages, _ = _paginate_paragraphs(o_paras)

        elif target_ext == "pdf":
            prepared_docx = work_dir / "prepared_for_pdf.docx"
            c_chars, c_words, c_preview, c_lines, s_paras, o_paras = _translit_docx_zip(
                input_path, prepared_docx, detected_from, to_script, apostrophe, preserve_urls, progress_cb
            )
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)
            src_pages, total_pages = _paginate_paragraphs(s_paras)
            out_pages, _ = _paginate_paragraphs(o_paras)
            _emit(85, total_pages, total_pages, stage="packaging")
            ok_lo = _convert_office_to_pdf_via_libreoffice(prepared_docx, final_path, work_dir)
            if not ok_lo:
                warnings.append("LibreOffice o‘rniga matnli PDF eksport ishlatildi.")
                tmp_txt = work_dir / "docx_fallback.txt"
                tmp_txt.write_text("\n".join(c_lines), encoding="utf-8")
                _write_text_to_pdf(tmp_txt, final_path)
                tmp_txt.unlink(missing_ok=True)
            prepared_docx.unlink(missing_ok=True)

        else:  # target_ext == "txt"
            s_paras_txt: List[str] = []
            o_paras_txt: List[str] = []
            with zipfile.ZipFile(input_path, "r") as zin, \
                    final_path.open("w", encoding="utf-8") as txt_fh:
                for idx, xn in enumerate(xml_targets):
                    xml_str = zin.read(xn).decode("utf-8", errors="replace")
                    for p_chunk in xml_str.split("</w:p>"):
                        p_texts = [_decode_xml(m.group(1)) for m in XML_PROBE_RE.finditer(p_chunk)]
                        if p_texts:
                            joined = "".join(p_texts)
                            conv = _convert_or_keep(joined, detected_from, to_script, apostrophe, preserve_urls)
                            total_chars += len(conv)
                            total_words += len(conv.split())
                            _add_preview(conv + "\n")
                            txt_fh.write(conv + "\n")
                            if xn.lower() == "word/document.xml" and len(s_paras_txt) < 300:
                                s_paras_txt.append(joined)
                                o_paras_txt.append(conv)
                    _emit(min(88, int(((idx + 1) / len(xml_targets)) * 85)), idx + 1, len(xml_targets), stage="converting")
            src_pages, total_pages = _paginate_paragraphs(s_paras_txt)
            out_pages, _ = _paginate_paragraphs(o_paras_txt)

    # 3. XLSX input
    elif ext == ".xlsx":
        if not zipfile.is_zipfile(input_path):
            raise ValueError("Yaroqsiz .xlsx fayl (ZIP strukturasi topilmadi — fayl shikastlangan bo‘lishi mumkin).")
        target_ext = output_format if output_format in ("xlsx", "txt", "pdf") else "xlsx"
        base_stem = Path(original_name).stem
        suffix = "orig" if to_script == "keep" else to_script
        out_filename = f"{base_stem}-{suffix}.{target_ext}"
        final_path = work_dir / out_filename

        with zipfile.ZipFile(input_path, "r") as zin:
            infos = zin.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise ValueError(".xlsx ichidagi fayllar soni xavfsizlik limitidan oshdi.")
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ValueError(".xlsx arxiv ochilgandagi hajmi 300 MB limitdan oshdi.")
            names = [info.filename for info in infos]
            probe_parts: List[str] = []
            early_rows: List[str] = []
            if "xl/sharedStrings.xml" in names:
                ss_xml = zin.read("xl/sharedStrings.xml").decode("utf-8", errors="replace")
                for m in XLSX_PROBE_RE.finditer(ss_xml):
                    val = _decode_xml(m.group(1))
                    if val.strip():
                        if len(early_rows) < 200:
                            early_rows.append(val.strip())
                        if sum(len(x) for x in probe_parts) < 12000:
                            probe_parts.append(val)
            else:
                for n in names:
                    if re.match(r"^xl/worksheets/sheet\d+\.xml$", n, re.I):
                        sh_xml = zin.read(n).decode("utf-8", errors="replace")
                        for m in XLSX_PROBE_RE.finditer(sh_xml):
                            val = _decode_xml(m.group(1))
                            if val.strip():
                                if len(early_rows) < 200:
                                    early_rows.append(val.strip())
                                if sum(len(x) for x in probe_parts) < 12000:
                                    probe_parts.append(val)
                        if sum(len(x) for x in probe_parts) >= 12000:
                            break
            detected_from = detect_script(" ".join(probe_parts)) if (not from_script or from_script == "auto") else from_script

        early_src_pages, total_pages = _paginate_paragraphs(early_rows)
        _emit(12, 0, total_pages, stage="detected", det=detected_from, s_pages=early_src_pages, t_pages=total_pages)

        if target_ext == "xlsx":
            c_chars, c_words, c_preview, _c_lines, s_rows, o_rows = _translit_xlsx_zip(
                input_path, final_path, detected_from, to_script, apostrophe, preserve_urls, progress_cb
            )
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)
            src_pages, total_pages = _paginate_paragraphs(s_rows)
            out_pages, _ = _paginate_paragraphs(o_rows)
        elif target_ext == "pdf":
            prepared_xlsx = work_dir / "prepared_for_pdf.xlsx"
            c_chars, c_words, c_preview, c_lines, s_rows, o_rows = _translit_xlsx_zip(
                input_path, prepared_xlsx, detected_from, to_script, apostrophe, preserve_urls, progress_cb
            )
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)
            src_pages, total_pages = _paginate_paragraphs(s_rows)
            out_pages, _ = _paginate_paragraphs(o_rows)
            _emit(85, total_pages, total_pages, stage="packaging")
            ok_lo = _convert_office_to_pdf_via_libreoffice(prepared_xlsx, final_path, work_dir)
            if not ok_lo:
                warnings.append("LibreOffice o‘rniga matnli PDF eksport ishlatildi.")
                tmp_txt = work_dir / "xlsx_fallback.txt"
                tmp_txt.write_text("\n".join(c_lines), encoding="utf-8")
                _write_text_to_pdf(tmp_txt, final_path)
                tmp_txt.unlink(missing_ok=True)
            prepared_xlsx.unlink(missing_ok=True)
        else:  # txt
            tmp_xlsx = work_dir / "tmp_conv.xlsx"
            c_chars, c_words, c_preview, c_lines, s_rows, o_rows = _translit_xlsx_zip(
                input_path, tmp_xlsx, detected_from, to_script, apostrophe, preserve_urls, progress_cb
            )
            tmp_xlsx.unlink(missing_ok=True)
            total_chars = c_chars
            total_words = c_words
            _add_preview(c_preview)
            final_path.write_text("\n".join(o_rows), encoding="utf-8")
            src_pages, total_pages = _paginate_paragraphs(s_rows)
            out_pages, _ = _paginate_paragraphs(o_rows)

    # 4. Structured JSON file
    elif ext == ".json" and total_bytes <= MAX_STRUCTURED_JSON_BYTES:
        encoding = detect_file_encoding(input_path)
        raw_str = input_path.read_text(encoding=encoding, errors="replace")
        try:
            data_obj = json.loads(raw_str)
            buf = []
            _collect_json_sample(data_obj, buf)
            detected_from = detect_script(" ".join(buf)) if (not from_script or from_script == "auto") else from_script
            converted_obj = _convert_json_obj(data_obj, detected_from, to_script, apostrophe, preserve_urls)
            out_str = json.dumps(converted_obj, ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            warnings.append("JSON strukturasi noto‘g‘ri bo‘lgani uchun oddiy matn sifatida o‘girildi.")
            detected_from = detect_script(raw_str[:20000]) if (not from_script or from_script == "auto") else from_script
            out_str = _convert_or_keep(raw_str, detected_from, to_script, apostrophe, preserve_urls)

        src_pages, total_pages = _paginate_paragraphs(raw_str[:60000].splitlines())
        out_pages, _ = _paginate_paragraphs(out_str[:60000].splitlines())
        _emit(40, 1, 2, stage="detected", det=detected_from, s_pages=src_pages, t_pages=total_pages)

        target_ext = "txt" if output_format == "txt" else "json"
        base_stem = Path(original_name).stem
        suffix = "orig" if to_script == "keep" else to_script
        out_filename = f"{base_stem}-{suffix}.{target_ext}"
        final_path = work_dir / out_filename
        final_path.write_text(out_str, encoding="utf-8")
        total_chars = len(out_str)
        total_words = len(out_str.split())
        _add_preview(out_str)

    # 5. Streaming text-based files (supports 2 GB with constant RAM)
    else:
        if ext not in STREAM_TEXT_EXTS:
            raise ValueError(
                f"Fayl formati ({ext}) qo‘llab-quvvatlanmaydi. "
                "Qo‘llab-quvvatlanadigan formatlar: DOCX, PDF, XLSX, TXT, CSV, TSV, JSON, JSONL, SRT, VTT, MD, HTML, XML."
            )
        encoding = detect_file_encoding(input_path)
        detected_from = (
            _detect_script_from_text_file(input_path, encoding)
            if (not from_script or from_script == "auto")
            else from_script
        )
        base_stem = Path(original_name).stem
        out_ext = ext.lstrip(".") if output_format in ("auto", "") else output_format
        if out_ext not in ("txt", "md", "csv", "tsv", "srt", "vtt", "log", "html", "htm", "xml", "jsonl", "pdf", "docx"):
            out_ext = "txt"
        suffix = "orig" if to_script == "keep" else to_script
        out_filename = f"{base_stem}-{suffix}.{out_ext}"
        final_path = work_dir / out_filename

        # Quick source preview sample
        with input_path.open("r", encoding=encoding, errors="replace") as sfh:
            src_sample_lines = []
            acc = 0
            for ln in sfh:
                src_sample_lines.append(ln.rstrip("\r\n"))
                acc += len(ln)
                if acc >= 32000 or len(src_sample_lines) >= 500:
                    break
        early_src_pages, est_pages = _paginate_paragraphs(src_sample_lines)
        if total_bytes > 32000:
            est_pages = max(est_pages, int(total_bytes / 1800) + 1)
        _emit(12, 0, total_bytes, stage="detected", det=detected_from, s_pages=early_src_pages, t_pages=est_pages)

        processed_bytes = 0
        last_pct = -1
        is_jsonl = ext == ".jsonl"
        CHUNK_BYTES = 1024 * 1024
        tmp_txt_out = work_dir / "stream_out.txt" if out_ext in ("pdf", "docx") and ext == ".txt" else final_path
        src_preview_buf: List[str] = []
        src_preview_len = 0

        with input_path.open("rb") as bin_in, \
                tmp_txt_out.open("w", encoding="utf-8") as out_f:
            if is_jsonl:
                for raw_bytes in bin_in:
                    processed_bytes += len(raw_bytes)
                    line = raw_bytes.decode(encoding, errors="replace")
                    if src_preview_len < 32000:
                        take_s = line[: 32000 - src_preview_len]
                        src_preview_buf.append(take_s)
                        src_preview_len += len(take_s)
                    if line.strip():
                        try:
                            obj = json.loads(line)
                            conv_obj = _convert_json_obj(obj, detected_from, to_script, apostrophe, preserve_urls)
                            conv_line = json.dumps(conv_obj, ensure_ascii=False, separators=(",", ":")) + "\n"
                        except Exception:
                            conv_line = _convert_or_keep(line, detected_from, to_script, apostrophe, preserve_urls)
                    else:
                        conv_line = line

                    out_f.write(conv_line)
                    total_chars += len(conv_line)
                    total_words += len(conv_line.split())
                    if preview_len < 60000:
                        _add_preview(conv_line)

                    if total_bytes > 0:
                        pct = min(92, int((processed_bytes / total_bytes) * 90))
                        if pct > last_pct:
                            last_pct = pct
                            _emit(pct, processed_bytes, total_bytes, stage="converting")
            else:
                remainder = b""
                while True:
                    chunk_bytes = bin_in.read(CHUNK_BYTES)
                    if not chunk_bytes and not remainder:
                        break
                    buf = remainder + chunk_bytes
                    if chunk_bytes:
                        split_at = buf.rfind(b"\n")
                        if split_at != -1:
                            process_bytes = buf[: split_at + 1]
                            remainder = buf[split_at + 1 :]
                        else:
                            sp_at = buf.rfind(b" ")
                            if sp_at > len(buf) // 2:
                                process_bytes = buf[: sp_at + 1]
                                remainder = buf[sp_at + 1 :]
                            else:
                                cut = len(buf)
                                while cut > 0 and (buf[cut - 1] & 0xC0) == 0x80:
                                    cut -= 1
                                if cut > 0 and (buf[cut - 1] & 0x80) != 0:
                                    cut -= 1
                                if cut <= 0:
                                    cut = len(buf)
                                process_bytes = buf[:cut]
                                remainder = buf[cut:]
                    else:
                        process_bytes = buf
                        remainder = b""

                    processed_bytes += len(process_bytes)
                    text_chunk = process_bytes.decode(encoding, errors="replace")
                    if src_preview_len < 32000:
                        take_s = text_chunk[: 32000 - src_preview_len]
                        src_preview_buf.append(take_s)
                        src_preview_len += len(take_s)
                    conv_chunk = _convert_or_keep(text_chunk, detected_from, to_script, apostrophe, preserve_urls)
                    out_f.write(conv_chunk)
                    total_chars += len(conv_chunk)
                    total_words += len(conv_chunk.split())
                    if preview_len < 60000:
                        _add_preview(conv_chunk)

                    if total_bytes > 0:
                        pct = min(92, int((processed_bytes / total_bytes) * 90))
                        if pct > last_pct:
                            last_pct = pct
                            _emit(pct, processed_bytes, total_bytes, stage="converting")

        if tmp_txt_out != final_path:
            _emit(94, total_bytes, total_bytes, stage="packaging")
            if out_ext == "pdf":
                _write_text_to_pdf(tmp_txt_out, final_path)
            else:
                _write_text_to_docx(tmp_txt_out, final_path)
            tmp_txt_out.unlink(missing_ok=True)

        src_text_sample = "".join(src_preview_buf)
        out_text_sample = "".join(preview_parts)[:32000]
        src_pages, total_pages = _paginate_paragraphs(src_text_sample.splitlines())
        out_pages, _ = _paginate_paragraphs(out_text_sample.splitlines())
        if total_bytes > 32000:
            total_pages = max(total_pages, est_pages)

    src_flat = "\n".join("\n".join(p) for p in src_pages)
    out_flat = "\n".join("\n".join(p) for p in out_pages)
    changed_chars = estimate_changed_chars(src_flat, out_flat)
    if total_chars > len(out_flat) and len(out_flat) > 0:
        changed_chars = int(changed_chars * (total_chars / len(out_flat)))

    _emit(100, total_bytes, total_bytes, stage="done")

    return {
        "output_path": str(final_path),
        "output_filename": out_filename,
        "output_bytes": final_path.stat().st_size,
        "detected_script": detected_from,
        "chars": total_chars,
        "words": total_words,
        "changed_chars": changed_chars,
        "preview_text": "".join(preview_parts),
        "source_pages": src_pages,
        "output_pages": out_pages,
        "total_pages": total_pages,
        "available_formats": available_formats,
        "output_format": Path(out_filename).suffix.lstrip(".").lower(),
        "elapsed_ms": int((time.time() - t0) * 1000),
        "warnings": warnings,
    }
