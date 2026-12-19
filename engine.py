# -*- coding: utf-8 -*-
"""
Motor de Revisão Espaçada Neurocientífica (Pré-Montada Diariamente + Configurável pelo Usuário)
Sniper de Lacunas — Câmara dos Deputados (RICD + Reconhecimento de Fala, Transcrição e IA)
100% Local (SQLite) · Zero Extrapolação
"""
from __future__ import annotations

import contextvars
import datetime as dt
import json
import math
import os
import random
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
MATERIAIS_DIR = BASE_DIR / "Materiais"

IS_VERCEL = bool(os.environ.get("VERCEL"))
HAS_BLOB_CLOUD = bool(os.environ.get("BLOB_READ_WRITE_TOKEN"))

USERS_DIR = Path("/tmp/sniper_usuarios") if IS_VERCEL else (BASE_DIR / "usuarios")
ACTIVE_USER_FILE = USERS_DIR / "usuario_ativo.json"
LEGACY_DB_PATH = BASE_DIR / "progresso_sniper.db"

BRT_TZ = dt.timezone(dt.timedelta(hours=-3))

REQ_USER_VAR: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("req_user", default=None)
REQ_HAS_CHOICE_VAR: contextvars.ContextVar[Optional[bool]] = contextvars.ContextVar("req_has_choice", default=None)

_INITIALIZED_USERS: Set[str] = set()
_LOADED_BLOB_KEY: Dict[str, str] = {}
_LAST_SYNC_CHECK_TS: Dict[str, float] = {}

USERS_CATALOG: Dict[str, Dict[str, str]] = {
    "evans": {
        "id": "evans",
        "name": "Evans",
        "subtitle": "Perfil principal de estudos e configurações do Evans",
    },
    "carla": {
        "id": "carla",
        "name": "Carla",
        "subtitle": "Perfil separado e independente para a Carla",
    },
}

DEFAULT_EXAM_DATE = "2027-01-17"

SRS_PRESETS: Dict[str, Dict[str, Any]] = {
    "neuro_optimal": {
        "id": "neuro_optimal",
        "name": "Equilíbrio Ideal (Recomendado)",
        "steps": [1, 3, 7, 14, 21],
        "new_per_day": 15,
        "daily_limit": 25,
        "interleave": True,
        "requeue_errors": True,
        "compress_to_exam": True,
        "summary": "O jeito que o cérebro melhor grava: revisa amanhã, depois em 3 dias, 1 semana e 2 semanas, misturando as aulas.",
    },
    "intensive_sprint": {
        "id": "intensive_sprint",
        "name": "Ritmo Intenso (Reta Final)",
        "steps": [1, 2, 4, 8, 12],
        "new_per_day": 20,
        "daily_limit": 30,
        "interleave": True,
        "requeue_errors": True,
        "compress_to_exam": True,
        "summary": "As perguntas voltam em menos dias. Ótimo para decorar números, prazos e fórmulas rapidinho.",
    },
    "classic_ebbinghaus": {
        "id": "classic_ebbinghaus",
        "name": "Ritmo Mais Espaçado",
        "steps": [1, 4, 10, 20, 30],
        "new_per_day": 12,
        "daily_limit": 22,
        "interleave": True,
        "requeue_errors": True,
        "compress_to_exam": True,
        "summary": "Dá um descanso maior entre uma revisão e outra quando você já estiver acertando quase tudo.",
    },
}

RANKS = [
    {"level": 1, "min_xp": 0, "title": "Candidato Convocado", "badge": "01"},
    {"level": 2, "min_xp": 350, "title": "Atirador de Expediente", "badge": "02"},
    {"level": 3, "min_xp": 900, "title": "Revisor de Plenário", "badge": "03"},
    {"level": 4, "min_xp": 1800, "title": "Analista Registro e Redação", "badge": "04"},
    {"level": 5, "min_xp": 3200, "title": "Especialista Escriba & RICD", "badge": "05"},
    {"level": 6, "min_xp": 5000, "title": "Consultor Regimental de Elite", "badge": "06"},
    {"level": 7, "min_xp": 7500, "title": "Sniper Mestre da Câmara", "badge": "07"},
]

ACHIEVEMENTS_CATALOG = [
    {"id": "first_shot", "title": "Primeiro Disparo", "desc": "Concluiu o 1º cartão de revisão.", "icon": "🎯"},
    {"id": "combo_10", "title": "Mira Laser (10x)", "desc": "Acertou 10 lacunas seguidas sem erro.", "icon": "🔥"},
    {"id": "combo_20", "title": "Implacável (20x)", "desc": "Acertou 20 lacunas seguidas sem erro.", "icon": "⚡"},
    {"id": "headshot_10", "title": "Reflexo Instantâneo", "desc": "Acumulou 10 Headshots (< 4,5s).", "icon": "⏱️"},
    {"id": "sprint_12", "title": "Mestre do Sprint 60s", "desc": "Fez 12+ acertos em 60 segundos.", "icon": "🚀"},
    {"id": "blind_rescue_5", "title": "Dominou o que Errava", "desc": "Acertou 3 vezes seguidas 5 perguntas que antes errava.", "icon": "🧠"},
    {"id": "streak_3", "title": "Ritmo Firme (3 dias)", "desc": "Manteve 3 dias seguidos de revisão.", "icon": "📅"},
    {"id": "streak_7", "title": "Semana Blindada (7d)", "desc": "Manteve 7 dias seguidos de revisão.", "icon": "🏅"},
    {"id": "streak_14", "title": "Memória de Longo Prazo (14d)", "desc": "Manteve 14 dias seguidos rumo a 17/01.", "icon": "🏆"},
    {"id": "cover_ricd_100", "title": "Edital Fechado: RICD", "desc": "Revisou 100% dos cartões de Regimento Interno.", "icon": "🏛️"},
    {"id": "cover_fala_100", "title": "Edital Fechado: Fala & IA", "desc": "Revisou 100% dos cartões de Fala, Transcrição e IA.", "icon": "🎙️"},
    {"id": "cover_licitacoes_100", "title": "Edital Fechado: Licitações", "desc": "Revisou 100% dos cartões de Licitação e Contratos.", "icon": "📜"},
]


def now_brt() -> dt.datetime:
    return dt.datetime.now(BRT_TZ).replace(tzinfo=None)


def today_brt() -> dt.date:
    return now_brt().date()


def today_str() -> str:
    return today_brt().isoformat()


def parse_date(d_str: str) -> dt.date:
    try:
        return dt.date.fromisoformat(d_str)
    except Exception:
        return dt.date.fromisoformat(DEFAULT_EXAM_DATE)


def parse_steps_list(raw_steps: Any) -> List[int]:
    if isinstance(raw_steps, str):
        try:
            parsed = json.loads(raw_steps)
            if isinstance(parsed, list):
                raw_steps = parsed
            else:
                raw_steps = [int(x.strip()) for x in raw_steps.split(",") if x.strip().isdigit()]
        except Exception:
            raw_steps = [int(x.strip()) for x in raw_steps.split(",") if x.strip().isdigit()]
    if not isinstance(raw_steps, list):
        return [1, 3, 7, 14, 21]
    cleaned = sorted({max(1, min(90, int(x))) for x in raw_steps if str(x).strip().lstrip("-").isdigit()})
    return cleaned if len(cleaned) >= 2 else [1, 3, 7, 14, 21]


def set_request_user_context(user_id: Optional[str], has_explicit_choice: bool) -> None:
    if user_id and user_id in USERS_CATALOG:
        REQ_USER_VAR.set(user_id)
        REQ_HAS_CHOICE_VAR.set(has_explicit_choice)
    else:
        REQ_USER_VAR.set(None)
        REQ_HAS_CHOICE_VAR.set(False if IS_VERCEL else None)


def has_chosen_user_on_machine() -> bool:
    ctx_choice = REQ_HAS_CHOICE_VAR.get()
    if ctx_choice is not None:
        return ctx_choice
    if IS_VERCEL:
        return False
    return ACTIVE_USER_FILE.exists()


def get_active_user_id() -> str:
    ctx_uid = REQ_USER_VAR.get()
    if ctx_uid and ctx_uid in USERS_CATALOG:
        return ctx_uid
    if ACTIVE_USER_FILE.exists():
        try:
            data = json.loads(ACTIVE_USER_FILE.read_text(encoding="utf-8"))
            uid = str(data.get("active_user", "")).strip().lower()
            if uid in USERS_CATALOG:
                return uid
        except Exception:
            pass
    return "evans"


def get_user_db_path(user_id: Optional[str] = None) -> Path:
    uid = user_id if (user_id and user_id in USERS_CATALOG) else get_active_user_id()
    USERS_DIR.mkdir(parents=True, exist_ok=True)
    return USERS_DIR / f"{uid}.db"


def _raw_conn(uid: str) -> sqlite3.Connection:
    db_file = get_user_db_path(uid)
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def export_user_state_dict(uid: str) -> Dict[str, Any]:
    with _raw_conn(uid) as conn:
        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        prog_rows = conn.execute(
            """
            SELECT * FROM card_progress
            WHERE total_reviews > 0 OR lapses > 0 OR is_blind_spot = 1 OR box > 0
            """
        ).fetchall()
        ach_rows = conn.execute("SELECT * FROM unlocked_achievements").fetchall()
        log_rows = conn.execute(
            "SELECT * FROM review_logs ORDER BY id DESC LIMIT 3000"
        ).fetchall()
    return {
        "version": 1,
        "user_id": uid,
        "updated_at": now_brt().isoformat(timespec="seconds"),
        "profile": dict(prof) if prof else {},
        "card_progress": [dict(r) for r in prog_rows],
        "unlocked_achievements": [dict(r) for r in ach_rows],
        "review_logs": [dict(r) for r in reversed(log_rows)],
    }


def apply_user_state_dict(uid: str, state: Dict[str, Any]) -> None:
    if not isinstance(state, dict):
        return
    with _raw_conn(uid) as conn:
        p = state.get("profile") or {}
        if isinstance(p, dict) and p:
            cols = [
                "xp", "streak_days", "best_streak", "last_active_date",
                "recess_shields", "best_combo", "total_headshots", "best_sprint_score",
                "exam_date", "daily_goal_per_subject", "alert_times_json", "alerts_enabled",
                "srs_preset", "srs_steps_json", "new_cards_per_day", "interleave_topics",
                "requeue_errors", "compress_to_exam", "ui_palette", "ui_theme",
                "ui_effects", "sound_fx",
            ]
            present = [c for c in cols if c in p]
            if present:
                set_sql = ", ".join(f"{c} = ?" for c in present)
                conn.execute(
                    f"UPDATE profile SET {set_sql} WHERE id = 1",
                    tuple(p[c] for c in present),
                )

        conn.execute(
            """
            UPDATE card_progress
            SET box = 0, ease = 2.1, interval_days = 0, reps = 0, lapses = 0,
                total_reviews = 0, total_correct = 0, fastest_ms = NULL,
                is_blind_spot = 0, blind_spot_rescued = 0, due_date = NULL, last_reviewed_at = NULL
            """
        )
        for cp in state.get("card_progress") or []:
            cid = cp.get("card_id")
            if not cid:
                continue
            conn.execute(
                """
                UPDATE card_progress
                SET box = ?, ease = ?, interval_days = ?, reps = ?, lapses = ?,
                    total_reviews = ?, total_correct = ?, fastest_ms = ?,
                    is_blind_spot = ?, blind_spot_rescued = ?, due_date = ?, last_reviewed_at = ?
                WHERE card_id = ?
                """,
                (
                    cp.get("box", 0),
                    cp.get("ease", 2.1),
                    cp.get("interval_days", 0),
                    cp.get("reps", 0),
                    cp.get("lapses", 0),
                    cp.get("total_reviews", 0),
                    cp.get("total_correct", 0),
                    cp.get("fastest_ms"),
                    cp.get("is_blind_spot", 0),
                    cp.get("blind_spot_rescued", 0),
                    cp.get("due_date"),
                    cp.get("last_reviewed_at"),
                    cid,
                ),
            )

        conn.execute("DELETE FROM unlocked_achievements")
        for ach in state.get("unlocked_achievements") or []:
            if ach.get("achievement_id"):
                conn.execute(
                    "INSERT OR IGNORE INTO unlocked_achievements (achievement_id, unlocked_at) VALUES (?, ?)",
                    (ach["achievement_id"], ach.get("unlocked_at", now_brt().isoformat(timespec="seconds"))),
                )

        conn.execute("DELETE FROM review_logs")
        for lg in state.get("review_logs") or []:
            if lg.get("card_id"):
                conn.execute(
                    """
                    INSERT INTO review_logs (
                        card_id, subject, mode, correct, hesitated, response_ms,
                        xp_earned, reviewed_date, reviewed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lg["card_id"],
                        lg.get("subject", "ricd"),
                        lg.get("mode", "daily"),
                        lg.get("correct", 0),
                        lg.get("hesitated", 0),
                        lg.get("response_ms", 0),
                        lg.get("xp_earned", 0),
                        lg.get("reviewed_date", today_str()),
                        lg.get("reviewed_at", now_brt().isoformat(timespec="seconds")),
                    ),
                )


def _pull_user_state_from_blob(uid: str) -> None:
    if not HAS_BLOB_CLOUD:
        return
    now_mono = time.monotonic()
    if (now_mono - _LAST_SYNC_CHECK_TS.get(uid, 0.0)) < 2.5 and uid in _LOADED_BLOB_KEY:
        return
    try:
        from vercel.blob import sync as vercel_blob

        prefix = f"sniper-state/{uid}/"
        items = list(vercel_blob.query_blobs(prefix=prefix))
        _LAST_SYNC_CHECK_TS[uid] = now_mono
        if not items:
            _LOADED_BLOB_KEY[uid] = "__empty__"
            return
        latest = max(items, key=lambda x: x.pathname)
        if _LOADED_BLOB_KEY.get(uid) == latest.pathname:
            return
        res = vercel_blob.get_blob(latest.url, access="private")
        data = json.loads(res.body.decode("utf-8"))
        apply_user_state_dict(uid, data)
        _LOADED_BLOB_KEY[uid] = latest.pathname
    except Exception as exc:
        print(f"[WARN] Falha ao sincronizar estado da nuvem ({uid}): {exc}")


def sync_user_to_cloud(user_id: Optional[str] = None) -> None:
    if not HAS_BLOB_CLOUD:
        return
    uid = user_id if (user_id and user_id in USERS_CATALOG) else get_active_user_id()
    try:
        from vercel.blob import sync as vercel_blob

        state = export_user_state_dict(uid)
        payload = json.dumps(state, ensure_ascii=False).encode("utf-8")
        ts_ms = int(time.time() * 1000)
        key = f"sniper-state/{uid}/v_{ts_ms:015d}_{random.randint(100, 999)}.json"
        vercel_blob.put_blob(
            key,
            payload,
            access="private",
            content_type="application/json",
            add_random_suffix=False,
        )
        _LOADED_BLOB_KEY[uid] = key
        _LAST_SYNC_CHECK_TS[uid] = time.monotonic()

        # Mantém apenas os 2 snapshots mais recentes por usuário (backup rotativo enxuto)
        items = sorted(vercel_blob.query_blobs(prefix=f"sniper-state/{uid}/"), key=lambda x: x.pathname)
        if len(items) > 2:
            old_urls = [it.url for it in items[:-2]]
            vercel_blob.delete_blob(old_urls)
    except Exception as exc:
        print(f"[WARN] Falha ao salvar estado na nuvem ({uid}): {exc}")


def ensure_user_ready(uid: str) -> None:
    if uid not in _INITIALIZED_USERS:
        _INITIALIZED_USERS.add(uid)
        if not IS_VERCEL:
            _migrate_legacy_db_to_evans()
        _init_single_user_db(uid)
        _load_cards_into_raw_uid(uid)
    if HAS_BLOB_CLOUD:
        _pull_user_state_from_blob(uid)


def get_conn(user_id: Optional[str] = None) -> sqlite3.Connection:
    uid = user_id if (user_id and user_id in USERS_CATALOG) else get_active_user_id()
    ensure_user_ready(uid)
    return _raw_conn(uid)


def _migrate_legacy_db_to_evans() -> None:
    """Migra o banco original progresso_sniper.db para usuarios/evans.db sem perder dados."""
    if IS_VERCEL:
        return
    USERS_DIR.mkdir(parents=True, exist_ok=True)
    evans_db = USERS_DIR / "evans.db"
    if not evans_db.exists() and LEGACY_DB_PATH.exists():
        src = sqlite3.connect(str(LEGACY_DB_PATH))
        dst = sqlite3.connect(str(evans_db))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        if not ACTIVE_USER_FILE.exists():
            ACTIVE_USER_FILE.write_text(
                json.dumps({"active_user": "evans"}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )


def _init_single_user_db(uid: str) -> None:
    with _raw_conn(uid) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cards (
                id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                module TEXT NOT NULL,
                category TEXT NOT NULL,
                prompt TEXT NOT NULL,
                answer TEXT NOT NULL,
                options_json TEXT NOT NULL,
                explanation TEXT NOT NULL,
                source_pdf TEXT NOT NULL,
                source_page INTEGER NOT NULL DEFAULT 1,
                source_ref TEXT NOT NULL DEFAULT '',
                source_rect_json TEXT NOT NULL DEFAULT '',
                source_snippet TEXT NOT NULL DEFAULT '',
                is_hot_update INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS card_progress (
                card_id TEXT PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE,
                box INTEGER NOT NULL DEFAULT 0,
                ease REAL NOT NULL DEFAULT 2.1,
                interval_days INTEGER NOT NULL DEFAULT 0,
                reps INTEGER NOT NULL DEFAULT 0,
                lapses INTEGER NOT NULL DEFAULT 0,
                total_reviews INTEGER NOT NULL DEFAULT 0,
                total_correct INTEGER NOT NULL DEFAULT 0,
                fastest_ms INTEGER,
                is_blind_spot INTEGER NOT NULL DEFAULT 0,
                blind_spot_rescued INTEGER NOT NULL DEFAULT 0,
                due_date TEXT,
                last_reviewed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS review_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                card_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                mode TEXT NOT NULL,
                correct INTEGER NOT NULL,
                hesitated INTEGER NOT NULL DEFAULT 0,
                response_ms INTEGER NOT NULL DEFAULT 0,
                xp_earned INTEGER NOT NULL DEFAULT 0,
                reviewed_date TEXT NOT NULL,
                reviewed_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                xp INTEGER NOT NULL DEFAULT 0,
                streak_days INTEGER NOT NULL DEFAULT 0,
                best_streak INTEGER NOT NULL DEFAULT 0,
                last_active_date TEXT,
                recess_shields INTEGER NOT NULL DEFAULT 1,
                best_combo INTEGER NOT NULL DEFAULT 0,
                total_headshots INTEGER NOT NULL DEFAULT 0,
                best_sprint_score INTEGER NOT NULL DEFAULT 0,
                exam_date TEXT NOT NULL DEFAULT '2027-01-17',
                daily_goal_per_subject INTEGER NOT NULL DEFAULT 25,
                alert_times_json TEXT NOT NULL DEFAULT '["09:00", "19:30"]',
                alerts_enabled INTEGER NOT NULL DEFAULT 1,
                srs_preset TEXT NOT NULL DEFAULT 'neuro_optimal',
                srs_steps_json TEXT NOT NULL DEFAULT '[1, 3, 7, 14, 21]',
                new_cards_per_day INTEGER NOT NULL DEFAULT 15,
                interleave_topics INTEGER NOT NULL DEFAULT 1,
                requeue_errors INTEGER NOT NULL DEFAULT 1,
                compress_to_exam INTEGER NOT NULL DEFAULT 1,
                ui_palette TEXT NOT NULL DEFAULT 'original',
                ui_theme TEXT NOT NULL DEFAULT 'light',
                ui_effects TEXT NOT NULL DEFAULT 'full',
                sound_fx INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS unlocked_achievements (
                achievement_id TEXT PRIMARY KEY,
                unlocked_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_cards_subject ON cards(subject);
            CREATE INDEX IF NOT EXISTS idx_progress_due ON card_progress(due_date);
            CREATE INDEX IF NOT EXISTS idx_logs_date ON review_logs(reviewed_date, subject);
            """
        )

        # Migração segura caso o banco já tenha sido criado na versão anterior
        existing_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(profile)").fetchall()
        }
        migrations = [
            ("srs_preset", "TEXT NOT NULL DEFAULT 'neuro_optimal'"),
            ("srs_steps_json", "TEXT NOT NULL DEFAULT '[1, 3, 7, 14, 21]'"),
            ("new_cards_per_day", "INTEGER NOT NULL DEFAULT 15"),
            ("interleave_topics", "INTEGER NOT NULL DEFAULT 1"),
            ("requeue_errors", "INTEGER NOT NULL DEFAULT 1"),
            ("compress_to_exam", "INTEGER NOT NULL DEFAULT 1"),
            ("ui_palette", "TEXT NOT NULL DEFAULT 'original'"),
            ("ui_theme", "TEXT NOT NULL DEFAULT 'light'"),
            ("ui_effects", "TEXT NOT NULL DEFAULT 'full'"),
            ("sound_fx", "INTEGER NOT NULL DEFAULT 1"),
        ]
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                conn.execute(f"ALTER TABLE profile ADD COLUMN {col_name} {col_def};")

        existing_card_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(cards)").fetchall()
        }
        for c_name, c_def in [
            ("source_rect_json", "TEXT NOT NULL DEFAULT ''"),
            ("source_snippet", "TEXT NOT NULL DEFAULT ''"),
        ]:
            if c_name not in existing_card_cols:
                conn.execute(f"ALTER TABLE cards ADD COLUMN {c_name} {c_def};")

        cur = conn.execute("SELECT id FROM profile WHERE id = 1").fetchone()
        if not cur:
            conn.execute(
                "INSERT INTO profile (id, exam_date) VALUES (1, ?)",
                (DEFAULT_EXAM_DATE,),
            )


def init_db(user_id: Optional[str] = None) -> None:
    if not IS_VERCEL:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
    USERS_DIR.mkdir(parents=True, exist_ok=True)
    _migrate_legacy_db_to_evans()
    targets = [user_id] if (user_id and user_id in USERS_CATALOG) else list(USERS_CATALOG.keys())
    for uid in targets:
        _init_single_user_db(uid)


def _load_cards_into_raw_uid(uid: str) -> Dict[str, int]:
    files = [
        ("ricd", DATA_DIR / "cards_ricd.json"),
        ("fala_ia", DATA_DIR / "cards_fala_ia.json"),
        ("licitacoes", DATA_DIR / "cards_licitacoes.json"),
        ("extra", DATA_DIR / "cards_extra_sync.json"),
    ]
    counts = {"ricd": 0, "fala_ia": 0, "licitacoes": 0, "extra": 0}
    with _raw_conn(uid) as conn:
        for key, path in files:
            if not path.exists():
                continue
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:
                print(f"[WARN] Falha ao ler {path}: {exc}")
                continue
            if not isinstance(raw, list):
                continue
            for item in raw:
                cid = str(item.get("id", "")).strip()
                prompt = str(item.get("prompt", "")).strip()
                answer = str(item.get("answer", "")).strip()
                options = item.get("options", [])
                if not cid or "{{lacuna}}" not in prompt or not answer or len(options) < 2:
                    continue
                if answer not in options:
                    options = [answer] + [o for o in options if o != answer][:3]
                subj = str(item.get("subject", key if key != "extra" else "ricd")).strip()
                conn.execute(
                    """
                    INSERT INTO cards (
                        id, subject, module, category, prompt, answer,
                        options_json, explanation, source_pdf, source_page,
                        source_ref, source_rect_json, source_snippet, is_hot_update
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        subject=excluded.subject,
                        module=excluded.module,
                        category=excluded.category,
                        prompt=excluded.prompt,
                        answer=excluded.answer,
                        options_json=excluded.options_json,
                        explanation=excluded.explanation,
                        source_pdf=excluded.source_pdf,
                        source_page=excluded.source_page,
                        source_ref=excluded.source_ref,
                        source_rect_json=excluded.source_rect_json,
                        source_snippet=excluded.source_snippet,
                        is_hot_update=excluded.is_hot_update
                    """,
                    (
                        cid,
                        subj,
                        str(item.get("module", "Geral")).strip(),
                        str(item.get("category", "Regra / Exceção")).strip(),
                        prompt,
                        answer,
                        json.dumps(options, ensure_ascii=False),
                        str(item.get("explanation", "")).strip(),
                        str(item.get("source_pdf", "")).strip(),
                        int(item.get("source_page", 1) or 1),
                        str(item.get("source_ref", "")).strip(),
                        json.dumps(item.get("source_rect") or []),
                        str(item.get("source_snippet", "")).strip(),
                        1 if item.get("is_hot_update") else 0,
                    ),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO card_progress (card_id) VALUES (?)",
                    (cid,),
                )
                counts[key] = counts.get(key, 0) + 1
    return counts


def load_json_cards_into_db(user_id: Optional[str] = None) -> Dict[str, int]:
    """Carrega/atualiza cartões dos JSONs locais em data/ nos perfis sem nunca apagar progresso."""
    targets = [user_id] if (user_id and user_id in USERS_CATALOG) else list(USERS_CATALOG.keys())
    last_counts = {"ricd": 0, "fala_ia": 0, "licitacoes": 0, "extra": 0}
    for uid in targets:
        _init_single_user_db(uid)
        last_counts = _load_cards_into_raw_uid(uid)
        _INITIALIZED_USERS.add(uid)
    return last_counts


def set_active_user(user_id: str) -> Dict[str, Any]:
    uid = str(user_id).strip().lower()
    if uid not in USERS_CATALOG:
        raise ValueError(f"Usuário inválido: {user_id}")
    set_request_user_context(uid, True)
    ensure_user_ready(uid)
    if not IS_VERCEL:
        USERS_DIR.mkdir(parents=True, exist_ok=True)
        ACTIVE_USER_FILE.write_text(
            json.dumps({"active_user": uid}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return get_dashboard_stats()


def import_user_backup(state: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    uid = user_id if (user_id and user_id in USERS_CATALOG) else get_active_user_id()
    ensure_user_ready(uid)
    apply_user_state_dict(uid, state)
    sync_user_to_cloud(uid)
    return get_dashboard_stats()


def compute_rank(xp: int) -> Dict[str, Any]:
    current = RANKS[0]
    next_rank = None
    for idx, r in enumerate(RANKS):
        if xp >= r["min_xp"]:
            current = r
            next_rank = RANKS[idx + 1] if idx + 1 < len(RANKS) else None
    if next_rank:
        span = max(1, next_rank["min_xp"] - current["min_xp"])
        prog = min(100, int(((xp - current["min_xp"]) / span) * 100))
        xp_to_next = next_rank["min_xp"] - xp
    else:
        prog = 100
        xp_to_next = 0
    return {
        "level": current["level"],
        "title": current["title"],
        "badge": current["badge"],
        "xp": xp,
        "next_title": next_rank["title"] if next_rank else "Patente Máxima",
        "next_min_xp": next_rank["min_xp"] if next_rank else current["min_xp"],
        "xp_to_next": xp_to_next,
        "progress_pct": prog,
    }


def compute_next_interval(
    *,
    correct: bool,
    hesitated: bool,
    response_ms: int,
    prev_box: int,
    prev_reps: int,
    prev_ease: float,
    today: dt.date,
    exam_date: dt.date,
    steps_days: List[int],
    compress_to_exam: bool = True,
    lapses: int = 0,
    is_blind_spot: bool = False,
    is_requeue: bool = False,
) -> Dict[str, Any]:
    """
    Calcula o próximo intervalo combinando os degraus configurados com penalidade
    real para erros/chutes (para aparecerem muito mais vezes) e compressão até a prova.
    """
    days_to_exam = (exam_date - today).days
    ladder = steps_days if steps_days else [1, 3, 7, 14, 21]
    first_step = max(1, ladder[0])

    if not correct:
        return {
            "box": 1,
            "reps": 0,
            "ease": round(max(1.3, prev_ease - 0.22), 2),
            "interval_days": first_step,
            "due_date": (today + dt.timedelta(days=first_step)).isoformat(),
        }

    if is_requeue:
        # Acerto no re-teste do mesmo dia: fixa hoje, mas mantém reps=0 p/ cobrar amanhã (+1 dia) de verdade
        return {
            "box": 1,
            "reps": 0,
            "ease": prev_ease,
            "interval_days": first_step,
            "due_date": (today + dt.timedelta(days=first_step)).isoformat(),
        }

    if hesitated:
        # Chute ou dúvida: zera sequência confiante e volta obrigatoriamente no 1º degrau (+1 dia)
        return {
            "box": 1,
            "reps": 0,
            "ease": round(max(1.3, prev_ease - 0.15), 2),
            "interval_days": first_step,
            "due_date": (today + dt.timedelta(days=first_step)).isoformat(),
        }

    new_reps = prev_reps + 1
    fast_bonus = 0 < response_ms <= 5000
    new_ease = round(min(2.5, prev_ease + (0.08 if fast_bonus else 0.02)), 2)

    step_idx = min(new_reps - 1, len(ladder) - 1)
    base_step = ladder[step_idx]
    if new_reps <= len(ladder):
        raw_interval = float(base_step)
    else:
        extra_cycles = new_reps - len(ladder)
        raw_interval = ladder[-1] * ((new_ease / 1.8) ** extra_cycles)

    # Freio de repetição reforçada: questões já erradas ou marcadas com dúvida sobem mais devagar
    # e aparecem quase o dobro de vezes até a prova
    if lapses >= 2:
        penalty_factor = 0.45
    elif lapses == 1:
        penalty_factor = 0.60
    elif is_blind_spot:
        penalty_factor = 0.65
    else:
        penalty_factor = 1.0

    interval = max(1, int(round(raw_interval * penalty_factor)))
    new_box = min(5, step_idx + 1)
    if (lapses > 0 or is_blind_spot) and new_reps < 3:
        new_box = min(new_box, 2)

    if compress_to_exam and days_to_exam > 1:
        # Encurta intervalos na reta final para garantir múltiplas revisões de 100% dos cartões até 17/01
        if days_to_exam <= 6:
            interval = min(interval, 2)
        elif days_to_exam <= 14:
            interval = min(interval, max(3, days_to_exam // 2))
        elif days_to_exam <= 35:
            interval = min(interval, max(3, int(round(days_to_exam * 0.45))))

        max_allowed = max(1, days_to_exam - 1)
        interval = min(interval, max_allowed)

    due = today + dt.timedelta(days=max(1, interval))
    return {
        "box": new_box,
        "reps": new_reps,
        "ease": new_ease,
        "interval_days": max(1, interval),
        "due_date": due.isoformat(),
    }


def _interleave_rows_by_module(rows: List[sqlite3.Row]) -> List[sqlite3.Row]:
    """Intercala cartões de diferentes Aulas/Capítulos (Rohrer & Taylor Interleaved Practice)."""
    by_mod: Dict[str, List[sqlite3.Row]] = {}
    for r in rows:
        by_mod.setdefault(r["module"], []).append(r)
    mod_keys = list(by_mod.keys())
    out: List[sqlite3.Row] = []
    idx = 0
    while any(by_mod.values()):
        mk = mod_keys[idx % len(mod_keys)]
        if by_mod[mk]:
            out.append(by_mod[mk].pop(0))
        idx += 1
    return out


def serialize_card(row: sqlite3.Row, phase_tag: str = "") -> Dict[str, Any]:
    opts = json.loads(row["options_json"])
    shuffled = list(opts)
    random.shuffle(shuffled)
    raw_rect = row["source_rect_json"] if "source_rect_json" in row.keys() else ""
    try:
        parsed_rect = json.loads(raw_rect) if raw_rect else None
    except Exception:
        parsed_rect = None
    return {
        "id": row["id"],
        "subject": row["subject"],
        "module": row["module"],
        "category": row["category"],
        "prompt": row["prompt"],
        "answer": row["answer"],
        "options": shuffled,
        "explanation": row["explanation"],
        "source_pdf": row["source_pdf"],
        "source_page": row["source_page"],
        "source_ref": row["source_ref"],
        "source_rect": parsed_rect if (isinstance(parsed_rect, list) and len(parsed_rect) == 4) else None,
        "source_snippet": (row["source_snippet"] if "source_snippet" in row.keys() else "") or "",
        "is_hot_update": bool(row["is_hot_update"]),
        "box": row["box"],
        "reps": row["reps"],
        "lapses": row["lapses"],
        "total_reviews": row["total_reviews"],
        "is_blind_spot": bool(row["is_blind_spot"]),
        "due_date": row["due_date"],
        "neuro_phase": phase_tag,
    }


def build_daily_neuro_plan(
    conn: sqlite3.Connection,
    *,
    subject: str,
    prof: sqlite3.Row,
    today: dt.date,
    module_filter: Optional[str] = None,
    category_filter: Optional[str] = None,
    override_limit: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Monta automaticamente a Revisão Diária Neurocientífica em 3 fases cognitivas:
      Fase 1 — Reconsolidação Crítica (Pontos Cegos & Caixa 1 / D+1 vencendo)
      Fase 2 — Evocação Espaçada Intercalada (Caixas 2..5 vencendo hoje)
      Fase 3 — Codificação Ativa (Cota diária ótima de cartões inéditos p/ fechar edital antes da prova)
    """
    t_str = today.isoformat()
    exam_date = parse_date(prof["exam_date"])
    days_remaining = max(1, (exam_date - today).days)
    daily_limit = int(override_limit or prof["daily_goal_per_subject"] or 25)
    configured_new = int(prof["new_cards_per_day"] or 15)
    use_interleave = bool(prof["interleave_topics"])

    where = ["c.subject = ?"]
    params: List[Any] = [subject]
    if module_filter:
        where.append("c.module = ?")
        params.append(module_filter)
    if category_filter:
        where.append("c.category = ?")
        params.append(category_filter)
    where_sql = " AND ".join(where)

    base_select = f"""
        SELECT c.*, p.box, p.ease, p.interval_days, p.reps, p.lapses,
               p.total_reviews, p.total_correct, p.is_blind_spot, p.due_date
        FROM cards c
        JOIN card_progress p ON p.card_id = c.id
        WHERE {where_sql}
    """

    unseen_total = conn.execute(
        f"""
        SELECT COUNT(*) AS cnt FROM cards c
        JOIN card_progress p ON p.card_id = c.id
        WHERE {where_sql} AND p.total_reviews = 0
        """,
        params,
    ).fetchone()["cnt"]

    introduced_today = conn.execute(
        f"""
        SELECT COUNT(*) AS cnt FROM (
            SELECT rl.card_id
            FROM review_logs rl
            JOIN cards c ON c.id = rl.card_id
            WHERE {where_sql}
            GROUP BY rl.card_id
            HAVING MIN(rl.reviewed_date) = ?
        )
        """,
        params + [t_str],
    ).fetchone()["cnt"]

    # Reserva cota mínima de perguntas inéditas p/ fechar 100% do material com >= 14 dias antes de 17/01
    intro_window = max(1, days_remaining - 14)
    if unseen_total > 0:
        pace_target_today = math.ceil((unseen_total + introduced_today) / intro_window)
        guaranteed_new = min(unseen_total, max(0, pace_target_today - introduced_today))
    else:
        guaranteed_new = 0

    if override_limit is not None:
        guaranteed_new = min(guaranteed_new, daily_limit)
        due_budget = max(0, daily_limit - guaranteed_new)
    else:
        due_budget = max(daily_limit, 28)

    # Fase 1: Reconsolidação Crítica (vencidos com erro recente / ponto cego ou caixa 1 D+1)
    phase1_rows = conn.execute(
        base_select
        + """
        AND p.total_reviews > 0 AND p.due_date <= ?
        AND (p.is_blind_spot = 1 OR p.box <= 1)
        ORDER BY p.is_blind_spot DESC, p.lapses DESC, p.due_date ASC
        LIMIT ?
        """,
        params + [t_str, due_budget],
    ).fetchall()
    p1_ids = {r["id"] for r in phase1_rows}

    # Fase 2: Evocação Espaçada (vencidos de caixas >= 2)
    rem_after_p1 = max(0, due_budget - len(phase1_rows))
    phase2_rows: List[sqlite3.Row] = []
    if rem_after_p1 > 0:
        raw_p2 = conn.execute(
            base_select
            + """
            AND p.total_reviews > 0 AND p.due_date <= ? AND p.box >= 2
            ORDER BY c.is_hot_update DESC, p.due_date ASC, p.box ASC
            LIMIT ?
            """,
            params + [t_str, rem_after_p1],
        ).fetchall()
        phase2_rows = [r for r in raw_p2 if r["id"] not in p1_ids]
        if use_interleave and len(phase2_rows) > 2:
            phase2_rows = _interleave_rows_by_module(phase2_rows)

    # Fase 3: Codificação Ativa de Novos Conceitos (nunca zerada pelos vencidos enquanto houver meta do dia)
    due_today_count = len(phase1_rows) + len(phase2_rows)
    free_slots = max(0, daily_limit - due_today_count)
    if due_today_count == 0:
        desired_new = min(daily_limit, max(configured_new, guaranteed_new))
    else:
        desired_new = max(guaranteed_new, min(free_slots, configured_new))

    if override_limit is not None:
        desired_new = min(desired_new, max(0, daily_limit - due_today_count))

    new_quota = min(unseen_total, desired_new)
    phase3_rows: List[sqlite3.Row] = []
    if new_quota > 0:
        all_unseen = conn.execute(
            base_select
            + """
            AND p.total_reviews = 0
            ORDER BY c.is_hot_update DESC, c.module ASC, c.id ASC
            """,
            params,
        ).fetchall()
        ordered_unseen = _interleave_rows_by_module(list(all_unseen)) if use_interleave else list(all_unseen)
        phase3_rows = ordered_unseen[:new_quota]

    cards = (
        [serialize_card(r, "01 · Reforçando o que errou") for r in phase1_rows]
        + [serialize_card(r, "02 · Relembrando na hora certa") for r in phase2_rows]
        + [serialize_card(r, "03 · Pergunta nova") for r in phase3_rows]
    )

    # Se use_interleave=True, mantém Fase 1 no início (prioridade neural) e intercala levemente Fase 2 e 3
    if use_interleave and len(phase2_rows) > 0 and len(phase3_rows) > 0:
        head = cards[: len(phase1_rows)]
        tail = cards[len(phase1_rows) :]
        random.shuffle(tail)
        cards = head + tail

    est_minutes = max(2, int(round((len(cards) * 14) / 60))) if cards else 0

    return {
        "cards": cards,
        "breakdown": {
            "reconsolidation": len(phase1_rows),
            "spaced_interleaved": len(phase2_rows),
            "new_encoding": len(phase3_rows),
            "total": len(cards),
            "estimated_minutes": est_minutes,
        },
    }


def get_session_cards(
    *,
    subject: str,
    mode: str = "daily",
    module_filter: Optional[str] = None,
    category_filter: Optional[str] = None,
    limit: int = 25,
) -> Dict[str, Any]:
    today = today_brt()

    with get_conn() as conn:
        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        exam_date = parse_date(prof["exam_date"] if prof else DEFAULT_EXAM_DATE)
        days_remaining = max(1, (exam_date - today).days)
        requeue_errors = bool(prof["requeue_errors"])

        if mode == "daily":
            plan = build_daily_neuro_plan(
                conn,
                subject=subject,
                prof=prof,
                today=today,
                module_filter=module_filter,
                category_filter=category_filter,
                override_limit=limit,
            )
            return {
                "subject": subject,
                "mode": mode,
                "count": len(plan["cards"]),
                "days_remaining": days_remaining,
                "requeue_errors": requeue_errors,
                "breakdown": plan["breakdown"],
                "cards": plan["cards"],
            }

        where = ["c.subject = ?"]
        params: List[Any] = [subject]
        if module_filter:
            where.append("c.module = ?")
            params.append(module_filter)
        if category_filter:
            where.append("c.category = ?")
            params.append(category_filter)
        where_sql = " AND ".join(where)

        base_select = f"""
            SELECT c.*, p.box, p.ease, p.interval_days, p.reps, p.lapses,
                   p.total_reviews, p.total_correct, p.is_blind_spot, p.due_date
            FROM cards c
            JOIN card_progress p ON p.card_id = c.id
            WHERE {where_sql}
        """

        if mode == "blind_spots":
            rows = conn.execute(
                base_select
                + """
                AND (p.is_blind_spot = 1 OR p.lapses > 0)
                ORDER BY p.is_blind_spot DESC, p.lapses DESC, COALESCE(p.due_date, '0000-00-00') ASC
                LIMIT ?
                """,
                params + [limit],
            ).fetchall()
            tag = "01 · Treinando o que já errou"
        elif mode == "sprint":
            rows = conn.execute(
                base_select + " ORDER BY RANDOM() LIMIT ?",
                params + [max(limit, 55)],
            ).fetchall()
            tag = "Sprint 60s"
        elif mode == "new_boost":
            all_unseen = conn.execute(
                base_select
                + """
                AND p.total_reviews = 0
                ORDER BY c.is_hot_update DESC, c.module ASC, c.id ASC
                """,
                params,
            ).fetchall()
            rows = (_interleave_rows_by_module(list(all_unseen)) if prof["interleave_topics"] else list(all_unseen))[:limit]
            tag = "03 · Perguntas inéditas"
        else:
            rows = conn.execute(
                base_select
                + """
                ORDER BY p.is_blind_spot DESC, p.box ASC, RANDOM()
                LIMIT ?
                """,
                params + [limit],
            ).fetchall()
            tag = "Treino Focado"

        cards = [serialize_card(r, tag) for r in rows]
        return {
            "subject": subject,
            "mode": mode,
            "count": len(cards),
            "days_remaining": days_remaining,
            "requeue_errors": requeue_errors,
            "cards": cards,
        }


def record_review(
    *,
    card_id: str,
    correct: bool,
    hesitated: bool = False,
    response_ms: int = 5000,
    mode: str = "daily",
    combo: int = 0,
    hardcore_typed: bool = False,
    is_requeue: bool = False,
) -> Dict[str, Any]:
    today = today_brt()
    t_str = today.isoformat()
    now_iso = now_brt().isoformat(timespec="seconds")

    with get_conn() as conn:
        card = conn.execute(
            """
            SELECT c.*, p.box, p.ease, p.interval_days, p.reps, p.lapses,
                   p.total_reviews, p.total_correct, p.fastest_ms,
                   p.is_blind_spot, p.blind_spot_rescued
            FROM cards c
            JOIN card_progress p ON p.card_id = c.id
            WHERE c.id = ?
            """,
            (card_id,),
        ).fetchone()
        if not card:
            raise ValueError(f"Cartão não encontrado: {card_id}")

        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        exam_date = parse_date(prof["exam_date"])
        steps_days = parse_steps_list(prof["srs_steps_json"])
        compress_flag = bool(prof["compress_to_exam"])

        new_lapses = card["lapses"] + (0 if correct else 1)
        was_blind = bool(card["is_blind_spot"])

        sched = compute_next_interval(
            correct=correct,
            hesitated=hesitated,
            response_ms=response_ms,
            prev_box=card["box"],
            prev_reps=card["reps"],
            prev_ease=card["ease"],
            today=today,
            exam_date=exam_date,
            steps_days=steps_days,
            compress_to_exam=compress_flag,
            lapses=new_lapses,
            is_blind_spot=was_blind or hesitated or (not correct),
            is_requeue=is_requeue,
        )

        new_total_reviews = card["total_reviews"] + 1
        new_total_correct = card["total_correct"] + (1 if correct else 0)

        rescued_now = False
        if not correct or hesitated:
            is_blind = 1
        elif is_requeue:
            is_blind = 1 if was_blind else 0
        else:
            if was_blind and sched["reps"] >= 3:
                is_blind = 0
                rescued_now = True
            else:
                is_blind = 1 if was_blind else 0

        new_rescued_count = card["blind_spot_rescued"] + (1 if rescued_now else 0)
        fastest = card["fastest_ms"]
        if correct and not is_requeue and response_ms > 0:
            fastest = response_ms if fastest is None else min(fastest, response_ms)

        conn.execute(
            """
            UPDATE card_progress
            SET box = ?, ease = ?, interval_days = ?, reps = ?, lapses = ?,
                total_reviews = ?, total_correct = ?, fastest_ms = ?,
                is_blind_spot = ?, blind_spot_rescued = ?, due_date = ?,
                last_reviewed_at = ?
            WHERE card_id = ?
            """,
            (
                sched["box"],
                sched["ease"],
                sched["interval_days"],
                sched["reps"],
                new_lapses,
                new_total_reviews,
                new_total_correct,
                fastest,
                is_blind,
                new_rescued_count,
                sched["due_date"],
                now_iso,
                card_id,
            ),
        )

        is_headshot = bool(correct and not hesitated and not is_requeue and 0 < response_ms <= 4500)
        xp_earned = 0
        if correct:
            if is_requeue:
                xp_earned = 8
            else:
                base_xp = 12 if hesitated else 20
                if is_headshot:
                    base_xp += 10
                if card["is_hot_update"]:
                    base_xp += 5
                if rescued_now:
                    base_xp += 25
                combo_mult = min(2.0, 1.0 + (min(combo, 20) * 0.05))
                typed_mult = 1.4 if hardcore_typed else 1.0
                xp_earned = int(round(base_xp * combo_mult * typed_mult))
        else:
            xp_earned = 3

        conn.execute(
            """
            INSERT INTO review_logs (
                card_id, subject, mode, correct, hesitated, response_ms,
                xp_earned, reviewed_date, reviewed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                card_id,
                card["subject"],
                mode,
                1 if correct else 0,
                1 if hesitated else 0,
                max(0, int(response_ms)),
                xp_earned,
                t_str,
                now_iso,
            ),
        )

        new_xp = prof["xp"] + xp_earned
        streak = prof["streak_days"]
        shields = prof["recess_shields"]
        last_active = prof["last_active_date"]
        shield_used = False

        if last_active != t_str:
            if last_active:
                delta = (today - parse_date(last_active)).days
                if delta == 1:
                    streak += 1
                elif delta == 2 and shields > 0:
                    shields -= 1
                    streak += 1
                    shield_used = True
                elif delta > 1:
                    streak = 1
            else:
                streak = 1
            if streak > 0 and streak % 5 == 0 and shields < 2:
                shields += 1

        best_streak = max(prof["best_streak"], streak)
        best_combo = max(prof["best_combo"], combo if correct else 0)
        total_headshots = prof["total_headshots"] + (1 if is_headshot else 0)

        conn.execute(
            """
            UPDATE profile
            SET xp = ?, streak_days = ?, best_streak = ?, last_active_date = ?,
                recess_shields = ?, best_combo = ?, total_headshots = ?
            WHERE id = 1
            """,
            (
                new_xp,
                streak,
                best_streak,
                t_str,
                shields,
                best_combo,
                total_headshots,
            ),
        )

        newly_unlocked = _check_and_unlock_achievements(
            conn,
            streak=streak,
            best_combo=best_combo,
            total_headshots=total_headshots,
            best_sprint=prof["best_sprint_score"],
        )

    sync_user_to_cloud()
    return {
        "card_id": card_id,
        "correct": correct,
        "hesitated": hesitated,
        "is_headshot": is_headshot,
        "rescued_blind_spot": rescued_now,
        "shield_used": shield_used,
        "xp_earned": xp_earned,
        "rank": compute_rank(new_xp),
        "streak_days": streak,
        "next_interval_days": sched["interval_days"],
        "next_due_date": sched["due_date"],
        "new_box": sched["box"],
        "newly_unlocked": newly_unlocked,
    }


def mark_last_review_hesitated(*, card_id: str) -> Dict[str, Any]:
    """
    Reclassifica a resposta recém-dada pelo usuário como 'Chutei / Fiquei na dúvida'
    sem duplicar XP nem inflar contagem de revisões: zera a sequência confiante (reps=0),
    ativa o selo de reforço (is_blind_spot=1) e agenda retorno obrigatório no 1º degrau (+1 dia).
    """
    today = today_brt()
    now_iso = now_brt().isoformat(timespec="seconds")

    with get_conn() as conn:
        card = conn.execute(
            "SELECT * FROM card_progress WHERE card_id = ?",
            (card_id,),
        ).fetchone()
        if not card:
            raise ValueError(f"Cartão não encontrado: {card_id}")

        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        steps_days = parse_steps_list(prof["srs_steps_json"])
        first_step = max(1, steps_days[0] if steps_days else 1)
        due_iso = (today + dt.timedelta(days=first_step)).isoformat()
        new_ease = round(max(1.3, float(card["ease"]) - 0.18), 2)

        conn.execute(
            """
            UPDATE card_progress
            SET box = 1,
                reps = 0,
                ease = ?,
                interval_days = ?,
                is_blind_spot = 1,
                due_date = ?,
                last_reviewed_at = ?
            WHERE card_id = ?
            """,
            (new_ease, first_step, due_iso, now_iso, card_id),
        )

        last_log = conn.execute(
            "SELECT id FROM review_logs WHERE card_id = ? ORDER BY id DESC LIMIT 1",
            (card_id,),
        ).fetchone()
        if last_log:
            conn.execute(
                "UPDATE review_logs SET hesitated = 1 WHERE id = ?",
                (last_log["id"],),
            )

    sync_user_to_cloud()
    return {
        "card_id": card_id,
        "hesitated": True,
        "next_interval_days": first_step,
        "next_due_date": due_iso,
        "new_box": 1,
    }


def record_sprint_finish(score: int) -> Dict[str, Any]:
    with get_conn() as conn:
        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        best = max(prof["best_sprint_score"], score)
        bonus_xp = max(0, score * 4)
        new_xp = prof["xp"] + bonus_xp
        conn.execute(
            "UPDATE profile SET best_sprint_score = ?, xp = ? WHERE id = 1",
            (best, new_xp),
        )
        unlocked = _check_and_unlock_achievements(
            conn,
            streak=prof["streak_days"],
            best_combo=prof["best_combo"],
            total_headshots=prof["total_headshots"],
            best_sprint=best,
        )
    sync_user_to_cloud()
    return {
        "best_sprint_score": best,
        "bonus_xp": bonus_xp,
        "rank": compute_rank(new_xp),
        "newly_unlocked": unlocked,
    }


def _check_and_unlock_achievements(
    conn: sqlite3.Connection,
    *,
    streak: int,
    best_combo: int,
    total_headshots: int,
    best_sprint: int,
) -> List[Dict[str, Any]]:
    existing = {
        r["achievement_id"]
        for r in conn.execute("SELECT achievement_id FROM unlocked_achievements").fetchall()
    }
    total_revs = conn.execute("SELECT COUNT(*) AS c FROM review_logs").fetchone()["c"]
    rescued_total = conn.execute(
        "SELECT COALESCE(SUM(blind_spot_rescued), 0) AS c FROM card_progress"
    ).fetchone()["c"]

    unseen_ricd = conn.execute(
        """
        SELECT COUNT(*) AS c FROM cards c
        JOIN card_progress p ON p.card_id = c.id
        WHERE c.subject = 'ricd' AND p.total_reviews = 0
        """
    ).fetchone()["c"]
    total_ricd = conn.execute("SELECT COUNT(*) AS c FROM cards WHERE subject = 'ricd'").fetchone()["c"]

    unseen_fala = conn.execute(
        """
        SELECT COUNT(*) AS c FROM cards c
        JOIN card_progress p ON p.card_id = c.id
        WHERE c.subject = 'fala_ia' AND p.total_reviews = 0
        """
    ).fetchone()["c"]
    total_fala = conn.execute("SELECT COUNT(*) AS c FROM cards WHERE subject = 'fala_ia'").fetchone()["c"]

    unseen_lic = conn.execute(
        """
        SELECT COUNT(*) AS c FROM cards c
        JOIN card_progress p ON p.card_id = c.id
        WHERE c.subject = 'licitacoes' AND p.total_reviews = 0
        """
    ).fetchone()["c"]
    total_lic = conn.execute("SELECT COUNT(*) AS c FROM cards WHERE subject = 'licitacoes'").fetchone()["c"]

    conditions = {
        "first_shot": total_revs >= 1,
        "combo_10": best_combo >= 10,
        "combo_20": best_combo >= 20,
        "headshot_10": total_headshots >= 10,
        "sprint_12": best_sprint >= 12,
        "blind_rescue_5": rescued_total >= 5,
        "streak_3": streak >= 3,
        "streak_7": streak >= 7,
        "streak_14": streak >= 14,
        "cover_ricd_100": total_ricd > 0 and unseen_ricd == 0,
        "cover_fala_100": total_fala > 0 and unseen_fala == 0,
        "cover_licitacoes_100": total_lic > 0 and unseen_lic == 0,
    }

    now_iso = now_brt().isoformat(timespec="seconds")
    newly: List[Dict[str, Any]] = []
    catalog_map = {a["id"]: a for a in ACHIEVEMENTS_CATALOG}

    for aid, ok in conditions.items():
        if ok and aid not in existing:
            conn.execute(
                "INSERT OR IGNORE INTO unlocked_achievements (achievement_id, unlocked_at) VALUES (?, ?)",
                (aid, now_iso),
            )
            newly.append(catalog_map[aid])
    return newly


def get_dashboard_stats() -> Dict[str, Any]:
    today = today_brt()
    t_str = today.isoformat()

    with get_conn() as conn:
        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
        exam_date = parse_date(prof["exam_date"])
        days_remaining = (exam_date - today).days
        steps_days = parse_steps_list(prof["srs_steps_json"])

        subjects_data: Dict[str, Any] = {}
        for subj, label, short_label in [
            ("ricd", "Regimento Interno da Câmara dos Deputados", "Regimento Interno"),
            ("fala_ia", "Reconhecimento de Fala, Transcrição e IA", "Fala, Transcrição & IA"),
            ("licitacoes", "Licitação e Contratos (Lei nº 14.133/2021)", "Licitação e Contratos"),
        ]:
            agg = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_cards,
                    SUM(CASE WHEN p.total_reviews > 0 THEN 1 ELSE 0 END) AS seen_cards,
                    SUM(CASE WHEN p.box >= 3 THEN 1 ELSE 0 END) AS mature_cards,
                    SUM(CASE WHEN p.box >= 4 THEN 1 ELSE 0 END) AS mastered_cards,
                    SUM(CASE WHEN p.total_reviews > 0 AND p.due_date <= ? THEN 1 ELSE 0 END) AS due_today,
                    SUM(CASE WHEN p.total_reviews = 0 THEN 1 ELSE 0 END) AS unseen_cards,
                    SUM(CASE WHEN p.is_blind_spot = 1 OR p.lapses > 0 THEN 1 ELSE 0 END) AS blind_spots,
                    COALESCE(SUM(p.total_reviews), 0) AS sum_reviews,
                    COALESCE(SUM(p.total_correct), 0) AS sum_correct
                FROM cards c
                JOIN card_progress p ON p.card_id = c.id
                WHERE c.subject = ?
                """,
                (t_str, subj),
            ).fetchone()

            today_logs = conn.execute(
                """
                SELECT COUNT(*) AS cnt,
                       COALESCE(SUM(correct), 0) AS hits,
                       COALESCE(SUM(xp_earned), 0) AS xp
                FROM review_logs
                WHERE subject = ? AND reviewed_date = ?
                """,
                (subj, t_str),
            ).fetchone()

            # Plano diário pré-montado p/ exibir resumo limpo na aba "01 Hoje"
            daily_plan = build_daily_neuro_plan(
                conn,
                subject=subj,
                prof=prof,
                today=today,
            )

            modules_rows = conn.execute(
                """
                SELECT
                    c.module,
                    COUNT(*) AS total,
                    SUM(CASE WHEN p.total_reviews > 0 THEN 1 ELSE 0 END) AS seen,
                    SUM(CASE WHEN p.box >= 3 THEN 1 ELSE 0 END) AS mature,
                    SUM(CASE WHEN p.total_reviews > 0 AND p.due_date <= ? THEN 1 ELSE 0 END) AS due,
                    SUM(CASE WHEN p.is_blind_spot = 1 THEN 1 ELSE 0 END) AS blind,
                    COALESCE(SUM(p.total_reviews), 0) AS revs,
                    COALESCE(SUM(p.total_correct), 0) AS hits
                FROM cards c
                JOIN card_progress p ON p.card_id = c.id
                WHERE c.subject = ?
                GROUP BY c.module
                ORDER BY c.module ASC
                """,
                (t_str, subj),
            ).fetchall()

            categories_rows = conn.execute(
                """
                SELECT c.category, COUNT(*) AS total,
                       SUM(CASE WHEN p.total_reviews > 0 THEN 1 ELSE 0 END) AS seen
                FROM cards c
                JOIN card_progress p ON p.card_id = c.id
                WHERE c.subject = ?
                GROUP BY c.category
                ORDER BY total DESC
                """,
                (subj,),
            ).fetchall()

            forecast = []
            for d_offset in range(0, 7):
                d_iso = (today + dt.timedelta(days=d_offset)).isoformat()
                if d_offset == 0:
                    cnt = agg["due_today"] or 0
                else:
                    cnt = conn.execute(
                        """
                        SELECT COUNT(*) AS c FROM cards c
                        JOIN card_progress p ON p.card_id = c.id
                        WHERE c.subject = ? AND p.total_reviews > 0 AND p.due_date = ?
                        """,
                        (subj, d_iso),
                    ).fetchone()["c"]
                forecast.append({"date": d_iso, "due": cnt})

            total_cards = agg["total_cards"] or 0
            seen_cards = agg["seen_cards"] or 0
            mature_cards = agg["mature_cards"] or 0
            unseen_cards = agg["unseen_cards"] or 0
            due_today = agg["due_today"] or 0

            acc_pct = round((agg["sum_correct"] / agg["sum_reviews"]) * 100, 1) if agg["sum_reviews"] else 0.0
            coverage_pct = round((seen_cards / total_cards) * 100, 1) if total_cards else 0.0
            retention_pct = round((mature_cards / total_cards) * 100, 1) if total_cards else 0.0

            subjects_data[subj] = {
                "subject": subj,
                "label": label,
                "short_label": short_label,
                "total_cards": total_cards,
                "seen_cards": seen_cards,
                "unseen_cards": unseen_cards,
                "mature_cards": mature_cards,
                "mastered_cards": agg["mastered_cards"] or 0,
                "due_today": due_today,
                "recommended_today": daily_plan["breakdown"]["total"],
                "daily_plan": daily_plan["breakdown"],
                "blind_spots": agg["blind_spots"] or 0,
                "total_reviews": agg["sum_reviews"] or 0,
                "accuracy_pct": acc_pct,
                "coverage_pct": coverage_pct,
                "retention_pct": retention_pct,
                "reviewed_today": today_logs["cnt"] or 0,
                "hits_today": today_logs["hits"] or 0,
                "xp_today": today_logs["xp"] or 0,
                "forecast_7d": forecast,
                "categories": [dict(r) for r in categories_rows],
                "modules": [
                    {
                        "module": m["module"],
                        "total": m["total"],
                        "seen": m["seen"] or 0,
                        "mature": m["mature"] or 0,
                        "due": m["due"] or 0,
                        "blind": m["blind"] or 0,
                        "accuracy_pct": round((m["hits"] / m["revs"]) * 100, 1) if m["revs"] else 0.0,
                        "mastery_pct": round(((m["mature"] or 0) / m["total"]) * 100, 1) if m["total"] else 0.0,
                    }
                    for m in modules_rows
                ],
            }

        unlocked_map = {
            r["achievement_id"]: r["unlocked_at"]
            for r in conn.execute("SELECT * FROM unlocked_achievements").fetchall()
        }
        achievements = [
            {
                **a,
                "unlocked": a["id"] in unlocked_map,
                "unlocked_at": unlocked_map.get(a["id"]),
            }
            for a in ACHIEVEMENTS_CATALOG
        ]

        active_uid = get_active_user_id()
        users_summary = []
        for uid, umeta in USERS_CATALOG.items():
            users_summary.append(
                {
                    **umeta,
                    "active": uid == active_uid,
                }
            )

        return {
            "cloud_mode": IS_VERCEL,
            "active_user": USERS_CATALOG[active_uid],
            "users": users_summary,
            "needs_user_selection": not has_chosen_user_on_machine(),
            "today": t_str,
            "exam_date": prof["exam_date"],
            "days_remaining": days_remaining,
            "rank": compute_rank(prof["xp"]),
            "streak_days": prof["streak_days"],
            "best_streak": prof["best_streak"],
            "recess_shields": prof["recess_shields"],
            "best_combo": prof["best_combo"],
            "total_headshots": prof["total_headshots"],
            "best_sprint_score": prof["best_sprint_score"],
            "daily_goal_per_subject": prof["daily_goal_per_subject"],
            "alert_times": json.loads(prof["alert_times_json"]),
            "alerts_enabled": bool(prof["alerts_enabled"]),
            "srs_config": {
                "preset": prof["srs_preset"],
                "steps_days": steps_days,
                "new_cards_per_day": prof["new_cards_per_day"],
                "daily_limit": prof["daily_goal_per_subject"],
                "interleave_topics": bool(prof["interleave_topics"]),
                "requeue_errors": bool(prof["requeue_errors"]),
                "compress_to_exam": bool(prof["compress_to_exam"]),
                "presets_catalog": SRS_PRESETS,
            },
            "ui_config": {
                "palette": prof["ui_palette"],
                "theme": prof["ui_theme"],
                "effects": prof["ui_effects"],
                "sound_fx": bool(prof["sound_fx"]),
            },
            "subjects": subjects_data,
            "achievements": achievements,
        }


def update_settings(payload: Dict[str, Any]) -> Dict[str, Any]:
    with get_conn() as conn:
        prof = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()

        preset_id = str(payload.get("srs_preset", prof["srs_preset"])).strip()
        if preset_id in SRS_PRESETS and payload.get("apply_preset_defaults"):
            p_cfg = SRS_PRESETS[preset_id]
            steps = p_cfg["steps"]
            new_per_day = p_cfg["new_per_day"]
            daily_goal = p_cfg["daily_limit"]
            interleave = 1 if p_cfg["interleave"] else 0
            requeue = 1 if p_cfg["requeue_errors"] else 0
            compress = 1 if p_cfg["compress_to_exam"] else 0
        else:
            steps = (
                parse_steps_list(payload["srs_steps"])
                if "srs_steps" in payload
                else parse_steps_list(prof["srs_steps_json"])
            )
            new_per_day = int(payload.get("new_cards_per_day", prof["new_cards_per_day"]))
            daily_goal = int(payload.get("daily_goal_per_subject", prof["daily_goal_per_subject"]))
            interleave = (
                (1 if payload["interleave_topics"] else 0)
                if "interleave_topics" in payload
                else prof["interleave_topics"]
            )
            requeue = (
                (1 if payload["requeue_errors"] else 0)
                if "requeue_errors" in payload
                else prof["requeue_errors"]
            )
            compress = (
                (1 if payload["compress_to_exam"] else 0)
                if "compress_to_exam" in payload
                else prof["compress_to_exam"]
            )

        new_exam = str(payload.get("exam_date") or prof["exam_date"])
        new_times = (
            json.dumps(payload["alert_times"])
            if "alert_times" in payload and payload["alert_times"] is not None
            else prof["alert_times_json"]
        )
        new_enabled = (
            (1 if payload["alerts_enabled"] else 0)
            if "alerts_enabled" in payload
            else prof["alerts_enabled"]
        )

        ui_palette = str(payload.get("ui_palette") or prof["ui_palette"])
        ui_theme = str(payload.get("ui_theme") or prof["ui_theme"])
        ui_effects = str(payload.get("ui_effects") or prof["ui_effects"])
        sound_fx = (
            (1 if payload["sound_fx"] else 0)
            if "sound_fx" in payload
            else prof["sound_fx"]
        )

        conn.execute(
            """
            UPDATE profile
            SET exam_date = ?,
                daily_goal_per_subject = ?,
                alert_times_json = ?,
                alerts_enabled = ?,
                srs_preset = ?,
                srs_steps_json = ?,
                new_cards_per_day = ?,
                interleave_topics = ?,
                requeue_errors = ?,
                compress_to_exam = ?,
                ui_palette = ?,
                ui_theme = ?,
                ui_effects = ?,
                sound_fx = ?
            WHERE id = 1
            """,
            (
                new_exam,
                max(5, min(150, daily_goal)),
                new_times,
                new_enabled,
                preset_id,
                json.dumps(steps),
                max(1, min(100, new_per_day)),
                interleave,
                requeue,
                compress,
                ui_palette,
                ui_theme,
                ui_effects,
                sound_fx,
            ),
        )
    sync_user_to_cloud()
    return get_dashboard_stats()
