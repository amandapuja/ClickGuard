"""Database layer for ClickGuard: supports PostgreSQL (Vercel/Neon) and SQLite (local fallback)."""
from __future__ import annotations

import csv
import os
import random
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from flask import g
from cases import CASES, CASE_BY_ID

BASE = Path(__file__).parent
GROUPS = ["Mahasiswa", "Karyawan", "Siswa", "Umum"]
AGES = ["", "< 18", "18–24", "25–34", "35–44", "≥ 45"]

_INITIALIZED = False

SIM_PERSONAS = [
    ("Tiara Kusuma Dewi", "Mahasiswa", "S1 Teknik Informatika · Telkom University", "18–24"),
    ("Ilham Ramadhan", "Karyawan", "Software Engineer · PT Bukalapak.com Tbk", "25–34"),
    ("Putri Rahmawati", "Siswa", "XII IPA 1 · SMAN 5 Bandung", "< 18"),
    ("Kevin Pratama Wijaya", "Mahasiswa", "S1 Sistem Informasi · Telkom University", "18–24"),
    ("Anisa Fitriani", "Karyawan", "Tax & Accounting · PT Unilever Indonesia Tbk", "25–34"),
    ("Bayu Segara Putra", "Siswa", "XI RPL 2 · SMK Telkom Purwokerto", "< 18"),
    ("Rizka Amalia Putri", "Mahasiswa", "S1 Sains Data · Institut Teknologi Sepuluh Nopember", "18–24"),
    ("Andi Saputra", "Karyawan", "Cloud Ops · PT Bank Central Asia Tbk", "25–34"),
    ("Salsa Nabila Azzahra", "Siswa", "XII IPS 3 · SMAN 1 Bogor", "< 18"),
    ("Yoga Dwi Prasetyo", "Mahasiswa", "S1 Teknik Elektro · Telkom University", "18–24"),
    ("Dewi Kartika Sari", "Karyawan", "Marketing Ops · PT Indosat Ooredoo Hutchison Tbk", "25–34"),
    ("Alvin Kurniawan", "Siswa", "X TKJ 1 · SMKN 2 Bandung", "< 18"),
    ("Naufal Hakim", "Mahasiswa", "S1 Ilmu Komputer · Universitas Indonesia", "18–24"),
    ("Sinta Permatasari", "Karyawan", "Product Analyst · PT Traveloka Indonesia", "25–34"),
    ("Cahya Maulida", "Siswa", "XII MIPA 4 · SMAN 2 Yogyakarta", "< 18"),
    ("Gilang Permana", "Mahasiswa", "S1 Teknik Komputer · Telkom University", "18–24"),
    ("Lestari Wulandari", "Karyawan", "Internal Audit · PT Kereta Api Indonesia (Persero)", "35–44"),
    ("Daffa Arya Nugraha", "Siswa", "XI IPA 2 · SMA Al-Azhar Bandung", "< 18"),
]

# Peluang benar per skenario untuk simulasi realistis
_CASE_ACC = {
    "SIM-01": 0.72,
    "SIM-02": 0.48,
    "SIM-03": 0.58,
    "SIM-04": 0.88,
    "SIM-05": 0.90,
}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now(dt: datetime | None = None) -> str:
    return (dt or utc_now()).isoformat(timespec="seconds")


def get_pg_url() -> str | None:
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if not url:
        return None
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def is_postgres() -> bool:
    return get_pg_url() is not None


def _sqlite_path() -> str:
    env_path = os.environ.get("CLICKGUARD_DB")
    if env_path:
        return env_path
    preferred = BASE / "data" / "clickguard.db"
    try:
        preferred.parent.mkdir(parents=True, exist_ok=True)
        probe = preferred.parent / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return str(preferred)
    except OSError:
        return "/tmp/clickguard.db"


def _connect():
    pg_url = get_pg_url()
    if pg_url:
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(pg_url, row_factory=dict_row)
    db_path = _sqlite_path()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def get_db():
    if "db" not in g:
        g.db = _connect()
    return g.db


def close_db(_=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def _q(sql: str) -> str:
    """Convert SQLite ? placeholders to %s for psycopg when using Postgres."""
    return sql.replace("?", "%s") if is_postgres() else sql


def _fetchall(con, sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
    cur = con.execute(_q(sql), tuple(params))
    return [dict(r) for r in cur.fetchall()]


def _fetchone(con, sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
    cur = con.execute(_q(sql), tuple(params))
    row = cur.fetchone()
    return dict(row) if row is not None else None


def init_db(force: bool = False):
    global _INITIALIZED
    if _INITIALIZED and not force:
        return
    con = _connect()
    try:
        if is_postgres():
            stmts = [
                """CREATE TABLE IF NOT EXISTS cases(
                    case_id TEXT PRIMARY KEY,
                    stimulus_text TEXT,
                    true_label TEXT,
                    pattern TEXT,
                    explanation TEXT
                )""",
                """CREATE TABLE IF NOT EXISTS respondents(
                    respondent_id TEXT PRIMARY KEY,
                    full_name TEXT,
                    participant_group TEXT NOT NULL,
                    affiliation TEXT,
                    age_group TEXT,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )""",
                """CREATE TABLE IF NOT EXISTS responses(
                    id SERIAL PRIMARY KEY,
                    respondent_id TEXT NOT NULL REFERENCES respondents(respondent_id) ON DELETE CASCADE,
                    case_id TEXT NOT NULL REFERENCES cases(case_id),
                    response TEXT NOT NULL CHECK(response IN ('Phishing','Legitimate')),
                    correct INTEGER NOT NULL,
                    response_time_seconds DOUBLE PRECISION NOT NULL,
                    confidence INTEGER NOT NULL CHECK(confidence BETWEEN 1 AND 5),
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(respondent_id, case_id)
                )""",
                "ALTER TABLE respondents ADD COLUMN IF NOT EXISTS full_name TEXT",
                "ALTER TABLE respondents ADD COLUMN IF NOT EXISTS affiliation TEXT",
            ]
            for s in stmts:
                con.execute(s)
            for c in CASES:
                con.execute(
                    """INSERT INTO cases(case_id, stimulus_text, true_label, pattern, explanation)
                       VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (case_id) DO UPDATE SET
                         stimulus_text=EXCLUDED.stimulus_text,
                         true_label=EXCLUDED.true_label,
                         pattern=EXCLUDED.pattern,
                         explanation=EXCLUDED.explanation""",
                    (c["case_id"], c["stimulus"], c["true_label"], c["pattern"], c["explanation"]),
                )
        else:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases(
                    case_id TEXT PRIMARY KEY,
                    stimulus_text TEXT,
                    true_label TEXT,
                    pattern TEXT,
                    explanation TEXT
                );
                CREATE TABLE IF NOT EXISTS respondents(
                    respondent_id TEXT PRIMARY KEY,
                    full_name TEXT,
                    participant_group TEXT NOT NULL,
                    affiliation TEXT,
                    age_group TEXT,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS responses(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    respondent_id TEXT NOT NULL REFERENCES respondents(respondent_id) ON DELETE CASCADE,
                    case_id TEXT NOT NULL REFERENCES cases(case_id),
                    response TEXT NOT NULL CHECK(response IN ('Phishing','Legitimate')),
                    correct INTEGER NOT NULL,
                    response_time_seconds REAL NOT NULL,
                    confidence INTEGER NOT NULL CHECK(confidence BETWEEN 1 AND 5),
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(respondent_id, case_id)
                );
                """
            )
            cols = {r["name"] for r in con.execute("PRAGMA table_info(respondents)").fetchall()}
            if "full_name" not in cols:
                con.execute("ALTER TABLE respondents ADD COLUMN full_name TEXT")
            if "affiliation" not in cols:
                con.execute("ALTER TABLE respondents ADD COLUMN affiliation TEXT")
            for c in CASES:
                con.execute(
                    "INSERT OR REPLACE INTO cases VALUES(?,?,?,?,?)",
                    (c["case_id"], c["stimulus"], c["true_label"], c["pattern"], c["explanation"]),
                )

        row = _fetchone(con, "SELECT COUNT(*) AS cnt FROM respondents")
        if row and row["cnt"] == 0:
            _seed_dummy_with_con(con)
        con.commit()
        _INITIALIZED = True
    finally:
        con.close()


def _seed_dummy_with_con(con):
    f = BASE / "data" / "dummy_100_respons.csv"
    if not f.exists():
        return
    base_time = utc_now()
    seen: dict[str, datetime] = {}
    case_idx: dict[str, int] = {}
    with open(f, encoding="utf-8-sig") as fh:
        for idx, r in enumerate(csv.DictReader(fh)):
            rid = r["respondent_id"].strip()
            if rid not in seen:
                mins_ago = float(r.get("minutes_ago") or (idx + 2))
                sec_jitter = (len(seen) * 17) % 45
                resp_dt = base_time - timedelta(minutes=mins_ago, seconds=sec_jitter)
                seen[rid] = resp_dt
                case_idx[rid] = 0
                full_name = (r.get("full_name") or rid).strip()
                grp = (r.get("participant_group") or "Mahasiswa").strip()
                if grp not in GROUPS:
                    grp = "Mahasiswa"
                affiliation = (r.get("affiliation") or "Telkom University").strip()
                age_group = (r.get("age_group") or "").strip() or None
                if is_postgres():
                    con.execute(
                        """INSERT INTO respondents(respondent_id, full_name, participant_group, affiliation, age_group, source, created_at)
                           VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (respondent_id) DO NOTHING""",
                        (rid, full_name, grp, affiliation, age_group, "SYNTHETIC_DEMO", iso_now(resp_dt)),
                    )
                else:
                    con.execute(
                        """INSERT OR IGNORE INTO respondents(respondent_id, full_name, participant_group, affiliation, age_group, source, created_at)
                           VALUES (?,?,?,?,?,?,?)""",
                        (rid, full_name, grp, affiliation, age_group, "SYNTHETIC_DEMO", iso_now(resp_dt)),
                    )
            case_idx[rid] += 1
            ans_dt = seen[rid] + timedelta(seconds=case_idx[rid] * 9)
            if ans_dt > base_time:
                ans_dt = base_time
            vals = (
                rid,
                r["case_id"].strip(),
                r["response"].strip(),
                int(r["correct"]),
                float(r["response_time_seconds"]),
                int(r["confidence"]),
                r["source"].strip(),
                iso_now(ans_dt),
            )
            if is_postgres():
                con.execute(
                    """INSERT INTO responses(respondent_id,case_id,response,correct,response_time_seconds,confidence,source,created_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (respondent_id, case_id) DO NOTHING""",
                    vals,
                )
            else:
                con.execute(
                    """INSERT OR IGNORE INTO responses(respondent_id,case_id,response,correct,response_time_seconds,confidence,source,created_at)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    vals,
                )


def reset_dummy_data() -> int:
    """Reset only SYNTHETIC_DEMO data to the clean 20 baseline respondents with fresh timestamps."""
    con = get_db()
    con.execute(_q("DELETE FROM responses WHERE source = ?"), ("SYNTHETIC_DEMO",))
    con.execute(_q("DELETE FROM respondents WHERE source = ?"), ("SYNTHETIC_DEMO",))
    _seed_dummy_with_con(con)
    con.commit()
    row = _fetchone(con, "SELECT COUNT(*) AS cnt FROM respondents WHERE source = ?", ("SYNTHETIC_DEMO",))
    return int(row["cnt"]) if row else 0


def create_respondent(rid: str, full_name: str, grp: str, affiliation: str, age: str | None, source: str = "FIELD_OBSERVATION"):
    con = get_db()
    con.execute(
        _q(
            """INSERT INTO respondents(respondent_id, full_name, participant_group, affiliation, age_group, source, created_at)
               VALUES (?,?,?,?,?,?,?)"""
        ),
        (rid, full_name, grp, affiliation or None, age or None, source, iso_now()),
    )
    con.commit()


def save_responses(rows: list[tuple]):
    con = get_db()
    sql = _q(
        """INSERT INTO responses(respondent_id,case_id,response,correct,response_time_seconds,confidence,source,created_at)
           VALUES (?,?,?,?,?,?,?,?)"""
    )
    for row in rows:
        con.execute(sql, row)
    con.commit()


def simulate_one_dummy() -> dict[str, Any]:
    """Generate and persist 1 realistic dummy respondent arriving right now."""
    con = get_db()
    existing_names = {
        r["full_name"]
        for r in _fetchall(con, "SELECT full_name FROM respondents WHERE full_name IS NOT NULL")
    }
    candidates = [p for p in SIM_PERSONAS if p[0] not in existing_names]
    if not candidates:
        candidates = SIM_PERSONAS
    name, grp, affiliation, age = random.SystemRandom().choice(candidates)
    rid = "CG-" + secrets.token_hex(2).upper()
    ts = utc_now()
    con.execute(
        _q(
            """INSERT INTO respondents(respondent_id, full_name, participant_group, affiliation, age_group, source, created_at)
               VALUES (?,?,?,?,?,?,?)"""
        ),
        (rid, name, grp, affiliation, age, "SYNTHETIC_DEMO", iso_now(ts)),
    )
    rng = random.SystemRandom()
    score = 0
    for idx, c in enumerate(CASES):
        cid = c["case_id"]
        true_lbl = c["true_label"]
        p_ok = _CASE_ACC.get(cid, 0.75)
        if "Informatika" in affiliation or "Engineer" in affiliation or "Cloud" in affiliation or "RPL" in affiliation or "TKJ" in affiliation:
            p_ok = min(0.95, p_ok + 0.12)
        is_ok = rng.random() < p_ok
        resp = true_lbl if is_ok else ("Legitimate" if true_lbl == "Phishing" else "Phishing")
        correct = int(is_ok)
        score += correct
        rt = round(rng.uniform(5.5, 19.8), 1)
        conf = rng.choices([2, 3, 4, 5], weights=[1, 3, 4, 3] if is_ok else [3, 4, 2, 1])[0]
        ans_ts = iso_now(ts + timedelta(seconds=idx))
        con.execute(
            _q(
                """INSERT INTO responses(respondent_id,case_id,response,correct,response_time_seconds,confidence,source,created_at)
                   VALUES (?,?,?,?,?,?,?,?)"""
            ),
            (rid, cid, resp, correct, rt, conf, "SYNTHETIC_DEMO", ans_ts),
        )
    con.commit()
    return {
        "respondent_id": rid,
        "full_name": name,
        "participant_group": grp,
        "affiliation": affiliation,
        "age_group": age,
        "score": score,
        "source": "SYNTHETIC_DEMO",
        "created_at": iso_now(ts),
    }


def fetch_rows(source: str | None = None, group: str | None = None) -> list[dict[str, Any]]:
    q = """SELECT r.respondent_id, COALESCE(p.full_name, r.respondent_id) AS full_name,
                  p.participant_group, COALESCE(p.affiliation, '—') AS affiliation, p.age_group,
                  r.case_id, c.true_label, c.pattern, r.response, r.correct,
                  r.response_time_seconds, r.confidence, r.source, r.created_at
           FROM responses r
           JOIN cases c USING(case_id)
           JOIN respondents p USING(respondent_id)
           WHERE 1=1"""
    args: list[Any] = []
    if source in ("SYNTHETIC_DEMO", "FIELD_OBSERVATION"):
        q += " AND r.source = ?"
        args.append(source)
    if group in GROUPS:
        q += " AND p.participant_group = ?"
        args.append(group)
    q += " ORDER BY r.created_at DESC, r.respondent_id, r.case_id"
    return _fetchall(get_db(), q, args)


def fetch_respondents_summary(
    source: str | None = None,
    group: str | None = None,
    search: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    q = """SELECT p.respondent_id,
                  COALESCE(p.full_name, p.respondent_id) AS full_name,
                  p.participant_group,
                  COALESCE(p.affiliation, '—') AS affiliation,
                  COALESCE(p.age_group, '—') AS age_group,
                  p.source,
                  COALESCE(MAX(r.created_at), p.created_at) AS created_at,
                  COUNT(r.id) AS n_cases,
                  COALESCE(SUM(r.correct), 0) AS score,
                  COALESCE(AVG(r.response_time_seconds), 0) AS avg_time,
                  COALESCE(AVG(r.confidence), 0) AS avg_conf
           FROM respondents p
           LEFT JOIN responses r ON r.respondent_id = p.respondent_id
           WHERE 1=1"""
    args: list[Any] = []
    if source in ("SYNTHETIC_DEMO", "FIELD_OBSERVATION"):
        q += " AND p.source = ?"
        args.append(source)
    if group in GROUPS:
        q += " AND p.participant_group = ?"
        args.append(group)
    if search and search.strip():
        like = f"%{search.strip().lower()}%"
        q += " AND (LOWER(COALESCE(p.full_name, '')) LIKE ? OR LOWER(COALESCE(p.affiliation, '')) LIKE ? OR LOWER(p.respondent_id) LIKE ?)"
        args.extend([like, like, like])
    q += " GROUP BY p.respondent_id, p.full_name, p.participant_group, p.affiliation, p.age_group, p.source, p.created_at"
    q += " ORDER BY COALESCE(MAX(r.created_at), p.created_at) DESC"
    if limit is not None:
        q += f" LIMIT {int(limit)}"
    rows = _fetchall(get_db(), q, args)
    for r in rows:
        r["n_cases"] = int(r["n_cases"] or 0)
        r["score"] = int(r["score"] or 0)
        r["avg_time"] = round(float(r["avg_time"] or 0), 1)
        r["avg_conf"] = round(float(r["avg_conf"] or 0), 1)
        r["status"] = "Selesai" if r["n_cases"] >= 5 else "Sedang mengisi"
    return rows


def get_source_counts() -> dict[str, int]:
    con = get_db()
    out = {}
    for k in ("SYNTHETIC_DEMO", "FIELD_OBSERVATION"):
        row = _fetchone(con, "SELECT COUNT(*) AS cnt FROM respondents WHERE source = ?", (k,))
        out[k] = int(row["cnt"]) if row else 0
    return out
