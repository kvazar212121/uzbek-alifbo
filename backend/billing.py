import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

ARCHIVE_DIR = Path(os.environ.get("ALIFBO_ARCHIVE_DIR", "/home/gvazar/alifbo-archive"))
BILLING_DB_PATH = Path(os.environ.get("ALIFBO_BILLING_DB", str(ARCHIVE_DIR / "billing.db")))
SECRET_FILE_PATH = ARCHIVE_DIR / ".session_secret"

FREE_LIMIT_BYTES = 20 * 1024 * 1024  # 20 MB gacha bepul
MAX_PAID_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB gacha pulli
SESSION_TTL_SECONDS = 30 * 24 * 3600

SUPPORTED_2GB_FORMATS = [
    "TXT", "DOCX", "PDF", "CSV", "TSV", "JSON", "JSONL", "SRT", "VTT", "MD", "HTML", "XML", "LOG"
]

PLANS: Dict[str, Dict] = {
    "pass_24h": {
        "id": "pass_24h",
        "name": "Bir kunlik ruxsat (2 GB gacha)",
        "price_uzs": 15000,
        "duration_hours": 24,
        "max_bytes": MAX_PAID_BYTES,
        "description": "20 MB dan 2 GB gacha bo‘lgan barcha formatdagi fayllarni 24 soat davomida konvertatsiya qilish.",
    },
    "pro_monthly": {
        "id": "pro_monthly",
        "name": "Oylik Pro (2 GB gacha)",
        "price_uzs": 49000,
        "duration_hours": 24 * 30,
        "max_bytes": MAX_PAID_BYTES,
        "description": "30 kun davomida 2 GB gacha cheksiz fayl, PDF/DOCX/TXT/JSONL va ustuvor server oqimi.",
    },
}

PAYMENT_PROVIDERS = {
    "click": {"id": "click", "label": "Click"},
    "payme": {"id": "payme", "label": "Payme"},
    "uzcard": {"id": "uzcard", "label": "Uzcard / Humo"},
}

_DB_LOCK = threading.RLock()
_SESSION_SECRET_CACHE: Optional[bytes] = None


def _get_session_secret() -> bytes:
    global _SESSION_SECRET_CACHE
    if _SESSION_SECRET_CACHE is not None:
        return _SESSION_SECRET_CACHE
    env_sec = os.environ.get("ALIFBO_SESSION_SECRET", "").strip()
    if env_sec:
        _SESSION_SECRET_CACHE = env_sec.encode("utf-8")
        return _SESSION_SECRET_CACHE
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    if SECRET_FILE_PATH.exists():
        _SESSION_SECRET_CACHE = SECRET_FILE_PATH.read_bytes().strip()
        if _SESSION_SECRET_CACHE:
            return _SESSION_SECRET_CACHE
    generated = secrets.token_hex(32).encode("utf-8")
    SECRET_FILE_PATH.write_bytes(generated)
    try:
        os.chmod(SECRET_FILE_PATH, 0o600)
    except OSError:
        pass
    _SESSION_SECRET_CACHE = generated
    return _SESSION_SECRET_CACHE


def _get_conn() -> sqlite3.Connection:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(BILLING_DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            google_sub TEXT UNIQUE NOT NULL,
            email TEXT NOT NULL,
            name TEXT NOT NULL,
            picture TEXT DEFAULT '',
            plan TEXT NOT NULL DEFAULT 'free',
            pro_until TEXT DEFAULT NULL,
            created_at TEXT NOT NULL,
            last_login_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            plan_id TEXT NOT NULL,
            amount_uzs INTEGER NOT NULL,
            provider TEXT NOT NULL,
            status TEXT NOT NULL,
            provider_tx_id TEXT DEFAULT '',
            checkout_url TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            paid_at TEXT DEFAULT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """
    )
    conn.commit()
    try:
        os.chmod(BILLING_DB_PATH, 0o600)
    except OSError:
        pass
    return conn


def get_google_oauth_config() -> Dict[str, str]:
    return {
        "client_id": os.environ.get("GOOGLE_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("GOOGLE_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.environ.get("GOOGLE_REDIRECT_URI", "").strip(),
    }


def is_google_oauth_ready() -> bool:
    cfg = get_google_oauth_config()
    return bool(cfg["client_id"] and cfg["client_secret"])


def sign_oauth_state(raw_nonce: str) -> str:
    sig = hmac.new(_get_session_secret(), raw_nonce.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{raw_nonce}.{sig}"


def verify_oauth_state(state_value: str) -> bool:
    if not state_value or "." not in state_value:
        return False
    nonce, sig = state_value.rsplit(".", 1)
    expected = hmac.new(_get_session_secret(), nonce.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def build_google_auth_url(redirect_uri: str) -> Tuple[str, str]:
    cfg = get_google_oauth_config()
    if not cfg["client_id"] or not cfg["client_secret"]:
        raise RuntimeError("Google OAuth kalitlari sozlanmagan (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET).")
    nonce = secrets.token_urlsafe(24)
    state = sign_oauth_state(nonce)
    params = urllib.parse.urlencode(
        {
            "client_id": cfg["client_id"],
            "redirect_uri": cfg["redirect_uri"] or redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    return f"https://accounts.google.com/o/oauth2/v2/auth?{params}", state


def exchange_google_code(code: str, redirect_uri: str) -> Dict[str, str]:
    cfg = get_google_oauth_config()
    if not cfg["client_id"] or not cfg["client_secret"]:
        raise RuntimeError("Google OAuth kalitlari sozlanmagan.")
    body = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "redirect_uri": cfg["redirect_uri"] or redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        token_data = json.loads(resp.read().decode("utf-8"))
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("Google access_token olinmadi.")

    u_req = urllib.request.Request(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )
    with urllib.request.urlopen(u_req, timeout=15) as resp:
        info = json.loads(resp.read().decode("utf-8"))
    if not info.get("sub") or not info.get("email"):
        raise RuntimeError("Google foydalanuvchi ma'lumotlari to'liq emas.")
    return {
        "sub": str(info["sub"]),
        "email": str(info["email"]),
        "name": str(info.get("name") or info["email"].split("@")[0]),
        "picture": str(info.get("picture") or ""),
    }


def _hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8") + _get_session_secret()).hexdigest()


def upsert_google_user_and_session(profile: Dict[str, str]) -> Tuple[Dict, str]:
    now_iso = datetime.now(timezone.utc).isoformat()
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_session_token(raw_token)
    expires_at = int(time.time()) + SESSION_TTL_SECONDS

    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM users WHERE google_sub = ?",
                (profile["sub"],),
            ).fetchone()
            if row is None:
                cur = conn.execute(
                    """
                    INSERT INTO users (google_sub, email, name, picture, plan, pro_until, created_at, last_login_at)
                    VALUES (?, ?, ?, ?, 'free', NULL, ?, ?)
                    """,
                    (profile["sub"], profile["email"], profile["name"], profile.get("picture", ""), now_iso, now_iso),
                )
                user_id = cur.lastrowid
            else:
                user_id = row["id"]
                conn.execute(
                    "UPDATE users SET email = ?, name = ?, picture = ?, last_login_at = ? WHERE id = ?",
                    (profile["email"], profile["name"], profile.get("picture", ""), now_iso, user_id),
                )

            conn.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token_hash, user_id, expires_at, now_iso),
            )
            conn.commit()
            user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        finally:
            conn.close()

    return _format_user(user_row), raw_token


def _format_user(row: Optional[sqlite3.Row]) -> Optional[Dict]:
    if row is None:
        return None
    pro_until = row["pro_until"]
    is_pro = False
    if pro_until:
        try:
            dt = datetime.fromisoformat(pro_until)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            is_pro = dt > datetime.now(timezone.utc)
        except Exception:
            is_pro = False
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "picture": row["picture"] or "",
        "plan": row["plan"] if is_pro else "free",
        "pro_until": pro_until if is_pro else None,
        "is_pro": is_pro,
        "max_file_bytes": MAX_PAID_BYTES if is_pro else FREE_LIMIT_BYTES,
    }


def get_user_by_session_token(raw_token: Optional[str]) -> Optional[Dict]:
    if not raw_token:
        return None
    token_hash = _hash_session_token(raw_token)
    now_ts = int(time.time())
    with _DB_LOCK:
        conn = _get_conn()
        try:
            row = conn.execute(
                """
                SELECT u.* FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at > ?
                """,
                (token_hash, now_ts),
            ).fetchone()
            return _format_user(row)
        finally:
            conn.close()


def delete_session_token(raw_token: Optional[str]) -> None:
    if not raw_token:
        return
    token_hash = _hash_session_token(raw_token)
    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            conn.commit()
        finally:
            conn.close()


def build_provider_checkout_url(order: Dict) -> Optional[str]:
    """Hook for Click / Payme / Uzcard integration.

    Future payment integration only needs to build and return the provider URL here
    (reading CLICK_* or PAYME_* environment keys) and call `activate_order()` from
    the provider webhook.
    """
    provider = order["provider"]
    if provider == "click" and os.environ.get("CLICK_MERCHANT_ID") and os.environ.get("CLICK_SERVICE_ID"):
        params = urllib.parse.urlencode(
            {
                "service_id": os.environ["CLICK_SERVICE_ID"],
                "merchant_id": os.environ["CLICK_MERCHANT_ID"],
                "amount": order["amount_uzs"],
                "transaction_param": order["order_id"],
            }
        )
        return f"https://my.click.uz/services/pay?{params}"
    return None


def create_checkout_order(user: Dict, plan_id: str, provider: str) -> Dict:
    if plan_id not in PLANS:
        raise ValueError("Noto‘g‘ri tarif tanlandi.")
    if provider not in PAYMENT_PROVIDERS:
        raise ValueError("Noto‘g‘ri to‘lov usuli tanlandi.")

    plan = PLANS[plan_id]
    order_id = f"ORD-{secrets.token_hex(6).upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    order_stub = {
        "order_id": order_id,
        "user_id": user["id"],
        "plan_id": plan_id,
        "amount_uzs": plan["price_uzs"],
        "provider": provider,
    }
    checkout_url = build_provider_checkout_url(order_stub) or ""
    status = "ready_for_payment" if checkout_url else "awaiting_provider_setup"

    with _DB_LOCK:
        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT INTO orders (order_id, user_id, plan_id, amount_uzs, provider, status, checkout_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (order_id, user["id"], plan_id, plan["price_uzs"], provider, status, checkout_url, now_iso),
            )
            conn.commit()
        finally:
            conn.close()

    return {
        "order_id": order_id,
        "plan": plan,
        "provider": PAYMENT_PROVIDERS[provider],
        "amount_uzs": plan["price_uzs"],
        "status": status,
        "checkout_url": checkout_url or None,
        "payment_gateway_ready": bool(checkout_url),
        "message": (
            "To‘lov sahifasiga o‘tish tayyor."
            if checkout_url
            else f"Buyurtma ({order_id}) yaratildi. To‘lov provayderi ({PAYMENT_PROVIDERS[provider]['label']}) kalitlari ulangach to‘lov sahifasi avtomatik ochiladi."
        ),
    }


def activate_order(order_id: str, provider_tx_id: str = "") -> Dict:
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()
    with _DB_LOCK:
        conn = _get_conn()
        try:
            order = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            if order is None:
                raise ValueError("Buyurtma topilmadi.")
            plan = PLANS.get(order["plan_id"])
            hours = plan["duration_hours"] if plan else 24
            pro_until = (now_dt + timedelta(hours=hours)).isoformat()
            conn.execute(
                "UPDATE orders SET status = 'paid', provider_tx_id = ?, paid_at = ? WHERE order_id = ?",
                (provider_tx_id, now_iso, order_id),
            )
            conn.execute(
                "UPDATE users SET plan = ?, pro_until = ? WHERE id = ?",
                (order["plan_id"], pro_until, order["user_id"]),
            )
            conn.commit()
        finally:
            conn.close()
    return {"activated": True, "order_id": order_id, "pro_until": pro_until}


def get_public_billing_info(user: Optional[Dict]) -> Dict:
    return {
        "free_limit_bytes": FREE_LIMIT_BYTES,
        "max_paid_bytes": MAX_PAID_BYTES,
        "supported_2gb_formats": SUPPORTED_2GB_FORMATS,
        "google_oauth_ready": is_google_oauth_ready(),
        "authenticated": user is not None,
        "user": user,
        "plans": list(PLANS.values()),
        "providers": list(PAYMENT_PROVIDERS.values()),
    }
