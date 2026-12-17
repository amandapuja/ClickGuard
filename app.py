"""ClickGuard — asesmen pengenalan phishing (Teori Peluang). Jalankan: python app.py"""
import csv
import io
import json
import os
import random
import secrets
import time
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import db
from cases import CASES, CASE_BY_ID
from db import AGES, GROUPS
from stats import compute

BASE = Path(__file__).parent
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
_DEFAULT_PW = "clickguard2026"
ADMIN_HASH = generate_password_hash(os.environ.get("ADMIN_PASSWORD", _DEFAULT_PW))
USING_DEFAULT_PW = "ADMIN_PASSWORD" not in os.environ


def _load_secret_key() -> str:
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    for candidate in (BASE / "data" / ".secret_key", Path("/tmp/.clickguard_secret_key")):
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            if not candidate.exists():
                candidate.write_text(secrets.token_hex(32), encoding="utf-8")
            return candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
    return secrets.token_hex(32)


app = Flask(__name__)
app.secret_key = _load_secret_key()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("HTTPS_ONLY") or os.environ.get("VERCEL")),
    MAX_CONTENT_LENGTH=64 * 1024,
)
app.teardown_appcontext(db.close_db)


@app.before_request
def _ensure_db():
    db.init_db()


# ---------- CSRF ----------
def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf


@app.before_request
def _check_csrf():
    if request.method == "POST":
        tok = request.form.get("csrf") or request.headers.get("X-CSRF-Token")
        if not tok or not secrets.compare_digest(tok, session.get("csrf", "")):
            if request.path.startswith("/api/") or request.path.startswith("/admin/api/"):
                return jsonify(error="Token sesi tidak valid. Muat ulang halaman."), 400
            abort(400, "Token tidak valid. Muat ulang halaman.")


@app.after_request
def _headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return r


# ---------- Publik: pengisian ----------
@app.get("/")
def index():
    return render_template("index.html", groups=GROUPS, ages=AGES)


@app.post("/mulai")
def mulai():
    if request.form.get("consent") != "ya":
        return render_template("index.html", groups=GROUPS, ages=AGES, error="Centang persetujuan untuk melanjutkan."), 400

    full_name = " ".join((request.form.get("full_name") or "").split())[:80]
    grp = request.form.get("group", "")
    affiliation = " ".join((request.form.get("affiliation") or "").split())[:120]
    age = request.form.get("age", "")

    if not full_name:
        return render_template("index.html", groups=GROUPS, ages=AGES, error="Masukkan nama Anda terlebih dahulu."), 400
    if grp not in GROUPS or age not in AGES:
        abort(400)
    if grp != "Umum" and not affiliation:
        return render_template("index.html", groups=GROUPS, ages=AGES, error="Lengkapi jurusan / PT / sekolah Anda."), 400

    rid = "P-" + secrets.token_hex(3).upper()
    db.create_respondent(rid, full_name, grp, affiliation, age or None, source="FIELD_OBSERVATION")
    order = [c["case_id"] for c in CASES]
    random.SystemRandom().shuffle(order)
    session.update(rid=rid, order=order, done=False)
    return redirect(url_for("asesmen"))


@app.get("/asesmen")
def asesmen():
    if "rid" not in session or session.get("done"):
        return redirect(url_for("index"))
    items = [{"case_id": c, "stimulus": CASE_BY_ID[c]["stimulus"]} for c in session["order"]]
    return render_template("asesmen.html", items=items, rid=session["rid"])


@app.post("/api/kirim")
def kirim():
    rid = session.get("rid")
    if not rid or session.get("done"):
        return jsonify(error="Sesi tidak valid atau sudah selesai."), 400
    data = request.get_json(silent=True) or {}
    ans = data.get("answers")
    if not isinstance(ans, list) or len(ans) != 5:
        return jsonify(error="Jawaban harus lima soal."), 400
    rows, seen = [], set()
    now_iso = db.iso_now()
    for a in ans:
        try:
            cid, resp = a["case_id"], a["response"]
            t = float(a["time"])
            conf = int(a["confidence"])
        except Exception:
            return jsonify(error="Format jawaban salah."), 400
        if cid not in CASE_BY_ID or cid in seen or resp not in ("Phishing", "Legitimate") or not (1 <= conf <= 5) or not (0 < t < 3600):
            return jsonify(error="Data jawaban tidak valid."), 400
        seen.add(cid)
        rows.append((rid, cid, resp, int(resp == CASE_BY_ID[cid]["true_label"]), round(t, 1), conf, "FIELD_OBSERVATION", now_iso))
    try:
        db.save_responses(rows)
    except Exception:
        return jsonify(error="Jawaban sudah tersimpan."), 400
    session["done"] = True
    fb = [
        {
            "case_id": r[1],
            "stimulus": CASE_BY_ID[r[1]]["stimulus"],
            "response": r[2],
            "true_label": CASE_BY_ID[r[1]]["true_label"],
            "correct": bool(r[3]),
            "explanation": CASE_BY_ID[r[1]]["explanation"],
        }
        for r in rows
    ]
    return jsonify(code=rid, score=sum(r[3] for r in rows), feedback=fb)


# ---------- Admin ----------
_attempts: dict[str, list[float]] = {}


def admin_required(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("admin"):
            if request.path.startswith("/admin/api/"):
                return jsonify(error="Akses ditolak. Silakan masuk sebagai admin."), 401
            return redirect(url_for("login", next=request.path))
        return f(*a, **k)

    return w


@app.route("/admin/login", methods=["GET", "POST"])
def login():
    if session.get("admin"):
        return redirect(url_for("dashboard"))
    err = None
    if request.method == "POST":
        ip = request.headers.get("x-forwarded-for", request.remote_addr or "unknown").split(",")[0].strip()
        hist = [t for t in _attempts.get(ip, []) if time.time() - t < 300]
        if len(hist) >= 5:
            err = "Terlalu banyak percobaan. Coba lagi dalam beberapa menit."
        elif secrets.compare_digest(request.form.get("username", ""), ADMIN_USER) and check_password_hash(ADMIN_HASH, request.form.get("password", "")):
            session.clear()
            session["admin"] = True
            csrf()
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/admin"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        else:
            hist.append(time.time())
            err = "Nama pengguna atau kata sandi salah."
        _attempts[ip] = hist
    return render_template("login.html", error=err), (401 if err else 200)


@app.post("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.get("/admin")
@admin_required
def dashboard():
    source, group = request.args.get("source", "ALL"), request.args.get("group", "ALL")
    s = compute(db.fetch_rows(source, group))
    respondents = db.fetch_respondents_summary(source, group, limit=12)
    counts = db.get_source_counts()
    return render_template(
        "dashboard.html",
        s=s,
        s_json=json.dumps(s),
        respondents=respondents,
        respondents_json=json.dumps(respondents),
        source=source,
        group=group,
        counts=counts,
        groups=GROUPS,
        default_pw=USING_DEFAULT_PW,
        db_backend="PostgreSQL (Neon)" if db.is_postgres() else "SQLite",
    )


@app.get("/admin/peserta")
@admin_required
def peserta():
    source = request.args.get("source", "ALL")
    group = request.args.get("group", "ALL")
    q = request.args.get("q", "")
    rows = db.fetch_respondents_summary(source, group, search=q)
    counts = db.get_source_counts()
    return render_template(
        "peserta.html",
        rows=rows,
        total=len(rows),
        source=source,
        group=group,
        q=q,
        counts=counts,
        groups=GROUPS,
    )


@app.get("/admin/data")
@admin_required
def data():
    source, group = request.args.get("source", "ALL"), request.args.get("group", "ALL")
    page = max(1, request.args.get("page", 1, type=int))
    per = 25
    rows = db.fetch_rows(source, group)
    total = len(rows)
    return render_template(
        "data.html",
        rows=rows[(page - 1) * per : page * per],
        total=total,
        page=page,
        pages=max(1, -(-total // per)),
        source=source,
        group=group,
        groups=GROUPS,
    )


@app.get("/admin/api/live")
@admin_required
def api_live():
    source = request.args.get("source", "ALL")
    group = request.args.get("group", "ALL")
    q = request.args.get("q", "")
    limit = request.args.get("limit", type=int)
    rows = db.fetch_rows(source, group)
    s = compute(rows)
    respondents = db.fetch_respondents_summary(source, group, search=q, limit=limit)
    counts = db.get_source_counts()
    return jsonify(
        stats=s,
        respondents=respondents,
        counts=counts,
        server_time=db.iso_now(),
    )


@app.post("/admin/api/simulate")
@admin_required
def api_simulate():
    created = db.simulate_one_dummy()
    return jsonify(ok=True, created=created)


@app.post("/admin/api/reset-dummy")
@admin_required
def api_reset_dummy():
    cnt = db.reset_dummy_data()
    return jsonify(ok=True, count=cnt)


def _csv_safe(v):
    v = "" if v is None else str(v)
    return "'" + v if v and v[:1] in "=+-@" and not v.replace(".", "", 1).isdigit() else v


@app.get("/admin/export.csv")
@admin_required
def export():
    rows = db.fetch_rows(request.args.get("source"), request.args.get("group"))
    cols = [
        "respondent_id",
        "full_name",
        "participant_group",
        "affiliation",
        "age_group",
        "case_id",
        "source",
        "true_label",
        "pattern",
        "response",
        "correct",
        "response_time_seconds",
        "confidence",
        "created_at",
    ]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow([_csv_safe(r[c]) for c in cols])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=clickguard_responses.csv"},
    )


db.init_db()
if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)
