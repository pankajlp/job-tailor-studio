from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from .config import DB


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS projects (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      resume_name TEXT NOT NULL,
      resume_path TEXT NOT NULL,
      resume_text TEXT NOT NULL,
      job_title TEXT DEFAULT '', company TEXT DEFAULT '',
      jd_url TEXT DEFAULT '', jd_text TEXT DEFAULT '',
      match_score INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now')),
      updated_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS artifacts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
      kind TEXT NOT NULL, path TEXT NOT NULL,
      created_at TEXT DEFAULT (datetime('now'))
    );
    """)
    con.commit()
    return con


@contextmanager
def db():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def create_project(resume_name: str, resume_path: str, resume_text: str) -> int:
    with db() as con:
        cur = con.execute("INSERT INTO projects(resume_name,resume_path,resume_text) VALUES(?,?,?)",
                          (resume_name, resume_path, resume_text))
        return cur.lastrowid


def get_project(project_id: int):
    with db() as con:
        return con.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()


def update_project(project_id: int, **fields) -> bool:
    allowed = {"job_title", "company", "jd_url", "jd_text", "match_score"}
    clean = {k: v for k, v in fields.items() if k in allowed}
    if not clean:
        return False
    assignments = ",".join(f"{k}=?" for k in clean)
    with db() as con:
        cur = con.execute(f"UPDATE projects SET {assignments},updated_at=datetime('now') WHERE id=?",
                          (*clean.values(), project_id))
        return cur.rowcount == 1


def add_artifact(project_id: int, kind: str, path: str):
    with db() as con:
        con.execute("INSERT INTO artifacts(project_id,kind,path) VALUES(?,?,?)", (project_id, kind, path))


def recent_projects(limit: int = 10):
    with db() as con:
        return con.execute("SELECT id,resume_name,job_title,company,match_score,updated_at FROM projects ORDER BY updated_at DESC LIMIT ?", (limit,)).fetchall()
