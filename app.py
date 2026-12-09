"""Lũ Đến Tin Đến - ứng dụng web (Flask + SQLite).

Chạy:  python app.py   rồi mở http://127.0.0.1:5000
"""
import csv
import io
import json
import math
import os
import re
import sqlite3
import time
import uuid
import hashlib
import secrets
from collections import defaultdict, deque
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from flask.sessions import SecureCookieSessionInterface
from werkzeug.security import check_password_hash, generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))


def load_env(path=os.path.join(BASE, ".env")):
    """Đọc file .env đơn giản (KEY=VALUE), không cần cài thêm thư viện."""
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()
import ai  # noqa: E402  (phải import sau load_env)

DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE, "data", "app.db"))
UPLOAD_DIR = os.path.join(BASE, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

class HTTPSAwareSessionInterface(SecureCookieSessionInterface):
    def get_cookie_secure(self, application):
        return request.is_secure or application.config["SESSION_COOKIE_SECURE"]


app = Flask(__name__)
secret_key = os.environ.get("SECRET_KEY", "").strip()
if not secret_key or secret_key == "doi-khoa-nay-truoc-khi-trien-khai":
    raise RuntimeError("Set a non-default SECRET_KEY in .env before startup.")
app.secret_key = secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "").strip().lower() in ("1", "true", "yes")
app.session_interface = HTTPSAwareSessionInterface()
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
app.config["TEMPLATES_AUTO_RELOAD"] = True


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://unpkg.com https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://unpkg.com https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        "font-src 'self' data: https://fonts.gstatic.com; "
        "img-src 'self' data: blob: https://unpkg.com https://cdn.jsdelivr.net https://tile.openstreetmap.org https://*.tile.openstreetmap.org; "
        "connect-src 'self' https://tile.openstreetmap.org https://*.tile.openstreetmap.org https://router.project-osrm.org; "
        "media-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
    )
    return response


@app.before_request
def protect_csrf():
    if request.method != "POST":
        return
    expected = session.get("_csrf_token")
    supplied = request.form.get("_csrf_token") or request.headers.get("X-CSRF-Token")
    if not expected or not supplied or not secrets.compare_digest(expected, supplied):
        abort(400)


STATUSES = ["Mới tiếp nhận", "Chờ xác minh", "Đã xác minh", "Đang xử lý",
            "Đã hỗ trợ", "Không liên lạc được", "Đã hủy / Tin trùng"]
TERMINAL_STATUSES = ("Đã hỗ trợ", "Đã hủy / Tin trùng")
ALLOWED_MIME = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "jfif": "image/jpeg",
    "png": "image/png", "webp": "image/webp", "heic": "image/heic",
    "heif": "image/heif", "bmp": "image/bmp",
    "mp3": "audio/mp3", "wav": "audio/wav", "m4a": "audio/mp4",
    "ogg": "audio/ogg", "aac": "audio/aac",
}

def _upload_signature_matches(ext, data):
    if ext in ("jpg", "jpeg", "jfif"):
        return data.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == "webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext == "bmp":
        return data.startswith(b"BM")
    if ext in ("heic", "heif"):
        return len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in {
            b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1"
        }
    if ext == "mp3":
        return data.startswith(b"ID3") or (
            len(data) >= 2 and data[0] == 0xff and data[1] & 0xe0 == 0xe0
        )
    if ext == "wav":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    if ext == "m4a":
        return len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in {
            b"M4A ", b"M4B ", b"M4P ", b"mp42", b"isom"
        }
    if ext == "ogg":
        return data.startswith(b"OggS")
    if ext == "aac":
        return len(data) >= 2 and data[0] == 0xff and data[1] & 0xf6 == 0xf0
    return False



SCHEMA = """
CREATE TABLE IF NOT EXISTS reports(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT UNIQUE, raw_text TEXT, source TEXT, attachment TEXT,
  created_at TEXT, processed_at TEXT,
  location TEXT, people_count INTEGER, vulnerable TEXT, needs TEXT, water_level TEXT, danger_signs TEXT,
  priority TEXT, reason TEXT, confidence REAL, missing_fields TEXT, needs_verification INTEGER DEFAULT 0,
  ai_json TEXT, ai_priority TEXT,
  status TEXT DEFAULT 'Mới tiếp nhận', verified INTEGER DEFAULT 0, assigned_to TEXT,
  verified_at TEXT, verified_by TEXT, status_updated_at TEXT, status_updated_by TEXT,
  group_id INTEGER, edited_by_human INTEGER DEFAULT 0, ai_error TEXT
);
CREATE TABLE IF NOT EXISTS dup_suggestions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, a_id INTEGER, b_id INTEGER, score REAL, state TEXT DEFAULT 'chờ',
  UNIQUE(a_id, b_id)
);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, report_id INTEGER, at TEXT, actor TEXT, action TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS p1_alert_ack(
  report_id INTEGER PRIMARY KEY, acknowledged_at TEXT NOT NULL, acknowledged_by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  pin TEXT NOT NULL,
  role TEXT DEFAULT 'staff',
  approved INTEGER DEFAULT 0,
  created_at TEXT
);
"""

# Cột GPS riêng (NULL với dữ liệu cũ - tin cũ vẫn đọc tọa độ từ raw_text, xem report_gps)
GPS_COLUMNS = [
    ("latitude", "REAL"), ("longitude", "REAL"), ("location_accuracy", "REAL"),
    ("location_source", "TEXT"), ("location_captured_at", "TEXT"),
]
STATUS_COLUMNS = [
    ("verified_at", "TEXT"), ("verified_by", "TEXT"),
    ("status_updated_at", "TEXT"), ("status_updated_by", "TEXT"),
]


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def init_db():
    c = sqlite3.connect(DB_PATH)
    c.executescript(SCHEMA)
    # Thêm cột GPS riêng cho DB cũ (chỉ ADD COLUMN, không xóa/sửa dữ liệu hiện có)
    have = {row[1] for row in c.execute("PRAGMA table_info(reports)")}
    for col, typ in GPS_COLUMNS:
        if col not in have:
            c.execute(f"ALTER TABLE reports ADD COLUMN {col} {typ}")
    for col, typ in STATUS_COLUMNS:
        if col not in have:
            c.execute(f"ALTER TABLE reports ADD COLUMN {col} {typ}")
    c.execute("UPDATE reports SET status='Mới tiếp nhận' WHERE status='Chờ xử lý'")
    c.execute("UPDATE reports SET status='Đã hỗ trợ' WHERE status='Đã hoàn thành'")
    c.execute("""UPDATE reports SET verified_at=(SELECT at FROM events WHERE events.report_id=reports.id
               AND events.action='Xác minh' ORDER BY events.id DESC LIMIT 1)
               WHERE verified=1 AND verified_at IS NULL""")
    c.execute("""UPDATE reports SET verified_by=(SELECT actor FROM events WHERE events.report_id=reports.id
               AND events.action='Xác minh' ORDER BY events.id DESC LIMIT 1)
               WHERE verified=1 AND verified_by IS NULL""")
    c.execute("""UPDATE reports SET status_updated_at=(SELECT at FROM events WHERE events.report_id=reports.id
               AND events.action='Đổi trạng thái' ORDER BY events.id DESC LIMIT 1)
               WHERE status_updated_at IS NULL""")
    c.execute("""UPDATE reports SET status_updated_by=(SELECT actor FROM events WHERE events.report_id=reports.id
               AND events.action='Đổi trạng thái' ORDER BY events.id DESC LIMIT 1)
               WHERE status_updated_by IS NULL""")
    c.execute("UPDATE reports SET status_updated_at=created_at WHERE status_updated_at IS NULL")
    officer_pin = os.environ.get("OFFICER_PIN", "").strip()
    user_count = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        if not officer_pin:
            raise RuntimeError("Set OFFICER_PIN in .env before first startup.")
        admin_hash = generate_password_hash(officer_pin)
        c.execute("INSERT INTO users(username, pin, role, approved, created_at) VALUES(?,?,?,?,?)",
                  ("admin", admin_hash, "admin", 1, now()))
    elif officer_pin:
        admin_hash = generate_password_hash(officer_pin)
        c.execute("UPDATE users SET pin=? WHERE LOWER(username)='admin'", (admin_hash,))
    c.commit()
    c.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(report_id, actor, action, detail=""):
    db().execute("INSERT INTO events(report_id, at, actor, action, detail) VALUES(?,?,?,?,?)",
                 (report_id, now(), actor, action, detail))


# ---------------------------------------------------------------- đăng nhập cán bộ
# ---------------------------------------------------------------- đăng nhập, đăng ký & duyệt cán bộ
def _hash_pin(pin):
    return generate_password_hash(pin)


def _verify_pin(stored, raw):
    if not stored or not raw:
        return False
    if stored.startswith("sha256:"):
        legacy = "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return secrets.compare_digest(stored, legacy)
    try:
        return check_password_hash(stored, raw)
    except (ValueError, TypeError):
        return secrets.compare_digest(stored, raw)


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not session.get("user") or session.get("role") not in ("admin", "staff"):
            session.clear()
            return redirect(url_for("login", next=request.path))
        active = db().execute(
            "SELECT role FROM users WHERE LOWER(username)=LOWER(?) AND approved=1",
            (session["user"],),
        ).fetchone()
        if not active or active["role"] != session["role"]:
            session.clear()
            return redirect(url_for("login", next=request.path))
        return f(*a, **kw)
    return wrapper


_PIN_ATTEMPTS = defaultdict(deque)
_PIN_MAX_ATTEMPTS = 5
_PIN_WINDOW_SECONDS = 300
_SUBMIT_ATTEMPTS = defaultdict(deque)
_SUBMIT_MAX_ATTEMPTS = 5
_SUBMIT_WINDOW_SECONDS = 600
_MAX_ATTEMPT_KEYS = 10000


def _prune_attempts(store, window_seconds):
    current = time.monotonic()
    for key in list(store):
        attempts = store[key]
        while attempts and current - attempts[0] >= window_seconds:
            attempts.popleft()
        if not attempts:
            store.pop(key, None)
    return current


def _retry_after(store, key, limit, window_seconds):
    current = _prune_attempts(store, window_seconds)
    attempts = store.get(key)
    if not attempts or len(attempts) < limit:
        return 0
    return max(1, math.ceil(window_seconds - (current - attempts[0])))


def _record_attempt(store, key, window_seconds):
    current = _prune_attempts(store, window_seconds)
    if key not in store and len(store) >= _MAX_ATTEMPT_KEYS:
        store.pop(next(iter(store)), None)
    store[key].append(current)


def _pin_retry_after(client_key):
    return _retry_after(_PIN_ATTEMPTS, client_key, _PIN_MAX_ATTEMPTS, _PIN_WINDOW_SECONDS)


def _record_pin_failure(client_key):
    _record_attempt(_PIN_ATTEMPTS, client_key, _PIN_WINDOW_SECONDS)


def _clear_pin_failures(client_key):
    _PIN_ATTEMPTS.pop(client_key, None)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        name = (request.form.get("username") or request.form.get("name") or "").strip()
        client_key = (request.remote_addr or "unknown", name.lower())
        retry_after = _pin_retry_after(client_key)
        if retry_after:
            flash("Quá nhiều lần nhập sai PIN. Vui lòng chờ trước khi thử lại.")
            return render_template("login.html"), 429, {"Retry-After": str(retry_after)}
        pin_env = os.environ.get("OFFICER_PIN", "").strip()
        pin = request.form.get("pin", "").strip()
        if not name or not pin:
            _record_pin_failure(client_key)
            flash("Nhập đầy đủ tên người trực và mã PIN.")
            return render_template("login.html")

        d = db()
        u = d.execute("SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (name,)).fetchone()
        if u:
            if not _verify_pin(u["pin"], pin):
                _record_pin_failure(client_key)
                flash("Sai mã PIN.")
            elif not u["approved"]:
                flash("Tài khoản của bạn đang chờ Quản trị viên (Admin) phê duyệt.")
            else:
                _PIN_ATTEMPTS.pop(client_key, None)
                if u["pin"].startswith("sha256:"):
                    d.execute("UPDATE users SET pin=? WHERE id=?", (_hash_pin(pin), u["id"]))
                    d.commit()
                session.clear()
                session["user"] = u["username"]
                session["role"] = u["role"]
                return redirect(request.args.get("next") or url_for("dashboard"))
        elif name.lower() == "admin" and pin_env and secrets.compare_digest(pin, pin_env):
            _clear_pin_failures(client_key)
            session.clear()
            session["user"] = name
            session["role"] = "admin"
            return redirect(request.args.get("next") or url_for("dashboard"))
        else:
            _record_pin_failure(client_key)
            flash("Tài khoản không tồn tại hoặc sai mã PIN.")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        pin = request.form.get("pin", "").strip()
        pin_confirm = request.form.get("pin_confirm", "").strip()
        if not (2 <= len(username) <= 32):
            flash("Tên đăng nhập phải từ 2 đến 32 ký tự.")
        elif len(pin) < 4:
            flash("Mã PIN phải có ít nhất 4 ký tự.")
        elif pin != pin_confirm:
            flash("Mã PIN nhập lại không khớp.")
        else:
            d = db()
            if d.execute("SELECT 1 FROM users WHERE LOWER(username)=LOWER(?)", (username,)).fetchone():
                flash("Tên đăng nhập này đã tồn tại, vui lòng chọn tên khác.")
            else:
                d.execute("INSERT INTO users(username, pin, role, approved, created_at) VALUES(?,?,?,?,?)",
                          (username, _hash_pin(pin), "staff", 0, now()))
                d.commit()
                flash("Đã gửi yêu cầu đăng ký! Vui lòng chờ Admin phê duyệt trước khi đăng nhập.")
                return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/admin/users", methods=["GET", "POST"])
@login_required
def admin_users():
    if session.get("role") != "admin":
        flash("Chỉ Quản trị viên (Admin) mới có quyền truy cập trang này.")
        return redirect(url_for("dashboard"))

    d = db()
    if request.method == "POST":
        action = request.form.get("action")
        uid = request.form.get("uid")
        if action == "create":
            uname = request.form.get("username", "").strip()
            upin = request.form.get("pin", "").strip()
            urole = request.form.get("role") if request.form.get("role") in ("admin", "staff") else "staff"
            if not (2 <= len(uname) <= 32) or len(upin) < 4:
                flash("Tên đăng nhập (2–32 ký tự) hoặc mật khẩu (tối thiểu 4 ký tự) chưa hợp lệ.")
            elif d.execute("SELECT 1 FROM users WHERE LOWER(username)=LOWER(?)", (uname,)).fetchone():
                flash("Tên đăng nhập đã tồn tại.")
            else:
                d.execute("INSERT INTO users(username, pin, role, approved, created_at) VALUES(?,?,?,?,?)",
                          (uname, _hash_pin(upin), urole, 1, now()))
                d.commit()
                flash(f"Đã cấp tài khoản {uname}.")
        elif action == "approve" and uid:
            d.execute("UPDATE users SET approved=1 WHERE id=?", (uid,))
            d.commit()
            flash("Đã phê duyệt tài khoản cán bộ.")
        elif action == "revoke" and uid:
            d.execute("UPDATE users SET approved=0 WHERE id=? AND LOWER(username) NOT IN ('admin', LOWER(?))",
                      (uid, session["user"]))
            d.commit()
            flash("Đã tạm khóa tài khoản.")
        elif action == "delete" and uid:
            d.execute("DELETE FROM users WHERE id=? AND LOWER(username) NOT IN ('admin', LOWER(?))",
                      (uid, session["user"]))
            d.commit()
            flash("Đã xóa tài khoản.")
        return redirect(url_for("admin_users"))

    users = d.execute("SELECT * FROM users ORDER BY approved ASC, id DESC").fetchall()
    return render_template("admin_users.html", users=users)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("submit"))

# ---------------------------------------------------------------- lưu kết quả AI
def j(x):
    return json.dumps(x, ensure_ascii=False)


def store_analysis(report_id, res, err=None):
    d = db()
    d.execute("""UPDATE reports SET processed_at=?, location=?, people_count=?, vulnerable=?, needs=?, water_level=?,
                 danger_signs=?, priority=?, ai_priority=?, reason=?, confidence=?, missing_fields=?, needs_verification=?,
                 ai_json=?, ai_error=? WHERE id=?""",
              (now(), res.get("location"), res.get("people_count"), j(res["vulnerable"]), j(res["needs"]),
               res.get("water_level"), j(res["danger_signs"]), res["priority"], res["priority"], res["reason"],
               res["confidence"], j(res["missing_fields"]), int(res["needs_verification"]), j(res), err, report_id))
    log(report_id, "AI", "Phân tích", f"{res['priority']} | độ tin cậy {res['confidence']:.2f}"
        + (" | quy tắc an toàn nâng mức" if res.get("safety_override") else ""))


def find_duplicates(report_id):
    d = db()
    me = d.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()
    if not me:
        return []
    cutoff = (datetime.now() - timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
    candidates = []
    rows = d.execute(
        "SELECT * FROM reports WHERE id<>? AND processed_at IS NOT NULL AND status NOT IN (?,?) AND created_at>=?",
        (report_id, *TERMINAL_STATUSES, cutoff),
    )
    for other in rows:
        score = ai.similarity(dict(me), dict(other), use_ai=False)
        if score >= ai.DUP_THRESHOLD:
            a, b = sorted([report_id, other["id"]])
            d.execute("INSERT OR IGNORE INTO dup_suggestions(a_id,b_id,score) VALUES(?,?,?)", (a, b, score))
        elif 0.3 <= score < ai.DUP_THRESHOLD:
            candidates.append((score, other))
    return [(score, report_id, other) for score, other in candidates]


def new_code():
    return "T" + datetime.now().strftime("%d%H%M") + "-" + uuid.uuid4().hex[:4].upper()


def _run_ai_with_recovery(texts, attachments):
    """Gọi AI theo lô; nếu Gemini lỗi, dùng Rules cho cả lô và ghi nhận cần xác minh."""
    payload = [{"text": t, "attachment": (a[0], a[1]) if a else None} for t, a in zip(texts, attachments)]
    try:
        return ai.analyze_batch(payload), None
    except Exception as batch_err:  # noqa: BLE001
        if ai.default_ai_mode() != "gemini" or not ai._api_key():
            fallback = [ai.apply_safety_rules(ai.rules_analyze(t), t) for t in texts]
            for r in fallback:
                r["reason"] = "Gọi AI thất bại, tạm dùng bộ luật từ khóa. Cần xác minh."
                r["confidence"] = 0.3
                r["needs_verification"] = True
            return fallback, str(batch_err)

        results = []
        for t in texts:
            r = ai.apply_safety_rules(ai.rules_analyze(t), t)
            r["reason"] = "Gemini xử lý lô thất bại; tạm dùng Rules. Cần xác minh."
            r["confidence"] = 0.3
            r["needs_verification"] = True
            results.append(r)
        return results, str(batch_err)


def create_reports(texts, source, attachments=None, actor="người dân", geo=None):
    """Tạo nhiều tin, phân tích theo lô, trả về (ids, giây, err).

    geo (tùy chọn): dict từ parse_geo_form -> lưu vào các cột GPS riêng.
    """
    attachments = attachments or [None] * len(texts)
    geo = geo or {}
    d = db()
    ids = []
    for t, att in zip(texts, attachments):
        cur = d.execute("""INSERT INTO reports(code, raw_text, source, attachment, created_at, status,
                           latitude, longitude, location_accuracy, location_source, location_captured_at)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (new_code(), t, source, att[2] if att else None, now(), "Mới tiếp nhận",
                         geo.get("latitude"), geo.get("longitude"), geo.get("accuracy"),
                         geo.get("source"), geo.get("captured_at")))
        ids.append(cur.lastrowid)
        log(cur.lastrowid, actor, "Tiếp nhận", f"nguồn: {source}")
    d.commit()
    t0 = time.time()
    results, err = _run_ai_with_recovery(texts, attachments)
    for rid, r in zip(ids, results):
        store_analysis(rid, r, err)
    d.commit()
    duplicate_candidates = {}
    for rid in ids:
        for score, candidate_id, other in find_duplicates(rid):
            pair = tuple(sorted((candidate_id, other["id"])))
            if pair not in duplicate_candidates or score > duplicate_candidates[pair][0]:
                duplicate_candidates[pair] = (score, candidate_id, other)
    is_demo_import = source == "bộ dữ liệu mẫu"
    if not is_demo_import and ai.default_ai_mode() == "gemini" and ai._api_key():
        for _, candidate_id, other in sorted(duplicate_candidates.values(), key=lambda item: item[0], reverse=True)[:3]:
            me = db().execute("SELECT * FROM reports WHERE id=?", (candidate_id,)).fetchone()
            score = ai.similarity(dict(me), dict(other), use_ai=True)
            if score >= ai.DUP_THRESHOLD:
                a, b = sorted([candidate_id, other["id"]])
                db().execute("INSERT OR IGNORE INTO dup_suggestions(a_id,b_id,score) VALUES(?,?,?)", (a, b, score))
    d.commit()
    return ids, round(time.time() - t0, 1), err


def _finite(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def parse_geo_form(form):
    """Đọc + kiểm tra GPS từ form. Trả về (geo|None, lỗi|None).

    GPS không bắt buộc: không có tọa độ -> (None, None). Có tọa độ nhưng sai -> (None, thông báo lỗi).
    """
    lat_s = form.get("latitude", "").strip()
    lon_s = form.get("longitude", "").strip()
    if not lat_s and not lon_s:  # tương thích form cũ: gps="lat,lon"
        legacy_gps = form.get("gps", "").strip()
        if not legacy_gps:
            return None, None
        m = re.fullmatch(r"\s*(-?\d{1,3}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*", legacy_gps)
        if not m:
            return None, "Tọa độ GPS không hợp lệ. Hãy lấy lại vị trí hoặc nhập địa chỉ."
        lat_s, lon_s = m.group(1), m.group(2)
    lat, lon = _finite(lat_s), _finite(lon_s)
    if lat is None or lon is None:
        return None, "Tọa độ GPS không hợp lệ (không phải số). Hãy lấy lại vị trí hoặc nhập địa chỉ."
    if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        return None, "Tọa độ GPS ngoài phạm vi cho phép (vĩ độ -90..90, kinh độ -180..180). Hãy lấy lại vị trí hoặc nhập địa chỉ."
    if abs(lat) < 1e-6 and abs(lon) < 1e-6:
        return None, "Tọa độ GPS mặc định không hợp lệ. Hãy lấy lại vị trí hoặc nhập địa chỉ."
    if not (8.0 <= lat <= 23.5 and 102.0 <= lon <= 110.5):
        return None, "Vị trí GPS nằm ngoài phạm vi Việt Nam. Hãy kiểm tra lại GPS hoặc nhập địa chỉ bằng chữ."
    acc_s = form.get("location_accuracy", "").strip()
    acc = _finite(acc_s) if acc_s else None
    if acc_s and (acc is None or not (0 <= acc <= 1_000_000)):
        return None, "Độ chính xác GPS không hợp lệ. Hãy lấy lại vị trí."
    # Thời điểm lấy GPS: dùng độ lệch (lúc gửi - lúc lấy) tính theo đồng hồ máy người dùng,
    # rồi trừ vào giờ server, để không phụ thuộc đồng hồ máy người dùng bị sai.
    captured = None
    cap_ms, sent_ms = _finite(form.get("location_captured_at", "")), _finite(form.get("client_sent_at", ""))
    if cap_ms is not None and sent_ms is not None:
        age = (sent_ms - cap_ms) / 1000.0
        if -5 <= age <= 86400:
            captured = datetime.fromtimestamp(time.time() - max(age, 0)).strftime("%Y-%m-%d %H:%M:%S")
    source = form.get("location_source", "").strip()
    if source not in ("gps", "gps_adjusted"):
        source = "gps"
    return {"latitude": round(lat, 6), "longitude": round(lon, 6),
            "accuracy": round(acc, 1) if acc is not None else None,
            "source": source, "captured_at": captured}, None


# ---------------------------------------------------------------- người dân gửi tin
@app.route("/", methods=["GET"])
def home():
    return redirect(url_for("dashboard") if session.get("user") else url_for("submit"))


@app.route("/submit", methods=["GET", "POST"])
def submit():
    if request.method == "POST":
        client_ip = request.remote_addr or "unknown"
        retry_after = _retry_after(_SUBMIT_ATTEMPTS, client_ip, _SUBMIT_MAX_ATTEMPTS, _SUBMIT_WINDOW_SECONDS)
        if retry_after:
            flash("Đã vượt quá số lần gửi cho phép. Vui lòng chờ trước khi gửi lại.")
            return render_template("submit.html"), 429, {"Retry-After": str(retry_after)}
        _record_attempt(_SUBMIT_ATTEMPTS, client_ip, _SUBMIT_WINDOW_SECONDS)
        text = request.form.get("text", "").strip()
        contact = request.form.get("contact", "").strip()
        files = [upload for _, upload in request.files.items(multi=True)]
        if len(files) > 1:
            flash("Mỗi lần gửi chỉ nhận một tệp đính kèm.")
            return redirect(url_for("submit"))
        f = files[0] if files else None
        att = None
        if f and f.filename:
            if f.name != "file" or "." not in f.filename:
                flash("Tệp đính kèm không hợp lệ.")
                return redirect(url_for("submit"))
            ext = f.filename.rsplit(".", 1)[-1].lower()
            if ext not in ALLOWED_MIME:
                flash("Chỉ nhận ảnh hoặc tệp ghi âm được hỗ trợ.")
                return redirect(url_for("submit"))
            data = f.stream.read(MAX_UPLOAD_BYTES + 1)
            if len(data) > MAX_UPLOAD_BYTES:
                flash("Tệp đính kèm vượt quá giới hạn 12 MB.")
                return redirect(url_for("submit"))
            if not _upload_signature_matches(ext, data):
                flash("Nội dung tệp không khớp với định dạng được hỗ trợ.")
                return redirect(url_for("submit"))
            name = uuid.uuid4().hex + "." + ext
            with open(os.path.join(UPLOAD_DIR, name), "wb") as fh:
                fh.write(data)
            att = (ALLOWED_MIME[ext], data, name)
        geo, geo_err = parse_geo_form(request.form)
        manual_location = request.form.get("manual_location", "").strip()[:300]
        phone = re.sub(r"[\s.\-]", "", contact)
        errors = []
        if not text and not att:
            errors.append("Hãy nhập nội dung hoặc đính kèm ảnh/ghi âm.")
        if not phone:
            errors.append("Vui lòng nhập số điện thoại để tổ trực có thể gọi lại.")
        elif not re.fullmatch(r"(\+84|84|0)\d{8,10}", phone):
            errors.append("Số điện thoại chưa hợp lệ (ví dụ 0912345678).")
        if geo_err:
            errors.append(geo_err)
        if errors:
            if att:
                try:
                    os.remove(os.path.join(UPLOAD_DIR, att[2]))
                except OSError:
                    pass
            for e in errors:
                flash(e)
            # Không giữ lại tọa độ sai; giữ nội dung người dân đã nhập
            keep = {k: request.form.get(k, "") for k in
                    ("latitude", "longitude", "location_accuracy", "location_captured_at", "location_source")} if not geo_err else {}
            return render_template("submit.html", text=text, contact=contact,
                                   manual_location=manual_location, **keep)
        if phone:
            text = (text + f"\n[Liên hệ: {phone}]").strip()
        if manual_location:
            text = (text + f"\n[Địa chỉ/mô tả vị trí do người gửi nhập: {manual_location}]").strip()
        if geo:
            if geo["accuracy"] is not None:
                text = (text + f"\n[Vị trí GPS: {geo['latitude']},{geo['longitude']} (sai số ±{round(geo['accuracy'])} m; người gửi tự cung cấp, chưa xác minh)]").strip()
            else:
                text = (text + f"\n[Vị trí GPS: {geo['latitude']},{geo['longitude']} (người gửi tự cung cấp, chưa xác minh)]").strip()
        elif manual_location:
            geo = {"source": "manual"}
        ids, _secs, _err = create_reports([text], "biểu mẫu", [att], geo=geo)
        code = db().execute("SELECT code FROM reports WHERE id=?", (ids[0],)).fetchone()["code"]
        return render_template("thanks.html", code=code)
    return render_template("submit.html")


# ---------------------------------------------------------------- bảng điều phối
def wait_minutes(created):
    try:
        return int((datetime.now() - datetime.strptime(created, "%Y-%m-%d %H:%M:%S")).total_seconds() // 60)
    except Exception:  # noqa: BLE001
        return 0


@app.route("/dashboard")
@login_required
def dashboard():
    q = request.args
    sql = "SELECT * FROM reports WHERE group_id IS NULL"
    args = []
    if q.get("priority"):
        sql += " AND priority=?"
        args.append(q["priority"])
    if q.get("status"):
        sql += " AND status=?"
        args.append(q["status"])
    if q.get("area"):
        sql += " AND location LIKE ?"
        args.append("%" + q["area"] + "%")
    if q.get("verify") == "1":
        sql += " AND needs_verification=1 AND verified=0"
    sql += """ ORDER BY CASE WHEN status IN ('Đã hỗ trợ','Đã hủy / Tin trùng') THEN 1 ELSE 0 END,
              CASE priority WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 9 END,
              created_at"""
    rows = []
    for r in db().execute(sql, args):
        d = dict(r)
        d["needs_l"] = json.loads(r["needs"] or "[]")
        d["wait"] = wait_minutes(r["created_at"]) if r["status"] not in TERMINAL_STATUSES else None
        d["merged"] = db().execute("SELECT COUNT(*) c FROM reports WHERE group_id=?", (r["id"],)).fetchone()["c"]
        d["has_dup"] = db().execute("SELECT COUNT(*) c FROM dup_suggestions WHERE state='chờ' AND (a_id=? OR b_id=?)",
                                    (r["id"], r["id"])).fetchone()["c"]
        rows.append(d)
    threshold = int(os.environ.get("WAIT_ALERT_MIN", "30"))
    p1_threshold = max(1, int(os.environ.get("P1_ALERT_MINUTES", "15")))
    opened = db().execute("SELECT priority, needs_verification, verified, created_at FROM reports "
                          "WHERE group_id IS NULL AND status NOT IN ('Đã hỗ trợ','Đã hủy / Tin trùng')").fetchall()
    kpi = {
        "p1": sum(1 for o in opened if o["priority"] == "P1"),
        "p2": sum(1 for o in opened if o["priority"] == "P2"),
        "p3": sum(1 for o in opened if o["priority"] == "P3"),
        "verify": sum(1 for o in opened if o["needs_verification"] and not o["verified"]),
        "late": sum(1 for o in opened if o["priority"] in ("P1", "P2") and wait_minutes(o["created_at"]) >= threshold),
        "reports": db().execute("SELECT COUNT(*) FROM reports").fetchone()[0],
        "cases": db().execute("SELECT COUNT(*) FROM reports WHERE group_id IS NULL").fetchone()[0],
        "new_reports": db().execute("SELECT COUNT(*) FROM reports WHERE status='Mới tiếp nhận'").fetchone()[0],
        "p1_unresolved": db().execute("SELECT COUNT(*) FROM reports WHERE priority='P1' AND status NOT IN (?,?)", TERMINAL_STATUSES).fetchone()[0],
        "verifying": db().execute("SELECT COUNT(*) FROM reports WHERE status='Chờ xác minh'").fetchone()[0],
        "in_progress": db().execute("SELECT COUNT(*) FROM reports WHERE status='Đang xử lý'").fetchone()[0],
        "supported": db().execute("SELECT COUNT(*) FROM reports WHERE status='Đã hỗ trợ'").fetchone()[0],
    }
    p1_alerts = []
    for alert in db().execute("""SELECT r.id,r.code,r.location,r.created_at,r.verified,r.status,
             a.acknowledged_at,a.acknowledged_by FROM reports r LEFT JOIN p1_alert_ack a ON a.report_id=r.id
             WHERE r.group_id IS NULL AND r.priority='P1' AND r.status NOT IN ('Đã hỗ trợ','Đã hủy / Tin trùng')
             ORDER BY r.created_at"""):
        minutes = wait_minutes(alert["created_at"])
        if minutes >= p1_threshold:
            p1_alerts.append({**dict(alert), "wait": minutes})
    return render_template("dashboard.html", rows=rows, statuses=STATUSES, q=q, threshold=threshold,
                           p1_threshold=p1_threshold, p1_alerts=p1_alerts, kpi=kpi)


@app.route("/case/<int:rid>", methods=["GET", "POST"])
@login_required
def case(rid):
    d = db()
    r = d.execute("SELECT * FROM reports WHERE id=?", (rid,)).fetchone()
    if not r:
        abort(404)
    user = session["user"]
    if request.method == "POST":
        act = request.form.get("act")
        if act == "save":
            new = {
                "location": request.form.get("location", "").strip() or None,
                "people_count": int(request.form["people_count"]) if request.form.get("people_count", "").isdigit() else None,
                "priority": request.form.get("priority", r["priority"]) if request.form.get("priority", r["priority"]) in ("P1", "P2", "P3") else r["priority"],
                "water_level": request.form.get("water_level", "").strip() or None,
                "assigned_to": request.form.get("assigned_to", "").strip() or None,
            }
            needs = [value for value in request.form.getlist("needs") if value in ai.NEEDS]
            changes = []
            for k, v in new.items():
                if str(r[k] or "") != str(v or ""):
                    changes.append(k)
            if j(needs) != (r["needs"] or "[]"):
                changes.append("needs")
            d.execute("""UPDATE reports SET location=?, people_count=?, priority=?, water_level=?, assigned_to=?, needs=?,
                         edited_by_human=? WHERE id=?""",
                      (new["location"], new["people_count"], new["priority"], new["water_level"], new["assigned_to"],
                       j(needs), 1 if (changes or r["edited_by_human"]) else 0, rid))
            if changes:
                log(rid, user, "Chỉnh sửa", "; ".join(changes))
            flash("Đã lưu." if changes else "Không có thay đổi.")
        elif act == "verify":
            at = now()
            if r["status"] in ("Mới tiếp nhận", "Chờ xác minh", "Đã xác minh"):
                d.execute("UPDATE reports SET verified=1, verified_at=?, verified_by=?, status='Đã xác minh', status_updated_at=?, status_updated_by=? WHERE id=?",
                          (at, user, at, user, rid))
            else:
                d.execute("UPDATE reports SET verified=1, verified_at=?, verified_by=? WHERE id=?",
                          (at, user, rid))
            log(rid, user, "Xác minh")
            flash("Đã đánh dấu xác minh.")
        elif act == "status":
            st = request.form.get("status")
            if st in STATUSES:
                if st in TERMINAL_STATUSES and r["priority"] == "P1" and not request.form.get("confirm_close"):
                    flash("Ca P1: tick ô xác nhận trước khi đóng ca.")
                else:
                    at = now()
                    if st == "Đã xác minh":
                        d.execute("UPDATE reports SET status=?, verified=1, verified_at=?, verified_by=?, status_updated_at=?, status_updated_by=? WHERE id=?",
                                  (st, at, user, at, user, rid))
                    elif st in ("Mới tiếp nhận", "Chờ xác minh"):
                        d.execute("UPDATE reports SET status=?, verified=0, status_updated_at=?, status_updated_by=? WHERE id=?",
                                  (st, at, user, rid))
                    else:
                        d.execute("UPDATE reports SET status=?, status_updated_at=?, status_updated_by=? WHERE id=?",
                                  (st, at, user, rid))
                    log(rid, user, "Đổi trạng thái", f"{r['status']} → {st}")
        elif act == "ack_p1":
            if r["priority"] == "P1" and r["status"] not in TERMINAL_STATUSES:
                d.execute("INSERT INTO p1_alert_ack(report_id,acknowledged_at,acknowledged_by) VALUES(?,?,?) "
                          "ON CONFLICT(report_id) DO UPDATE SET acknowledged_at=excluded.acknowledged_at, acknowledged_by=excluded.acknowledged_by",
                          (rid, now(), user))
                log(rid, user, "Tiếp nhận cảnh báo P1", "Cảnh báo vẫn hiển thị đến khi ca được xử lý.")
        elif act == "dup":
            sid = request.form.get("sid", type=int)
            s = d.execute(
                "SELECT * FROM dup_suggestions WHERE id=? AND (a_id=? OR b_id=?)",
                (sid, rid, rid),
            ).fetchone() if sid is not None else None
            if s:
                other = s["b_id"] if s["a_id"] == rid else s["a_id"]
                if request.form.get("decision") == "merge":
                    keep, child = sorted([rid, other], key=lambda x: d.execute(
                        "SELECT created_at FROM reports WHERE id=?", (x,)).fetchone()["created_at"] + str(x))
                    d.execute("UPDATE reports SET group_id=? WHERE id=?", (keep, child))
                    d.execute("UPDATE reports SET group_id=? WHERE group_id=?", (keep, child))
                    pk = d.execute("SELECT priority FROM reports WHERE id=?", (keep,)).fetchone()["priority"]
                    pc = d.execute("SELECT priority FROM reports WHERE id=?", (child,)).fetchone()["priority"]
                    if ai.PRIORITY_ORDER.get(pc, 9) < ai.PRIORITY_ORDER.get(pk, 9):
                        d.execute("UPDATE reports SET priority=? WHERE id=?", (pc, keep))
                        log(keep, "Hệ thống", "Nâng mức do gộp", f"{pk} → {pc} vì tin #{child} có mức cao hơn")
                    d.execute("UPDATE dup_suggestions SET state='đã gộp' WHERE id=?", (sid,))
                    log(keep, user, "Gộp tin trùng", f"gộp tin #{child} vào ca #{keep}")
                    log(child, user, "Gộp tin trùng", f"được gộp vào ca #{keep}")
                    flash(f"Đã gộp tin #{child} vào ca #{keep}.")
                    d.commit()
                    return redirect(url_for("case", rid=keep))
                d.execute("UPDATE dup_suggestions SET state='không trùng' WHERE id=?", (sid,))
                log(rid, user, "Từ chối gộp", f"tin #{other} không trùng")
        elif act == "unmerge":
            cid = request.form.get("cid", type=int)
            cur = d.execute("UPDATE reports SET group_id=NULL WHERE id=? AND group_id=?", (cid, rid))
            if cur.rowcount:
                d.execute("UPDATE dup_suggestions SET state='không trùng' WHERE (a_id=? AND b_id=?) OR (a_id=? AND b_id=?)",
                          (rid, cid, cid, rid))
                log(rid, user, "Tách tin", f"tách tin #{cid} ra khỏi ca")
        d.commit()
        return redirect(url_for("case", rid=rid))
    r = d.execute("SELECT * FROM reports WHERE id=?", (rid,)).fetchone()
    sugg = []
    for s in d.execute("SELECT * FROM dup_suggestions WHERE state='chờ' AND (a_id=? OR b_id=?)", (rid, rid)):
        oid = s["b_id"] if s["a_id"] == rid else s["a_id"]
        sugg.append({"sid": s["id"], "score": s["score"], "other": d.execute("SELECT * FROM reports WHERE id=?", (oid,)).fetchone()})
    children = d.execute("SELECT * FROM reports WHERE group_id=?", (rid,)).fetchall()
    p1_ack = d.execute("SELECT * FROM p1_alert_ack WHERE report_id=?", (rid,)).fetchone()
    events = d.execute("SELECT * FROM events WHERE report_id=? ORDER BY id", (rid,)).fetchall()
    missing = json.loads(r["missing_fields"] or "[]")
    questions = []
    for m in missing:
        if "địa chỉ" in m:
            questions.append("Anh/chị cho biết địa chỉ cụ thể (thôn/xóm/khu phố, xã/phường, gần mốc nào)?")
        elif "số người" in m:
            questions.append("Hiện có bao nhiêu người trong nhà? Có người già, trẻ nhỏ, người bệnh hoặc phụ nữ mang thai không?")
        else:
            questions.append(f"Cần bổ sung: {m}")
    if r["priority"] == "P1":
        questions.append("Nước đang lên hay đang rút? Mọi người đã lên chỗ cao chưa? Có ai bị thương không?")
    return render_template("case.html", r=r, needs_all=ai.NEEDS, needs_sel=json.loads(r["needs"] or "[]"),
                           vulnerable=json.loads(r["vulnerable"] or "[]"), danger=json.loads(r["danger_signs"] or "[]"),
                           missing=missing, sugg=sugg, children=children, events=events, statuses=STATUSES,
                           questions=questions, wait=wait_minutes(r["created_at"]), p1_ack=p1_ack)


@app.route("/case/<int:rid>/print")
@login_required
def print_case(rid):
    row = db().execute("SELECT * FROM reports WHERE id=?", (rid,)).fetchone()
    if not row:
        abort(404)
    report = dict(row)
    report["needs_l"] = json.loads(report["needs"] or "[]")
    report["vulnerable_l"] = json.loads(report["vulnerable"] or "[]")
    return render_template("case_print.html", r=report, now=now())


@app.route("/uploads/<path:name>")
@login_required
def uploads(name):
    safe_name = os.path.basename(name)
    if safe_name != name or not re.fullmatch(r"[0-9a-f]{32}\.[a-z0-9]{2,5}", safe_name):
        abort(404)
    upload_root = os.path.realpath(UPLOAD_DIR)
    file_path = os.path.realpath(os.path.join(upload_root, safe_name))
    if os.path.commonpath([upload_root, file_path]) != upload_root:
        abort(404)
    response = send_from_directory(upload_root, safe_name)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if safe_name.rsplit(".", 1)[-1].lower() not in {
        "jpg", "jpeg", "jfif", "png", "webp", "heic", "heif", "bmp",
        "mp3", "wav", "m4a", "ogg", "aac",
    }:
        response.headers["Content-Disposition"] = "attachment"
    return response


# ---------------------------------------------------------------- cán bộ nhập hộ / dán từ nhóm chat
@app.route("/intake", methods=["GET", "POST"])
@login_required
def intake():
    if request.method == "POST":
        raw = request.form.get("bulk", "")
        texts = [t.strip() for t in raw.split("\n---\n") if t.strip()] if "\n---\n" in raw else \
                [t.strip() for t in raw.split("\n") if t.strip()]
        if not texts:
            flash("Chưa có nội dung.")
            return redirect(url_for("intake"))
        ids, secs, err = create_reports(texts, request.form.get("source", "cán bộ nhập hộ"), actor=session["user"])
        flash(f"Đã nhận {len(ids)} tin, xử lý trong {secs} giây." + (f" (Lỗi AI: {err})" if err else ""))
        return redirect(url_for("dashboard"))
    return render_template("intake.html")


@app.route("/import-demo", methods=["POST"])
@login_required
def import_demo():
    """Nạp bộ 100 tin mẫu để quay demo và đo thời gian."""
    path = os.path.join(BASE, "data", "test_messages.csv")
    if not os.path.exists(path):
        flash("Chưa có data/test_messages.csv. Chạy: python make_dataset.py")
        return redirect(url_for("dashboard"))
    texts = [r["text"] for r in csv.DictReader(open(path, encoding="utf-8-sig"))]
    ids, secs, err = create_reports(texts, "bộ dữ liệu mẫu", actor=session["user"])
    n_p1 = db().execute("SELECT COUNT(*) c FROM reports WHERE priority='P1' AND id IN (%s)" % ",".join("?" * len(ids)), ids).fetchone()["c"]
    status = "đã dùng Rules dự phòng, cần xác minh" if err and ai.default_ai_mode() == "gemini" else f"AI_MODE={ai.default_ai_mode()}"
    flash(f"Đã xử lý {len(ids)} tin trong {secs} giây ({status}); {n_p1} tin mức P1." + (f" Lỗi AI: {err}" if err else ""))
    return redirect(url_for("dashboard"))


@app.route("/reset-demo", methods=["POST"])
@login_required
def reset_demo():
    if session.get("role") != "admin":
        flash("Chỉ quản trị viên mới được xóa dữ liệu demo.")
        return redirect(url_for("dashboard"))
    d = db()
    demo_ids = [r["id"] for r in d.execute(
        "SELECT id FROM reports WHERE source=?", ("bộ dữ liệu mẫu",)
    )]
    if demo_ids:
        marks = ",".join("?" for _ in demo_ids)
        d.execute(f"DELETE FROM dup_suggestions WHERE a_id IN ({marks}) OR b_id IN ({marks})",
                  (*demo_ids, *demo_ids))
        d.execute(f"DELETE FROM events WHERE report_id IN ({marks})", demo_ids)
        d.execute(f"DELETE FROM reports WHERE id IN ({marks})", demo_ids)
    d.commit()
    flash(f"Đã xóa {len(demo_ids)} hồ sơ thuộc bộ dữ liệu mẫu.")
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------- thống kê + xuất
@app.route("/stats")
@login_required
def stats():
    d = db()
    one = lambda sql, *a: d.execute(sql, a).fetchone()[0]  # noqa: E731
    total = one("SELECT COUNT(*) FROM reports")
    data = {
        "total": total,
        "new_reports": one("SELECT COUNT(*) FROM reports WHERE status='Mới tiếp nhận'"),
        "p1_unresolved": one("SELECT COUNT(*) FROM reports WHERE priority='P1' AND status NOT IN (?,?)", *TERMINAL_STATUSES),
        "verifying": one("SELECT COUNT(*) FROM reports WHERE status='Chờ xác minh'"),
        "in_progress": one("SELECT COUNT(*) FROM reports WHERE status='Đang xử lý'"),
        "supported": one("SELECT COUNT(*) FROM reports WHERE status='Đã hỗ trợ'"),
        "cases": one("SELECT COUNT(*) FROM reports WHERE group_id IS NULL"),
        "merged": one("SELECT COUNT(*) FROM reports WHERE group_id IS NOT NULL"),
        "by_priority": {p: one("SELECT COUNT(*) FROM reports WHERE group_id IS NULL AND priority=?", p) for p in ("P1", "P2", "P3")},
        "by_status": {s: one("SELECT COUNT(*) FROM reports WHERE group_id IS NULL AND status=?", s) for s in STATUSES},
        "by_area": db().execute("SELECT COALESCE(NULLIF(TRIM(location),''),'Chưa rõ địa điểm') AS area, COUNT(*) AS count "
                                 "FROM reports WHERE group_id IS NULL GROUP BY area ORDER BY count DESC, area LIMIT 8").fetchall(),
        "need_verify": one("SELECT COUNT(*) FROM reports WHERE needs_verification=1 AND verified=0"),
        "edited": one("SELECT COUNT(*) FROM reports WHERE edited_by_human=1"),
        "changed_priority": one("SELECT COUNT(*) FROM reports WHERE ai_priority IS NOT NULL AND ai_priority<>priority"),
        "dup_pending": one("SELECT COUNT(*) FROM dup_suggestions WHERE state='chờ'"),
        "dup_rejected": one("SELECT COUNT(*) FROM dup_suggestions WHERE state='không trùng'"),
        "dup_merged": one("SELECT COUNT(*) FROM dup_suggestions WHERE state='đã gộp'"),
        "ai_errors": one("SELECT COUNT(*) FROM reports WHERE ai_error IS NOT NULL"),
    }
    gaps = []
    for r in d.execute("SELECT id, created_at FROM reports"):
        ev1 = d.execute("SELECT at FROM events WHERE report_id=? AND actor NOT IN ('AI','người dân','Hệ thống') "
                        "AND action IN ('Xác minh','Chỉnh sửa','Đổi trạng thái','Gộp tin trùng','Từ chối gộp') ORDER BY id LIMIT 1",
                        (r["id"],)).fetchone()
        if ev1:
            try:
                f = "%Y-%m-%d %H:%M:%S"
                gaps.append((datetime.strptime(ev1["at"], f) - datetime.strptime(r["created_at"], f)).total_seconds() / 60)
            except Exception:  # noqa: BLE001
                pass
    gaps.sort()
    data["first_action_median"] = round(gaps[len(gaps) // 2], 1) if gaps else None
    evs = []
    for m in ("rules", "gemini"):
        p = os.path.join(BASE, "data", f"eval_{m}.json")
        if os.path.exists(p):
            evs.append(json.load(open(p, encoding="utf-8")))
    keys = list(evs[0]["headline"].keys()) if evs else []
    return render_template("stats.html", s=data, evs=evs, keys=keys, mode=ai.default_ai_mode())


@app.route("/print")
@login_required
def print_list():
    rows = []
    for r in db().execute("""SELECT * FROM reports WHERE group_id IS NULL AND status NOT IN ('Đã hỗ trợ','Đã hủy / Tin trùng')
                             ORDER BY CASE priority WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 WHEN 'P3' THEN 3 ELSE 9 END,
                             created_at"""):
        d = dict(r)
        d["needs_l"] = json.loads(r["needs"] or "[]")
        rows.append(d)
    return render_template("print.html", rows=rows, now=now())


@app.route("/flow")
def flow():
    return render_template("flow.html")


@app.route("/export.csv")
@login_required
def export_csv():
    rows = db().execute("SELECT * FROM reports ORDER BY created_at").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["code", "created_at", "source", "raw_text", "location", "people_count", "needs", "water_level", "priority",
            "ai_priority", "reason", "confidence", "needs_verification", "status", "group_id"]
    w.writerow(cols)
    for r in rows:
        w.writerow([r[c] for c in cols])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=ket_qua.csv"})


@app.template_filter("fromjson")
def fromjson(s):
    try:
        return json.loads(s or "[]")
    except Exception:  # noqa: BLE001
        return []


@app.template_filter("gps_coords")
def gps_coords(text):
    m = re.search(r"Vị trí GPS: (-?\d{1,3}(?:\.\d+)?),(-?\d{1,3}(?:\.\d+)?)", text or "")
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    delta = 0.005
    return {
        "lat": lat,
        "lon": lon,
        "min_lon": max(-180.0, round(lon - delta, 6)),
        "min_lat": max(-90.0, round(lat - delta, 6)),
        "max_lon": min(180.0, round(lon + delta, 6)),
        "max_lat": min(90.0, round(lat + delta, 6)),
    }


@app.template_filter("report_gps")
def report_gps(r):
    """GPS của một tin: ưu tiên cột riêng; tin cũ (cột NULL) thì đọc từ raw_text."""
    try:
        lat, lon = r["latitude"], r["longitude"]
    except (KeyError, IndexError, TypeError):
        lat = lon = None
    if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
        acc = r["location_accuracy"]
        return {"lat": lat, "lon": lon, "accuracy": acc, "source": r["location_source"] or "gps",
                "captured_at": r["location_captured_at"], "legacy": False}
    g = gps_coords(r["raw_text"])
    if g:
        g.update({"accuracy": None, "source": "gps", "captured_at": None, "legacy": True})
    return g


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


@app.context_processor
def inject_labels():
    return {"pri_label": {"P1": "Khẩn cấp", "P2": "Ưu tiên cao", "P3": "Bình thường"}, "csrf_token": csrf_token}


init_db()

# Chatbox (tính năng bổ sung, nằm riêng trong chat.py)
import chat  # noqa: E402
chat.register(app, DB_PATH, db, now, login_required, create_reports, log)

if __name__ == "__main__":
    print("AI_MODE =", ai.default_ai_mode())
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
