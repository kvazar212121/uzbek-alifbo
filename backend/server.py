import json
import os
import re
import shutil
import threading
import time
import urllib.parse
import uuid
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Deque, Dict, Optional

from docx import Document
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from billing import (
    FREE_LIMIT_BYTES,
    SESSION_TTL_SECONDS,
    build_google_auth_url,
    create_checkout_order,
    delete_session_token,
    exchange_google_code,
    get_public_billing_info,
    get_user_by_session_token,
    is_google_oauth_ready,
    upsert_google_user_and_session,
    verify_oauth_state,
)
from processor import estimate_changed_chars, process_file
from spellcheck import add_custom_word, check_text, get_spell_stats
from translit import OFFICIAL_APOSTROPHE, convert, detect_script

SESSION_COOKIE_NAME = "alifbo_session"
OAUTH_STATE_COOKIE = "alifbo_oauth_state"

WORK_ROOT = Path(os.environ.get("ALIFBO_WORK_DIR", "/home/gvazar/uzbek-alifbo/work"))
UPLOADS_DIR = WORK_ROOT / "uploads"
JOBS_DIR = WORK_ROOT / "jobs"
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB max per file
MIN_FREE_DISK_BYTES = 10 * 1024 * 1024 * 1024  # refuse uploads if < 10 GB free
UPLOAD_TTL_SECONDS = 1800  # 30 min for abandoned partial uploads
JOB_TTL_SECONDS = 3600  # 1 hour auto-delete for jobs & files
MAX_ACTIVE_UPLOADS = 40

app = FastAPI(title="Uzbek Alifbo Streaming API", version="2.2.0", docs_url=None, redoc_url=None)

_JOBS_LOCK = threading.Lock()
_JOBS: Dict[str, Dict] = {}
_EXECUTOR = ThreadPoolExecutor(max_workers=2)

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(key: str, max_requests: int, window_sec: float) -> None:
    now = time.time()
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[key]
        while bucket and now - bucket[0] > window_sec:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(status_code=429, detail="Juda ko‘p so‘rov yuborildi. Biroz kutib qayta urining.")
        bucket.append(now)


def _check_disk_space(needed_bytes: int = 0) -> None:
    usage = shutil.disk_usage(str(WORK_ROOT.parent if WORK_ROOT.parent.exists() else Path("/")))
    if usage.free - needed_bytes < MIN_FREE_DISK_BYTES:
        raise HTTPException(status_code=507, detail="Server diskida bo‘sh joy yetarli emas.")


def _ensure_work_dirs() -> None:
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(WORK_ROOT, 0o700)
    except OSError:
        pass


def _safe_filename(name: str) -> str:
    base = Path(name or "hujjat.txt").name
    cleaned = re.sub(r"[^A-Za-z0-9.\u0400-\u04FF\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F_-]+", "_", base)
    return cleaned[:160] or "hujjat.txt"


def _cleanup_old_work() -> None:
    now = time.time()
    for folder, ttl in ((UPLOADS_DIR, UPLOAD_TTL_SECONDS), (JOBS_DIR, JOB_TTL_SECONDS)):
        if not folder.exists():
            continue
        for child in folder.iterdir():
            try:
                if now - child.stat().st_mtime > ttl:
                    if child.is_dir():
                        shutil.rmtree(child, ignore_errors=True)
                    else:
                        child.unlink(missing_ok=True)
            except Exception:
                pass
    with _JOBS_LOCK:
        stale_ids = [
            jid for jid, job in _JOBS.items()
            if now - job.get("created_at", now) > JOB_TTL_SECONDS
        ]
        for jid in stale_ids:
            _JOBS.pop(jid, None)


class TranslitReq(BaseModel):
    text: str
    from_script: str = "auto"
    to_script: str = "latin2026"
    apostrophe: str = OFFICIAL_APOSTROPHE
    preserve_urls: bool = True


class UploadInitReq(BaseModel):
    filename: str
    total_size: int


class UploadCompleteReq(BaseModel):
    upload_id: str
    from_script: str = "auto"
    to_script: str = "latin2026"
    output_format: str = "auto"
    apostrophe: str = OFFICIAL_APOSTROPHE
    preserve_urls: bool = True


class ReconvertReq(BaseModel):
    from_script: Optional[str] = None
    to_script: str = "latin2026"
    output_format: str = "auto"
    apostrophe: str = OFFICIAL_APOSTROPHE
    preserve_urls: bool = True


class SampleStartReq(BaseModel):
    to_script: str = "latin2026"
    output_format: str = "docx"
    apostrophe: str = OFFICIAL_APOSTROPHE
    preserve_urls: bool = True


class SpellcheckReq(BaseModel):
    text: str
    script: str = "auto"


class AddWordReq(BaseModel):
    word: str
    script: str = "auto"


class CheckoutReq(BaseModel):
    plan_id: str
    provider: str = "click"


def _current_user(request: Request):
    return get_user_by_session_token(request.cookies.get(SESSION_COOKIE_NAME))


def _oauth_redirect_uri(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "https"
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or "matn.hubservis.uz"
    return f"{proto}://{host}/api/auth/google/callback"


@app.on_event("startup")
def _on_startup() -> None:
    _ensure_work_dirs()
    _cleanup_old_work()


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "spell": get_spell_stats(),
    }


@app.post("/api/translit")
def translit_endpoint(req: TranslitReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"translit:{ip}", max_requests=120, window_sec=60.0)
    if len(req.text.encode("utf-8")) > 1024 * 1024:
        raise HTTPException(status_code=413, detail="Matn 1 MB dan oshmasligi kerak.")
    t0 = time.time()
    detected = detect_script(req.text) if (not req.from_script or req.from_script == "auto") else req.from_script
    if req.to_script == "keep" or req.to_script == detected:
        result = req.text
    else:
        result = convert(
            req.text,
            from_script=detected,
            to_script=req.to_script,
            apostrophe=req.apostrophe,
            preserve_urls=req.preserve_urls,
            detected_from=detected,
        )
    return {
        "detected_script": detected,
        "to_script": req.to_script,
        "result": result,
        "chars": len(result),
        "words": len(result.split()),
        "changed_chars": estimate_changed_chars(req.text, result),
        "elapsed_ms": int((time.time() - t0) * 1000),
    }


@app.get("/api/auth/me")
def auth_me(request: Request):
    return get_public_billing_info(_current_user(request))


@app.get("/api/auth/google/login")
def google_login(request: Request):
    if not is_google_oauth_ready():
        return RedirectResponse(url="/?auth_notice=google_setup_required", status_code=302)
    url, state = build_google_auth_url(_oauth_redirect_uri(request))
    resp = RedirectResponse(url=url, status_code=302)
    resp.set_cookie(
        OAUTH_STATE_COOKIE,
        state,
        max_age=600,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return resp


@app.get("/api/auth/google/callback")
def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code:
        return RedirectResponse(url="/?auth_notice=google_cancelled", status_code=302)
    cookie_state = request.cookies.get(OAUTH_STATE_COOKIE, "")
    if not cookie_state or cookie_state != state or not verify_oauth_state(state):
        return RedirectResponse(url="/?auth_notice=google_state_invalid", status_code=302)
    try:
        profile = exchange_google_code(code, _oauth_redirect_uri(request))
        _user, raw_token = upsert_google_user_and_session(profile)
    except Exception:
        return RedirectResponse(url="/?auth_notice=google_failed", status_code=302)

    resp = RedirectResponse(url="/?auth_ok=1", status_code=302)
    resp.delete_cookie(OAUTH_STATE_COOKIE, path="/")
    resp.set_cookie(
        SESSION_COOKIE_NAME,
        raw_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return resp


@app.post("/api/auth/logout")
def auth_logout(request: Request):
    delete_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return resp


@app.get("/api/billing/plans")
def billing_plans(request: Request):
    return get_public_billing_info(_current_user(request))


@app.post("/api/billing/checkout")
def billing_checkout(req: CheckoutReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"checkout:{ip}", max_requests=20, window_sec=60.0)
    user = _current_user(request)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="To‘lov qilish uchun avval Google orqali tizimga kiring.",
        )
    try:
        return create_checkout_order(user, req.plan_id, req.provider)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/spellcheck")
def spellcheck_endpoint(req: SpellcheckReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"spell:{ip}", max_requests=60, window_sec=60.0)
    if len(req.text.encode("utf-8")) > 1024 * 1024:
        raise HTTPException(status_code=413, detail="Matn 1 MB dan oshmasligi kerak.")
    return check_text(req.text, script=req.script)


@app.post("/api/spellcheck/add-word")
def spellcheck_add_word(req: AddWordReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"spelladd:{ip}", max_requests=30, window_sec=60.0)
    try:
        return add_custom_word(req.word, script=req.script)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/upload/init")
def upload_init(req: UploadInitReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"init:{ip}", max_requests=15, window_sec=60.0)
    _ensure_work_dirs()
    _cleanup_old_work()
    if req.total_size < 0 or req.total_size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Fayl hajmi ruxsat etilgan 2 GB limitdan oshdi.")
    if req.total_size > FREE_LIMIT_BYTES:
        user = _current_user(request)
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="20 MB dan katta fayllar (2 GB gacha) pulli. Davom etish uchun Google orqali kiring.",
            )
        if not user.get("is_pro"):
            raise HTTPException(
                status_code=402,
                detail="20 MB gacha bepul. 20 MB dan 2 GB gacha fayllar uchun tarifni faollashtiring.",
            )
    _check_disk_space(needed_bytes=min(req.total_size * 2, 4 * 1024 * 1024 * 1024))
    active_uploads = sum(1 for _ in UPLOADS_DIR.iterdir())
    if active_uploads >= MAX_ACTIVE_UPLOADS:
        raise HTTPException(status_code=503, detail="Hozirda yuklash navbati band, birozdan so‘ng urinib ko‘ring.")

    upload_id = uuid.uuid4().hex
    up_dir = UPLOADS_DIR / upload_id
    up_dir.mkdir(parents=True, exist_ok=True)
    safe_name = _safe_filename(req.filename)
    meta = {
        "upload_id": upload_id,
        "filename": safe_name,
        "total_size": req.total_size,
        "received_bytes": 0,
        "created_at": time.time(),
    }
    (up_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (up_dir / "payload.bin").touch()
    return {"upload_id": upload_id, "filename": safe_name}


@app.post("/api/upload/chunk")
async def upload_chunk(
    request: Request,
    upload_id: str = Query(..., pattern=r"^[a-f0-9]{32}$"),
    offset: int = Query(0, ge=0),
):
    up_dir = UPLOADS_DIR / upload_id
    meta_path = up_dir / "meta.json"
    payload_path = up_dir / "payload.bin"
    if not meta_path.exists() or not payload_path.exists():
        raise HTTPException(status_code=404, detail="Yuklash sessiyasi topilmadi.")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if offset > meta.get("total_size", MAX_UPLOAD_BYTES):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri offset.")

    written = 0
    with payload_path.open("r+b") as fh:
        fh.seek(offset)
        async for chunk in request.stream():
            if not chunk:
                continue
            written += len(chunk)
            if offset + written > min(meta.get("total_size", MAX_UPLOAD_BYTES), MAX_UPLOAD_BYTES):
                raise HTTPException(status_code=413, detail="Yuklangan hajm belgilangan limitdan oshdi.")
            fh.write(chunk)

    new_size = max(meta.get("received_bytes", 0), offset + written)
    meta["received_bytes"] = new_size
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    return {"ok": True, "received_bytes": new_size}


def _run_job(
    job_id: str,
    source_path: Path,
    filename: str,
    from_script: str,
    to_script: str,
    output_format: str,
    apostrophe: str,
    preserve_urls: bool,
    cleanup_dir: Optional[Path] = None,
) -> None:
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()

    def _progress(
        pct: int,
        done_val: int,
        total_val: int,
        stage: str = "converting",
        detected_script: Optional[str] = None,
        source_pages=None,
        total_pages: Optional[int] = None,
    ) -> None:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if not job or job.get("cancelled"):
                return
            job["percent"] = pct
            job["stage"] = stage
            job["processed_units"] = done_val
            job["total_units"] = total_val
            if detected_script:
                job["detected_script"] = detected_script
            if source_pages is not None:
                job["source_pages"] = source_pages
            if total_pages is not None:
                job["total_pages"] = total_pages
            elapsed = max(0.2, time.time() - started)
            if pct >= 8 and pct < 100:
                est_total = elapsed / (pct / 100.0)
                job["eta_seconds"] = max(1, int(round(est_total - elapsed)))
            else:
                job["eta_seconds"] = 0 if pct >= 100 else None

    try:
        with _JOBS_LOCK:
            if _JOBS.get(job_id, {}).get("cancelled"):
                return
        res = process_file(
            input_path=source_path,
            original_name=filename,
            work_dir=job_dir,
            from_script=from_script,
            to_script=to_script,
            output_format=output_format,
            apostrophe=apostrophe,
            preserve_urls=preserve_urls,
            progress_cb=_progress,
        )
        with _JOBS_LOCK:
            if _JOBS.get(job_id, {}).get("cancelled"):
                return

        spell_issues_count = 0
        spell_sample = (res.get("preview_text") or "")[:15000]
        if spell_sample.strip() and to_script in ("latin1995", "latin2026", "cyrillic"):
            try:
                sp = check_text(spell_sample, script=to_script, max_issues=50)
                spell_issues_count = sp.get("issues_count", 0)
            except Exception:
                spell_issues_count = 0

        with _JOBS_LOCK:
            if job_id in _JOBS and not _JOBS[job_id].get("cancelled"):
                _JOBS[job_id].update({
                    "status": "done",
                    "stage": "done",
                    "percent": 100,
                    "eta_seconds": 0,
                    "output_path": res["output_path"],
                    "output_filename": res["output_filename"],
                    "output_bytes": res["output_bytes"],
                    "detected_script": res["detected_script"],
                    "chars": res["chars"],
                    "words": res["words"],
                    "changed_chars": res["changed_chars"],
                    "spell_issues_count": spell_issues_count,
                    "preview_text": res["preview_text"],
                    "source_pages": res["source_pages"],
                    "output_pages": res["output_pages"],
                    "total_pages": res["total_pages"],
                    "available_formats": res["available_formats"],
                    "output_format": res["output_format"],
                    "elapsed_ms": res["elapsed_ms"],
                    "warnings": res["warnings"],
                })
    except Exception as exc:
        with _JOBS_LOCK:
            if job_id in _JOBS and not _JOBS[job_id].get("cancelled"):
                _JOBS[job_id].update({
                    "status": "error",
                    "stage": "error",
                    "error": str(exc),
                })
    finally:
        if cleanup_dir is not None:
            shutil.rmtree(cleanup_dir, ignore_errors=True)


@app.post("/api/upload/complete")
def upload_complete(req: UploadCompleteReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"complete:{ip}", max_requests=25, window_sec=60.0)
    if not re.match(r"^[a-f0-9]{32}$", req.upload_id):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri upload_id.")
    up_dir = UPLOADS_DIR / req.upload_id
    meta_path = up_dir / "meta.json"
    payload_path = up_dir / "payload.bin"
    if not meta_path.exists() or not payload_path.exists():
        raise HTTPException(status_code=404, detail="Yuklangan fayl topilmadi.")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    filename = meta["filename"]
    ext = Path(filename).suffix.lower() or ".txt"
    job_id = uuid.uuid4().hex
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Preserve source file inside job_dir for 1 hour so script/format switching needs zero re-upload
    cached_source = job_dir / f"source{ext}"
    shutil.move(str(payload_path), str(cached_source))
    shutil.rmtree(up_dir, ignore_errors=True)

    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "status": "processing",
            "stage": "uploaded",
            "percent": 5,
            "filename": filename,
            "input_bytes": cached_source.stat().st_size,
            "source_path": str(cached_source),
            "from_script": req.from_script,
            "to_script": req.to_script,
            "output_format": req.output_format,
            "apostrophe": req.apostrophe,
            "preserve_urls": req.preserve_urls,
            "cancelled": False,
            "created_at": time.time(),
        }

    _EXECUTOR.submit(
        _run_job,
        job_id,
        cached_source,
        filename,
        req.from_script,
        req.to_script,
        req.output_format,
        req.apostrophe,
        req.preserve_urls,
        None,
    )
    return {"job_id": job_id}


def _build_sample_docx(target_path: Path) -> None:
    doc = Document()
    doc.add_heading("Oʻzbekiston Respublikasi Prezidentining qarori", level=1)
    doc.add_heading("Yoshlar siyosatini amalga oshirish chora-tadbirlari toʻgʻrisida", level=2)
    paragraphs = [
        "Mamlakatimizda yoshlarga oid davlat siyosatini izchil amalga oshirish, ularning bilim va koʻnikmalarini oshirish hamda bandligini taʼminlash maqsadida:",
        "1. Oliy taʼlim muassasalarida yoshlar bilan ishlash boʻyicha prorektor lavozimi joriy etilsin.",
        "2. Mahalla, xotin-qizlar va yoshlar bilan ishlash tizimi choʻqqisiga chiqarilsin hamda shaharchalarda yangi markazlar ochilsin.",
        "3. Barcha hududlarda raqamli taʼlim, xorijiy tillar va kasb-hunarga oʻqitish dasturlari bosqichma-bosqich kengaytirilsin.",
        "4. Qishloq va tuman markazlarida kutubxonalar faoliyati takomillashtirilib, zamonaviy axborot-resurs bazasi shakllantirilsin.",
    ]
    for p in paragraphs:
        doc.add_paragraph(p)
    doc.add_page_break()
    doc.add_heading("Ijro mexanizmi va moliyalashtirish tartibi", level=2)
    extra = [
        "5. Har bir shahar va tumanda yoshlar tadbirkorligini qoʻllab-quvvatlash jamgʻarmasi orqali imtiyozli loyihalar moliyalashtirilsin.",
        "6. Qashqadaryo, Samarqand, Fargʻona va Toshkent shahrida innovatsion texnoparklar tashkil etish rejalashtirilsin.",
        "7. Mazkur qarorning ijrosini nazorat qilish Oʻzbekiston Respublikasi Bosh vaziri zimmasiga yuklansin.",
    ]
    for p in extra:
        doc.add_paragraph(p)
    doc.save(str(target_path))


@app.post("/api/sample/start")
def start_sample_job(req: SampleStartReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"sample:{ip}", max_requests=30, window_sec=60.0)
    _ensure_work_dirs()
    _cleanup_old_work()

    job_id = uuid.uuid4().hex
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    filename = "namuna_hujjat.docx"
    sample_path = job_dir / "source.docx"
    _build_sample_docx(sample_path)

    with _JOBS_LOCK:
        _JOBS[job_id] = {
            "job_id": job_id,
            "status": "processing",
            "stage": "uploaded",
            "percent": 10,
            "filename": filename,
            "input_bytes": sample_path.stat().st_size,
            "source_path": str(sample_path),
            "from_script": "auto",
            "to_script": req.to_script,
            "output_format": req.output_format,
            "apostrophe": req.apostrophe,
            "preserve_urls": req.preserve_urls,
            "cancelled": False,
            "created_at": time.time(),
        }

    _EXECUTOR.submit(
        _run_job,
        job_id,
        sample_path,
        filename,
        "auto",
        req.to_script,
        req.output_format,
        req.apostrophe,
        req.preserve_urls,
        None,
    )
    return {"job_id": job_id, "filename": filename, "input_bytes": sample_path.stat().st_size}


@app.post("/api/jobs/{job_id}/reconvert")
def reconvert_job(job_id: str, req: ReconvertReq, request: Request):
    ip = _client_ip(request)
    _check_rate_limit(f"reconvert:{ip}", max_requests=30, window_sec=60.0)
    if not re.match(r"^[a-f0-9]{32}$", job_id):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri job_id.")
    with _JOBS_LOCK:
        old = _JOBS.get(job_id)
        if not old:
            raise HTTPException(status_code=404, detail="Vazifa topilmadi yoki 1 soatlik muddati tugagan.")
        src_str = old.get("source_path")
        filename = old.get("filename") or "hujjat.txt"
        from_script = req.from_script or old.get("from_script") or "auto"

    if not src_str or not Path(src_str).exists():
        raise HTTPException(status_code=404, detail="Asl fayl muddati tugagan. Iltimos, faylni qayta yuklang.")

    new_job_id = uuid.uuid4().hex
    new_job_dir = JOBS_DIR / new_job_id
    new_job_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(src_str).suffix or ".txt"
    new_source = new_job_dir / f"source{ext}"
    shutil.copy2(src_str, new_source)

    with _JOBS_LOCK:
        _JOBS[new_job_id] = {
            "job_id": new_job_id,
            "status": "processing",
            "stage": "uploaded",
            "percent": 10,
            "filename": filename,
            "input_bytes": new_source.stat().st_size,
            "source_path": str(new_source),
            "from_script": from_script,
            "to_script": req.to_script,
            "output_format": req.output_format,
            "apostrophe": req.apostrophe,
            "preserve_urls": req.preserve_urls,
            "cancelled": False,
            "created_at": time.time(),
        }

    _EXECUTOR.submit(
        _run_job,
        new_job_id,
        new_source,
        filename,
        from_script,
        req.to_script,
        req.output_format,
        req.apostrophe,
        req.preserve_urls,
        None,
    )
    return {"job_id": new_job_id}


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    if not re.match(r"^[a-f0-9]{32}$", job_id):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri job_id.")
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return {"ok": True}
        job["cancelled"] = True
        job["status"] = "cancelled"
        job["stage"] = "cancelled"
    return {"ok": True}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if not re.match(r"^[a-f0-9]{32}$", job_id):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri job_id.")
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Vazifa topilmadi.")
        resp = {k: v for k, v in job.items() if k not in ("output_path", "source_path", "cancelled")}
    if resp.get("status") == "done":
        resp["download_url"] = f"api/jobs/{job_id}/download"
    return resp


@app.get("/api/jobs/{job_id}/download")
def download_job(job_id: str):
    if not re.match(r"^[a-f0-9]{32}$", job_id):
        raise HTTPException(status_code=400, detail="Noto‘g‘ri job_id.")
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Vazifa topilmadi.")
        if job.get("status") != "done" or not job.get("output_path"):
            raise HTTPException(status_code=409, detail="Fayl hali tayyor emas.")
        out_path = Path(job["output_path"])
        out_name = job.get("output_filename") or out_path.name

    if not out_path.exists():
        raise HTTPException(status_code=404, detail="Tayyor fayl o‘chirilgan yoki muddati tugagan.")

    ascii_fallback = re.sub(r"[^A-Za-z0-9._-]+", "_", out_name) or "natija"
    utf8_quoted = urllib.parse.quote(out_name)
    return FileResponse(
        path=str(out_path),
        filename=out_name,
        media_type="application/octet-stream",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "Content-Disposition": f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{utf8_quoted}",
        },
    )
