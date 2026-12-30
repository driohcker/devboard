#!/usr/bin/env python3
"""DevBoard: a small, local-only requirement management tool.

The backend uses only the Python standard library and SQLite. It serves the
built Vue application and a JSON API on 127.0.0.1.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import ctypes
import getpass
import hashlib
import json
import mimetypes
import os
import re
import sqlite3
import sys
import threading
import traceback
import urllib.error
import urllib.request
import webbrowser
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse


APP_NAME = "DevBoard"
APP_VERSION = "1.3.0"

IS_FROZEN = bool(getattr(sys, "frozen", False))
SOURCE_ROOT = Path(__file__).resolve().parent.parent
BUNDLE_DIR = (
    Path(getattr(sys, "_MEIPASS", SOURCE_ROOT)).resolve()
    if IS_FROZEN
    else SOURCE_ROOT
)
# When frozen, ROOT_DIR points at the executable so that local, relative
# overrides behave predictably. Frontend resources are read from BUNDLE_DIR.
ROOT_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else SOURCE_ROOT


def default_data_dir() -> Path:
    """Data location for both source runs and the packaged Windows build."""
    override = os.environ.get("DEVBOARD_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if not IS_FROZEN:
        return ROOT_DIR / "data"
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_NAME
    return Path.home() / ".local" / "share" / APP_NAME.lower()


DATA_DIR = default_data_dir()
DEFAULT_DB = DATA_DIR / "devboard.db"
DIST_DIR = BUNDLE_DIR / "frontend" / "dist"


def ensure_stdio() -> None:
    """pythonw.exe has no console; keep startup logs in a local file instead."""
    if sys.stdout is None or sys.stderr is None:
        try:
            log_path = DATA_DIR / "server.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            stream = open(log_path, "a", encoding="utf-8", buffering=1)
        except OSError:
            stream = open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream
    # Redirected stdout can inherit a narrow ANSI code page (for example
    # cp1252 on Windows CI). Startup messages contain Chinese, so keep logs
    # readable and never let a printing error abort the server.
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
            except (AttributeError, OSError, ValueError):
                pass

STATUS_LABELS = {
    "inbox": "待评估",
    "planned": "待处理",
    "doing": "进行中",
    "review": "待验证",
    "done": "已完成",
    "paused": "已搁置",
    "merged": "已合并",
}
EDITABLE_STATUSES = ("inbox", "planned", "doing", "review", "paused")
PRIORITY_LABELS = {"P0": "紧急", "P1": "高", "P2": "中", "P3": "低"}
TYPE_LABELS = {
    "feature": "功能",
    "bug": "缺陷",
    "improvement": "优化",
    "research": "调研",
    "testing": "测试",
    "deployment": "部署",
    "security": "安全",
    "docs": "文档",
    "other": "其他",
}

MAX_SYSTEM_NAME = 60
MAX_TITLE = 200
MAX_DESCRIPTION = 20000
MAX_COMPLETION_NOTE = 50000
MAX_MILESTONE_TITLE = 200
MAX_MILESTONE_CONTENT = 50000
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_BODY_BYTES = 12_000_000
IMAGE_MIME_EXTENSIONS = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/gif": "gif",
    "image/webp": "webp",
}
PROJECT_META_TIMEOUT_SECONDS = 7
PROJECT_META_REFRESH_SECONDS = 600


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def text_value(value, field: str, max_length: int, required: bool = False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(400, f"{field}必须是文本")
    value = value.strip()
    if required and not value:
        raise ApiError(400, f"{field}不能为空")
    if len(value) > max_length:
        raise ApiError(400, f"{field}不能超过 {max_length} 个字符")
    return value


def validate_choice(value, allowed, fallback: str, field: str) -> str:
    if value is None or value == "":
        value = fallback
    if value not in allowed:
        raise ApiError(400, f"无效的{field}")
    return value


SCHEMA = """
CREATE TABLE IF NOT EXISTS systems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    project_url TEXT NOT NULL DEFAULT '',
    project_meta TEXT NOT NULL DEFAULT '{}',
    project_meta_checked_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS requirements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    type TEXT NOT NULL DEFAULT 'feature',
    priority TEXT NOT NULL DEFAULT 'P2',
    status TEXT NOT NULL DEFAULT 'inbox',
    merged_into_id INTEGER REFERENCES requirements(id) ON DELETE SET NULL,
    pre_merge_status TEXT,
    pre_complete_status TEXT,
    completed_at TEXT,
    completion_note TEXT NOT NULL DEFAULT '',
    completed_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
    requirement_id INTEGER NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS history_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS milestones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requirement_id INTEGER NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requirement_id INTEGER REFERENCES requirements(id) ON DELETE CASCADE,
    filename TEXT NOT NULL DEFAULT '',
    mime_type TEXT NOT NULL,
    byte_size INTEGER NOT NULL,
    data BLOB NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_requirements_system ON requirements(system_id);
CREATE INDEX IF NOT EXISTS idx_requirements_merged_into ON requirements(merged_into_id);
CREATE INDEX IF NOT EXISTS idx_requirements_status ON requirements(status);
CREATE INDEX IF NOT EXISTS idx_activities_requirement ON activities(requirement_id);
CREATE INDEX IF NOT EXISTS idx_history_system_time ON history_events(system_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_milestones_requirement ON milestones(requirement_id, created_at ASC, id ASC);
CREATE INDEX IF NOT EXISTS idx_images_requirement ON images(requirement_id);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ensure_schema_columns(conn) -> None:
    """Apply additive column upgrades to databases created by older versions."""
    columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(systems)").fetchall()
    }
    additions = (
        ("project_url", "TEXT NOT NULL DEFAULT ''"),
        ("project_meta", "TEXT NOT NULL DEFAULT '{}'"),
        ("project_meta_checked_at", "TEXT"),
    )
    for name, definition in additions:
        if name not in columns:
            conn.execute(f"ALTER TABLE systems ADD COLUMN {name} {definition}")

    requirement_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(requirements)").fetchall()
    }
    requirement_additions = (
        ("pre_complete_status", "TEXT"),
        ("completed_at", "TEXT"),
        ("completion_note", "TEXT NOT NULL DEFAULT ''"),
        ("completed_by", "TEXT NOT NULL DEFAULT ''"),
    )
    for name, definition in requirement_additions:
        if name not in requirement_columns:
            conn.execute(f"ALTER TABLE requirements ADD COLUMN {name} {definition}")


def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        ensure_schema_columns(conn)
        conn.execute(
            "UPDATE requirements SET completed_at = updated_at "
            "WHERE status = 'done' AND completed_at IS NULL"
        )
        backfill_history(conn)
        conn.commit()
    finally:
        conn.close()


def add_activity(conn, system_id: int, requirement_id: int, action: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO activities(system_id, requirement_id, action, detail, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (system_id, requirement_id, action, detail, now_iso()),
    )


def operator_name() -> str:
    """Identify the local operator; this is a single-machine, login-free tool."""
    value = os.environ.get("DEVBOARD_ACTOR") or getpass.getuser() or "本机用户"
    return value.strip()[:80] or "本机用户"


def add_history(
    conn,
    system_id: int,
    event_type: str,
    description: str = "",
    payload=None,
    actor=None,
    created_at=None,
) -> None:
    conn.execute(
        "INSERT INTO history_events(system_id, event_type, actor, description, payload, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            system_id,
            event_type,
            actor or operator_name(),
            description,
            json.dumps(payload or {}, ensure_ascii=False),
            created_at or now_iso(),
        ),
    )


def _requirement_title(conn, requirement_id: int) -> str:
    row = conn.execute(
        "SELECT title FROM requirements WHERE id = ?", (requirement_id,)
    ).fetchone()
    return row["title"] if row else f"需求 #{requirement_id}"


def list_history(conn, system_id: int):
    require_system(conn, system_id)
    existing_ids = {
        row["id"]
        for row in conn.execute(
            "SELECT id FROM requirements WHERE system_id = ?", (system_id,)
        ).fetchall()
    }
    rows = conn.execute(
        "SELECT id, event_type, actor, description, payload, created_at "
        "FROM history_events WHERE system_id = ? ORDER BY created_at DESC, id DESC",
        (system_id,),
    ).fetchall()

    events = []
    for row in rows:
        try:
            payload = json.loads(row["payload"] or "{}")
        except (TypeError, ValueError):
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        participants = []

        def add_participant(item, role):
            if not isinstance(item, dict) or item.get("id") is None:
                return
            try:
                req_id = int(item["id"])
            except (TypeError, ValueError):
                return
            participants.append(
                {
                    "id": req_id,
                    "title": item.get("title") or f"需求 #{req_id}",
                    "role": role,
                    "exists": req_id in existing_ids,
                }
            )

        event_type = row["event_type"]
        if event_type in (
            "created",
            "updated",
            "deleted",
            "completed",
            "reopened",
            "milestone",
        ):
            add_participant(payload.get("requirement"), "subject")
        elif event_type == "merged":
            add_participant(payload.get("target"), "target")
            sources = payload.get("sources")
            if isinstance(sources, list):
                for source in sources:
                    add_participant(source, "source")
        elif event_type == "unmerged":
            add_participant(payload.get("requirement"), "subject")
            add_participant(payload.get("former_target"), "former_target")

        digest_source = (
            f"{row['id']}|{row['created_at']}|{event_type}|{row['description']}|{row['payload']}"
        )
        events.append(
            {
                "id": row["id"],
                "type": event_type,
                "hash": hashlib.sha1(digest_source.encode("utf-8")).hexdigest()[:7],
                "actor": row["actor"],
                "description": row["description"],
                "created_at": row["created_at"],
                "participants": participants,
            }
        )
    return events


def backfill_history(conn) -> None:
    """Create timeline events from pre-history activity rows exactly once."""
    done = conn.execute(
        "SELECT 1 FROM meta WHERE key = 'history_backfill_v1'"
    ).fetchone()
    if done:
        return
    rows = conn.execute(
        "SELECT a.*, r.title AS requirement_title "
        "FROM activities a LEFT JOIN requirements r ON r.id = a.requirement_id "
        "ORDER BY a.created_at ASC, a.id ASC"
    ).fetchall()
    actor = operator_name()
    for row in rows:
        if row["action"] == "被合并":
            continue
        description = row["detail"] or ""
        req_id = row["requirement_id"]
        req = {
            "id": req_id,
            "title": row["requirement_title"] or f"需求 #{req_id}",
        }
        if row["action"] == "创建需求":
            add_history(
                conn,
                row["system_id"],
                "created",
                description,
                {"requirement": req},
                actor=actor,
                created_at=row["created_at"],
            )
        elif row["action"] == "更新需求":
            add_history(
                conn,
                row["system_id"],
                "updated",
                description,
                {"requirement": req},
                actor=actor,
                created_at=row["created_at"],
            )
        elif row["action"] == "合并需求":
            main_part = description.split("；说明：", 1)[0]
            source_ids = []
            for found in re.findall(r"#(\d+)", main_part):
                source_id = int(found)
                if source_id != req_id and source_id not in source_ids:
                    source_ids.append(source_id)
            note = ""
            if "；说明：" in description:
                note = description.split("；说明：", 1)[1].strip()
            add_history(
                conn,
                row["system_id"],
                "merged",
                "合并到主需求" + (f"；说明：{note}" if note else ""),
                {
                    "target": req,
                    "sources": [
                        {"id": source_id, "title": _requirement_title(conn, source_id)}
                        for source_id in source_ids
                    ],
                    "note": note,
                },
                actor=actor,
                created_at=row["created_at"],
            )
        elif row["action"] == "解除合并":
            if "已从本需求解除合并" in description:
                continue
            match = re.search(r"#(\d+)", description)
            former_target_id = int(match.group(1)) if match else None
            former_target = (
                {
                    "id": former_target_id,
                    "title": _requirement_title(conn, former_target_id),
                }
                if former_target_id is not None
                else None
            )
            add_history(
                conn,
                row["system_id"],
                "unmerged",
                description,
                {"requirement": req, "former_target": former_target},
                actor=actor,
                created_at=row["created_at"],
            )
    conn.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES ('history_backfill_v1', ?)",
        (now_iso(),),
    )


def _system_payload(row):
    data = dict(row)
    raw_meta = data.get("project_meta")
    try:
        meta = json.loads(raw_meta) if raw_meta else {}
    except (TypeError, ValueError):
        meta = {}
    data["project_meta"] = meta if isinstance(meta, dict) else {}
    data["project_url"] = data.get("project_url") or ""
    data["project_meta_checked_at"] = data.get("project_meta_checked_at")
    return data


def system_row(conn, system_id: int):
    row = conn.execute(
        """
        SELECT s.*,
               COUNT(r.id) AS total_count,
               COALESCE(SUM(CASE WHEN r.status NOT IN ('done', 'merged') THEN 1 ELSE 0 END), 0) AS open_count,
               COALESCE(SUM(CASE WHEN r.status = 'doing' THEN 1 ELSE 0 END), 0) AS doing_count,
               COALESCE(SUM(CASE WHEN r.status = 'done' THEN 1 ELSE 0 END), 0) AS done_count
        FROM systems s
        LEFT JOIN requirements r ON r.system_id = s.id
        WHERE s.id = ?
        GROUP BY s.id
        """,
        (system_id,),
    ).fetchone()
    return _system_payload(row) if row else None


def list_systems(conn):
    rows = conn.execute(
        """
        SELECT s.*,
               COUNT(r.id) AS total_count,
               COALESCE(SUM(CASE WHEN r.status NOT IN ('done', 'merged') THEN 1 ELSE 0 END), 0) AS open_count,
               COALESCE(SUM(CASE WHEN r.status = 'doing' THEN 1 ELSE 0 END), 0) AS doing_count,
               COALESCE(SUM(CASE WHEN r.status = 'done' THEN 1 ELSE 0 END), 0) AS done_count
        FROM systems s
        LEFT JOIN requirements r ON r.system_id = s.id
        GROUP BY s.id
        ORDER BY s.created_at ASC, s.id ASC
        """
    ).fetchall()
    return [_system_payload(row) for row in rows]


def require_system(conn, system_id: int):
    row = system_row(conn, system_id)
    if not row:
        raise ApiError(404, "系统不存在")
    return row


class ProjectMetadataError(Exception):
    pass


def normalize_project_url(value) -> str:
    raw = text_value(value, "项目地址", 600)
    if not raw:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ApiError(400, "项目地址格式不正确")
    return raw


def _repo_parts(parsed) -> tuple[str, str]:
    parts = [unquote(part) for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ProjectMetadataError("无法识别项目地址，请填写仓库主页地址")
    owner, repo = parts[0], parts[1]
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not owner or not repo:
        raise ProjectMetadataError("无法识别项目地址，请填写仓库主页地址")
    return owner, repo


def _fetch_json(url: str, headers=None):
    request_headers = {
        "User-Agent": f"{APP_NAME}/{APP_VERSION}",
        "Accept": "application/json",
    }
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, headers=request_headers)
    try:
        with urllib.request.urlopen(
            request, timeout=PROJECT_META_TIMEOUT_SECONDS
        ) as response:
            raw = response.read(3_000_000)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ProjectMetadataError("未找到公开仓库或无权访问")
        if exc.code == 401:
            raise ProjectMetadataError("访问令牌无效")
        if exc.code == 403:
            raise ProjectMetadataError("接口访问受限，请稍后再试")
        raise ProjectMetadataError(f"请求失败（HTTP {exc.code}）")
    except Exception:
        raise ProjectMetadataError("网络不可用或项目地址无法访问")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ProjectMetadataError("项目接口返回了无法识别的数据")


def fetch_project_metadata(project_url: str) -> dict:
    parsed = urlparse(project_url)
    host = (parsed.hostname or "").lower()
    fetched_at = now_iso()

    if host in ("github.com", "www.github.com"):
        owner, repo = _repo_parts(parsed)
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        token = os.environ.get("DEVBOARD_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = _fetch_json(
            f"https://api.github.com/repos/{quote(owner, safe='')}/{quote(repo, safe='')}",
            headers,
        )
        if not isinstance(data, dict):
            raise ProjectMetadataError("项目接口返回了无法识别的数据")
        return {
            "provider": "github",
            "provider_label": "GitHub",
            "full_name": data.get("full_name") or f"{owner}/{repo}",
            "description": data.get("description") or "",
            "default_branch": data.get("default_branch") or "",
            "language": data.get("language") or "",
            "stars": data.get("stargazers_count"),
            "forks": data.get("forks_count"),
            "open_issues": data.get("open_issues_count"),
            "latest_update": data.get("pushed_at") or data.get("updated_at"),
            "fetched_at": fetched_at,
        }

    if host in ("gitee.com", "www.gitee.com"):
        owner, repo = _repo_parts(parsed)
        data = _fetch_json(
            f"https://gitee.com/api/v5/repos/{quote(owner, safe='')}/{quote(repo, safe='')}"
        )
        if not isinstance(data, dict):
            raise ProjectMetadataError("项目接口返回了无法识别的数据")
        return {
            "provider": "gitee",
            "provider_label": "Gitee",
            "full_name": data.get("full_name") or f"{owner}/{repo}",
            "description": data.get("description") or "",
            "default_branch": data.get("default_branch") or "",
            "language": data.get("language") or "",
            "stars": data.get("stargazers_count"),
            "forks": data.get("forks_count"),
            "open_issues": data.get("open_issues_count"),
            "latest_update": data.get("pushed_at") or data.get("updated_at"),
            "fetched_at": fetched_at,
        }

    if host in ("gitlab.com", "www.gitlab.com"):
        full_path = unquote(parsed.path.strip("/"))
        if full_path.endswith(".git"):
            full_path = full_path[:-4]
        if not full_path or "/" not in full_path:
            raise ProjectMetadataError("无法识别项目地址，请填写仓库主页地址")
        data = _fetch_json(
            f"https://gitlab.com/api/v4/projects/{quote(full_path, safe='')}"
        )
        if not isinstance(data, dict):
            raise ProjectMetadataError("项目接口返回了无法识别的数据")
        return {
            "provider": "gitlab",
            "provider_label": "GitLab",
            "full_name": data.get("path_with_namespace") or full_path,
            "description": data.get("description") or "",
            "default_branch": data.get("default_branch") or "",
            "language": data.get("language") or "",
            "stars": data.get("star_count"),
            "forks": data.get("forks_count"),
            "open_issues": data.get("open_issues_count"),
            "latest_update": data.get("last_activity_at") or data.get("updated_at"),
            "fetched_at": fetched_at,
        }

    raise ProjectMetadataError("暂不支持自动获取此网站的项目信息")


def refresh_project_meta(conn, system_id: int, force: bool = False):
    system = require_system(conn, system_id)
    project_url = (system.get("project_url") or "").strip()
    if not project_url:
        return {"system": system, "fetched": False, "error": "未设置项目地址"}

    checked_at = system.get("project_meta_checked_at")
    if not force and checked_at:
        try:
            checked_time = datetime.fromisoformat(
                str(checked_at).replace("Z", "+00:00")
            )
            if datetime.now(timezone.utc) - checked_time < timedelta(
                seconds=PROJECT_META_REFRESH_SECONDS
            ):
                return {"system": system, "fetched": False, "error": None}
        except (TypeError, ValueError):
            pass

    meta = None
    error = None
    try:
        meta = fetch_project_metadata(project_url)
    except ProjectMetadataError as exc:
        error = str(exc)
    except Exception:
        error = "获取项目信息失败"

    checked = now_iso()
    if meta is not None:
        conn.execute(
            "UPDATE systems SET project_meta = ?, project_meta_checked_at = ? WHERE id = ?",
            (json.dumps(meta, ensure_ascii=False), checked, system_id),
        )
    else:
        conn.execute(
            "UPDATE systems SET project_meta_checked_at = ? WHERE id = ?",
            (checked, system_id),
        )
    conn.commit()
    return {
        "system": require_system(conn, system_id),
        "fetched": meta is not None,
        "error": error,
    }


def requirement_query(where_sql: str):
    return f"""
        SELECT r.*,
               (SELECT COUNT(*) FROM requirements c WHERE c.merged_into_id = r.id) AS merged_source_count,
               (SELECT COUNT(*) FROM milestones m WHERE m.requirement_id = r.id) AS milestone_count,
               t.title AS merged_into_title,
               t.status AS merged_into_status
        FROM requirements r
        LEFT JOIN requirements t ON t.id = r.merged_into_id
        {where_sql}
    """


def requirement_row(conn, requirement_id: int):
    row = conn.execute(
        requirement_query("WHERE r.id = ?"), (requirement_id,)
    ).fetchone()
    return dict(row) if row else None


def require_requirement(conn, requirement_id: int):
    row = requirement_row(conn, requirement_id)
    if not row:
        raise ApiError(404, "需求不存在")
    return row


def requirement_detail(conn, requirement_id: int):
    row = require_requirement(conn, requirement_id)
    sources = conn.execute(
        requirement_query("WHERE r.merged_into_id = ? ORDER BY r.id ASC"),
        (requirement_id,),
    ).fetchall()
    activities = conn.execute(
        "SELECT id, action, detail, created_at FROM activities "
        "WHERE requirement_id = ? ORDER BY created_at DESC, id DESC",
        (requirement_id,),
    ).fetchall()
    milestones = conn.execute(
        "SELECT id, requirement_id, title, content, actor, created_at, updated_at "
        "FROM milestones WHERE requirement_id = ? ORDER BY created_at ASC, id ASC",
        (requirement_id,),
    ).fetchall()
    row["merged_sources"] = [dict(source) for source in sources]
    row["activities"] = [dict(activity) for activity in activities]
    row["milestones"] = [dict(milestone) for milestone in milestones]
    return row


def plain_markdown_preview(value, limit: int = 140) -> str:
    """A short, safe one-line summary for history and list previews."""
    text = str(value or "")
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+", "", text, flags=re.M)
    text = re.sub(r"[`*_~]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit].rstrip() + "…"
    return text


def claim_images(conn, requirement_id: int, *texts) -> None:
    """Attach images uploaded in a draft form to the requirement that uses them."""
    image_ids = set()
    for text in texts:
        for match in re.findall(r"/api/images/(\d+)", str(text or "")):
            image_ids.add(int(match))
    for image_id in image_ids:
        conn.execute(
            "UPDATE images SET requirement_id = ? "
            "WHERE id = ? AND requirement_id IS NULL",
            (requirement_id, image_id),
        )


def list_requirements(conn, system_id: int):
    require_system(conn, system_id)
    rows = conn.execute(
        requirement_query(
            "WHERE r.system_id = ? ORDER BY "
            "CASE r.status WHEN 'doing' THEN 0 WHEN 'inbox' THEN 1 WHEN 'planned' THEN 2 "
            "WHEN 'review' THEN 3 WHEN 'done' THEN 4 WHEN 'paused' THEN 5 ELSE 6 END, "
            "r.updated_at DESC, r.id DESC"
        ),
        (system_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def create_system(conn, data):
    name = text_value(data.get("name"), "系统名称", MAX_SYSTEM_NAME, required=True)
    description = text_value(data.get("description"), "系统描述", 2000)
    project_url = normalize_project_url(data.get("project_url", ""))
    timestamp = now_iso()
    try:
        cursor = conn.execute(
            "INSERT INTO systems(name, description, project_url, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, description, project_url, timestamp, timestamp),
        )
    except sqlite3.IntegrityError:
        raise ApiError(409, "已存在同名系统")
    conn.commit()
    return require_system(conn, cursor.lastrowid)


def update_system(conn, system_id: int, data):
    current = require_system(conn, system_id)
    name = text_value(data.get("name", current["name"]), "系统名称", MAX_SYSTEM_NAME, required=True)
    description = text_value(
        data.get("description", current["description"]), "系统描述", 2000
    )
    project_url = normalize_project_url(
        data.get("project_url", current.get("project_url", ""))
    )
    project_changed = project_url != (current.get("project_url") or "")
    timestamp = now_iso()
    try:
        if project_changed:
            conn.execute(
                "UPDATE systems SET name = ?, description = ?, project_url = ?, "
                "project_meta = '{}', project_meta_checked_at = NULL, updated_at = ? WHERE id = ?",
                (name, description, project_url, timestamp, system_id),
            )
        else:
            conn.execute(
                "UPDATE systems SET name = ?, description = ?, updated_at = ? WHERE id = ?",
                (name, description, timestamp, system_id),
            )
    except sqlite3.IntegrityError:
        raise ApiError(409, "已存在同名系统")
    conn.commit()
    return require_system(conn, system_id)


def delete_system(conn, system_id: int):
    require_system(conn, system_id)
    conn.execute("DELETE FROM systems WHERE id = ?", (system_id,))
    conn.commit()
    return {"ok": True}


def create_requirement(conn, data):
    try:
        system_id = int(data.get("system_id"))
    except (TypeError, ValueError):
        raise ApiError(400, "缺少有效的系统")
    require_system(conn, system_id)
    title = text_value(data.get("title"), "需求标题", MAX_TITLE, required=True)
    description = text_value(data.get("description"), "需求描述", MAX_DESCRIPTION)
    req_type = validate_choice(data.get("type"), set(TYPE_LABELS), "feature", "需求类型")
    priority = validate_choice(data.get("priority"), set(PRIORITY_LABELS), "P2", "优先级")
    status = validate_choice(data.get("status"), set(EDITABLE_STATUSES), "inbox", "状态")
    timestamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO requirements(system_id, title, description, type, priority, status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (system_id, title, description, req_type, priority, status, timestamp, timestamp),
    )
    requirement_id = cursor.lastrowid
    claim_images(conn, requirement_id, description)
    add_activity(
        conn,
        system_id,
        requirement_id,
        "创建需求",
        f"{TYPE_LABELS[req_type]} · {PRIORITY_LABELS[priority]} · {STATUS_LABELS[status]}",
    )
    add_history(
        conn,
        system_id,
        "created",
        f"{TYPE_LABELS[req_type]} · {PRIORITY_LABELS[priority]} · {STATUS_LABELS[status]}",
        {"requirement": {"id": requirement_id, "title": title}},
    )
    conn.commit()
    return requirement_detail(conn, requirement_id)


def update_requirement(conn, requirement_id: int, data):
    current = require_requirement(conn, requirement_id)
    if current["merged_into_id"] is not None:
        raise ApiError(409, "该需求已合并，请先解除合并后再修改")
    if current["status"] == "done":
        raise ApiError(409, "该需求已完成，请先重新打开后再修改")

    updates = {}
    changes = []
    if "title" in data:
        title = text_value(data["title"], "需求标题", MAX_TITLE, required=True)
        if title != current["title"]:
            updates["title"] = title
            changes.append("修改标题")
    if "description" in data:
        description = text_value(data["description"], "需求描述", MAX_DESCRIPTION)
        if description != current["description"]:
            updates["description"] = description
            changes.append("修改描述")
    if "type" in data:
        req_type = validate_choice(data["type"], set(TYPE_LABELS), current["type"], "需求类型")
        if req_type != current["type"]:
            updates["type"] = req_type
            changes.append(f"类型：{TYPE_LABELS[current['type']]} → {TYPE_LABELS[req_type]}")
    if "priority" in data:
        priority = validate_choice(data["priority"], set(PRIORITY_LABELS), current["priority"], "重要级")
        if priority != current["priority"]:
            updates["priority"] = priority
            changes.append(
                f"重要级：{PRIORITY_LABELS[current['priority']]} → {PRIORITY_LABELS[priority]}"
            )
    if "status" in data:
        if data["status"] == "done":
            raise ApiError(400, "完成需求请使用“完成需求”操作")
        status = validate_choice(data["status"], set(EDITABLE_STATUSES), current["status"], "状态")
        if status == "merged":
            raise ApiError(400, "已合并状态只能通过合并/解除合并操作变更")
        if status != current["status"]:
            updates["status"] = status
            changes.append(f"状态：{STATUS_LABELS[current['status']]} → {STATUS_LABELS[status]}")
    if data.get("system_id") is not None:
        try:
            target_system_id = int(data["system_id"])
        except (TypeError, ValueError):
            raise ApiError(400, "缺少有效的系统")
        if target_system_id != current["system_id"]:
            raise ApiError(400, "暂不支持直接移动需求到其他系统，请在目标系统重新创建")

    if not updates:
        return requirement_detail(conn, requirement_id)

    timestamp = now_iso()
    updates["updated_at"] = timestamp
    assignments = ", ".join(f"{column} = ?" for column in updates)
    values = list(updates.values()) + [requirement_id]
    conn.execute(f"UPDATE requirements SET {assignments} WHERE id = ?", values)
    if "description" in updates:
        claim_images(conn, requirement_id, updates["description"])
    add_activity(conn, current["system_id"], requirement_id, "更新需求", "；".join(changes))
    add_history(
        conn,
        current["system_id"],
        "updated",
        "；".join(changes),
        {
            "requirement": {
                "id": requirement_id,
                "title": updates.get("title", current["title"]),
            }
        },
    )
    conn.commit()
    return requirement_detail(conn, requirement_id)


def complete_requirement(conn, requirement_id: int, data):
    current = require_requirement(conn, requirement_id)
    if current["merged_into_id"] is not None:
        raise ApiError(409, "已合并的需求不能直接完成，请先解除合并")
    if current["status"] == "done":
        raise ApiError(409, "该需求已经完成")
    note = text_value(
        data.get("note"), "完成情况", MAX_COMPLETION_NOTE, required=True
    )
    previous = (
        current["status"] if current["status"] in EDITABLE_STATUSES else "planned"
    )
    timestamp = now_iso()
    completed_by = operator_name()
    conn.execute(
        "UPDATE requirements SET status = 'done', pre_complete_status = ?, "
        "completed_at = ?, completion_note = ?, completed_by = ?, updated_at = ? "
        "WHERE id = ?",
        (previous, timestamp, note, completed_by, timestamp, requirement_id),
    )
    claim_images(conn, requirement_id, note)
    preview = plain_markdown_preview(note)
    add_activity(
        conn,
        current["system_id"],
        requirement_id,
        "完成需求",
        preview or "完成情况已记录",
    )
    add_history(
        conn,
        current["system_id"],
        "completed",
        f"完成需求：{preview}" if preview else "完成需求",
        {
            "requirement": {"id": requirement_id, "title": current["title"]},
            "completed_by": completed_by,
            "note": note,
        },
        actor=completed_by,
    )
    conn.commit()
    return requirement_detail(conn, requirement_id)


def reopen_requirement(conn, requirement_id: int):
    current = require_requirement(conn, requirement_id)
    if current["status"] != "done":
        raise ApiError(400, "该需求尚未完成")
    restore_status = current["pre_complete_status"]
    if restore_status not in EDITABLE_STATUSES:
        restore_status = "planned"
    timestamp = now_iso()
    conn.execute(
        "UPDATE requirements SET status = ?, pre_complete_status = NULL, "
        "completed_at = NULL, completion_note = '', completed_by = '', updated_at = ? "
        "WHERE id = ?",
        (restore_status, timestamp, requirement_id),
    )
    add_activity(
        conn,
        current["system_id"],
        requirement_id,
        "重新打开需求",
        f"状态恢复为 {STATUS_LABELS[restore_status]}",
    )
    add_history(
        conn,
        current["system_id"],
        "reopened",
        f"重新打开需求，状态恢复为 {STATUS_LABELS[restore_status]}",
        {"requirement": {"id": requirement_id, "title": current["title"]}},
    )
    conn.commit()
    return requirement_detail(conn, requirement_id)


def _require_milestone(conn, milestone_id: int):
    row = conn.execute(
        "SELECT * FROM milestones WHERE id = ?", (milestone_id,)
    ).fetchone()
    if not row:
        raise ApiError(404, "下一步记录不存在")
    return row


def _ensure_milestones_writable(requirement) -> None:
    if requirement["merged_into_id"] is not None:
        raise ApiError(409, "已合并的需求不能编辑下一步记录，请先解除合并")
    if requirement["status"] == "done":
        raise ApiError(409, "需求已完成，请先重新打开后再记录下一步")
    if requirement["status"] not in EDITABLE_STATUSES:
        raise ApiError(409, "当前状态不能编辑下一步记录")


def _milestone_step(conn, requirement_id: int, milestone_id: int) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS step FROM milestones "
        "WHERE requirement_id = ? AND id <= ?",
        (requirement_id, milestone_id),
    ).fetchone()
    return int(row["step"] or 0)


def add_milestone(conn, requirement_id: int, data):
    current = require_requirement(conn, requirement_id)
    _ensure_milestones_writable(current)
    title = text_value(data.get("title"), "里程碑标题", MAX_MILESTONE_TITLE)
    content = text_value(data.get("content"), "下一步记录", MAX_MILESTONE_CONTENT, required=True)
    timestamp = now_iso()
    actor = operator_name()
    cursor = conn.execute(
        "INSERT INTO milestones(requirement_id, title, content, actor, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (requirement_id, title, content, actor, timestamp, timestamp),
    )
    milestone_id = cursor.lastrowid
    claim_images(conn, requirement_id, content)
    step = _milestone_step(conn, requirement_id, milestone_id)
    preview = title or plain_markdown_preview(content, 140) or "记录下一步"
    add_activity(
        conn,
        current["system_id"],
        requirement_id,
        "记录下一步",
        f"#{step} {preview}",
    )
    add_history(
        conn,
        current["system_id"],
        "milestone",
        f"下一步 #{step}：{preview}",
        {
            "requirement": {"id": requirement_id, "title": current["title"]},
            "milestone_id": milestone_id,
            "step": step,
            "title": title,
            "content": content,
        },
        actor=actor,
    )
    conn.execute(
        "UPDATE requirements SET updated_at = ? WHERE id = ?",
        (timestamp, requirement_id),
    )
    conn.commit()
    return requirement_detail(conn, requirement_id)


def update_milestone(conn, milestone_id: int, data):
    row = _require_milestone(conn, milestone_id)
    current = require_requirement(conn, row["requirement_id"])
    _ensure_milestones_writable(current)
    title = text_value(
        data.get("title", row["title"]), "里程碑标题", MAX_MILESTONE_TITLE
    )
    content = text_value(
        data.get("content", row["content"]),
        "下一步记录",
        MAX_MILESTONE_CONTENT,
        required=True,
    )
    if title == row["title"] and content == row["content"]:
        return requirement_detail(conn, row["requirement_id"])
    timestamp = now_iso()
    conn.execute(
        "UPDATE milestones SET title = ?, content = ?, updated_at = ? WHERE id = ?",
        (title, content, timestamp, milestone_id),
    )
    claim_images(conn, row["requirement_id"], content)
    step = _milestone_step(conn, row["requirement_id"], milestone_id)
    preview = title or plain_markdown_preview(content, 140) or "下一步记录"
    add_activity(
        conn,
        current["system_id"],
        row["requirement_id"],
        "编辑下一步",
        f"#{step} {preview}",
    )
    add_history(
        conn,
        current["system_id"],
        "milestone",
        f"编辑下一步 #{step}：{preview}",
        {
            "requirement": {"id": current["id"], "title": current["title"]},
            "milestone_id": milestone_id,
            "step": step,
            "title": title,
            "content": content,
        },
    )
    conn.execute(
        "UPDATE requirements SET updated_at = ? WHERE id = ?",
        (timestamp, row["requirement_id"]),
    )
    conn.commit()
    return requirement_detail(conn, row["requirement_id"])


def delete_milestone(conn, milestone_id: int):
    row = _require_milestone(conn, milestone_id)
    current = require_requirement(conn, row["requirement_id"])
    _ensure_milestones_writable(current)
    step = _milestone_step(conn, row["requirement_id"], milestone_id)
    preview = row["title"] or plain_markdown_preview(row["content"], 140) or "下一步记录"
    timestamp = now_iso()
    conn.execute("DELETE FROM milestones WHERE id = ?", (milestone_id,))
    add_activity(
        conn,
        current["system_id"],
        row["requirement_id"],
        "删除下一步",
        f"#{step} {preview}",
    )
    add_history(
        conn,
        current["system_id"],
        "milestone",
        f"删除下一步 #{step}：{preview}",
        {
            "requirement": {"id": current["id"], "title": current["title"]},
            "milestone_id": milestone_id,
            "step": step,
        },
    )
    conn.execute(
        "UPDATE requirements SET updated_at = ? WHERE id = ?",
        (timestamp, row["requirement_id"]),
    )
    conn.commit()
    return requirement_detail(conn, row["requirement_id"])


def _decode_image_data_url(value):
    if not isinstance(value, str):
        raise ApiError(400, "图片数据格式错误")
    raw = value.strip()
    match = re.match(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", raw, re.S)
    if not match:
        raise ApiError(400, "仅支持 PNG、JPEG、GIF、WebP 图片")
    mime = match.group(1).lower()
    if mime == "image/jpg":
        mime = "image/jpeg"
    if mime not in IMAGE_MIME_EXTENSIONS:
        raise ApiError(400, "仅支持 PNG、JPEG、GIF、WebP 图片")
    try:
        blob = base64.b64decode(match.group(2), validate=True)
    except (ValueError, binascii.Error):
        raise ApiError(400, "图片内容不是有效的 base64 数据")
    if not blob:
        raise ApiError(400, "图片内容为空")
    if len(blob) > MAX_IMAGE_BYTES:
        raise ApiError(413, "单张图片不能超过 8MB")
    valid_magic = (
        (mime == "image/png" and blob.startswith(b"\x89PNG\r\n\x1a\n"))
        or (mime == "image/jpeg" and blob.startswith(b"\xff\xd8\xff"))
        or (mime == "image/gif" and blob.startswith((b"GIF87a", b"GIF89a")))
        or (
            mime == "image/webp"
            and len(blob) >= 12
            and blob[:4] == b"RIFF"
            and blob[8:12] == b"WEBP"
        )
    )
    if not valid_magic:
        raise ApiError(400, "图片内容与格式不匹配")
    return mime, blob


def upload_image(conn, data):
    raw_requirement = data.get("requirement_id")
    requirement_id = None
    if raw_requirement not in (None, ""):
        try:
            requirement_id = int(raw_requirement)
        except (TypeError, ValueError):
            raise ApiError(400, "缺少有效的需求")
        require_requirement(conn, requirement_id)
    mime, blob = _decode_image_data_url(data.get("data_url"))
    raw_name = str(data.get("filename") or "").strip().replace("\\", "/")
    filename = raw_name.rsplit("/", 1)[-1]
    filename = re.sub(r"[\x00-\x1f\x7f\[\]]", "_", filename)[:200]
    if not filename:
        filename = f"image.{IMAGE_MIME_EXTENSIONS[mime]}"
    timestamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO images(requirement_id, filename, mime_type, byte_size, data, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (requirement_id, filename, mime, len(blob), sqlite3.Binary(blob), timestamp),
    )
    conn.commit()
    image_id = cursor.lastrowid
    return {
        "id": image_id,
        "requirement_id": requirement_id,
        "filename": filename,
        "mime_type": mime,
        "byte_size": len(blob),
        "url": f"/api/images/{image_id}",
    }


def _reparent_merged_children(conn, old_parent_id: int, new_parent_id: int, timestamp: str) -> None:
    """Move every descendant of old_parent under new_parent.

    The caller has already reparented the direct source itself, so only its
    former children need to follow. A queue keeps arbitrarily deep merge
    chains consistent without relying on recursive SQL support.
    """
    queue = [old_parent_id]
    seen = set()
    while queue:
        parent_id = queue.pop(0)
        if parent_id in seen:
            continue
        seen.add(parent_id)
        children = conn.execute(
            "SELECT id FROM requirements WHERE merged_into_id = ?", (parent_id,)
        ).fetchall()
        for child in children:
            if child["id"] == new_parent_id:
                continue
            conn.execute(
                "UPDATE requirements SET merged_into_id = ?, updated_at = ? WHERE id = ?",
                (new_parent_id, timestamp, child["id"]),
            )
            queue.append(child["id"])


def merge_requirements(conn, data):
    raw_ids = data.get("ids")
    if not isinstance(raw_ids, list):
        raise ApiError(400, "请选择要合并的需求")
    try:
        ids = list(dict.fromkeys(int(item) for item in raw_ids))
    except (TypeError, ValueError):
        raise ApiError(400, "需求编号无效")
    try:
        target_id = int(data.get("target_id"))
    except (TypeError, ValueError):
        raise ApiError(400, "请选择保留为主需求的需求")
    if len(ids) < 2:
        raise ApiError(400, "至少选择两条需求才能合并")
    if target_id not in ids:
        raise ApiError(400, "主需求必须在选中的需求中")

    rows = {}
    for requirement_id in ids:
        rows[requirement_id] = require_requirement(conn, requirement_id)
    target = rows[target_id]
    if target["merged_into_id"] is not None:
        raise ApiError(409, "主需求已经处于已合并状态")
    if target["status"] == "done":
        raise ApiError(409, "主需求已经完成，请先重新打开后再合并")
    system_ids = {row["system_id"] for row in rows.values()}
    if len(system_ids) != 1:
        raise ApiError(400, "只能合并同一系统内的需求")
    source_rows = [rows[item] for item in ids if item != target_id]
    for source in source_rows:
        if source["merged_into_id"] is not None:
            raise ApiError(409, f"需求 #{source['id']} 已经是已合并状态，请先解除合并")
        if source["status"] == "done":
            raise ApiError(409, f"需求 #{source['id']} 已经完成，不能合并")

    timestamp = now_iso()
    note = text_value(data.get("note"), "合并说明", 1000)
    for source in source_rows:
        conn.execute(
            "UPDATE requirements SET pre_merge_status = COALESCE(pre_merge_status, status), "
            "status = 'merged', merged_into_id = ?, updated_at = ? WHERE id = ?",
            (target_id, timestamp, source["id"]),
        )
        _reparent_merged_children(conn, source["id"], target_id, timestamp)
        add_activity(
            conn,
            target["system_id"],
            source["id"],
            "被合并",
            f"合并到 #{target_id} {target['title']}",
        )

    conn.execute(
        "UPDATE requirements SET updated_at = ? WHERE id = ?", (timestamp, target_id)
    )
    detail = "、".join(f"#{source['id']} {source['title']}" for source in source_rows)
    if note:
        detail += f"；说明：{note}"
    add_activity(conn, target["system_id"], target_id, "合并需求", f"并入 {detail}")
    add_history(
        conn,
        target["system_id"],
        "merged",
        f"合并 {len(source_rows)} 条需求到主需求" + (f"；说明：{note}" if note else ""),
        {
            "target": {"id": target_id, "title": target["title"]},
            "sources": [
                {"id": source["id"], "title": source["title"]}
                for source in source_rows
            ],
            "note": note,
        },
    )
    conn.commit()
    return requirement_detail(conn, target_id)


def unmerge_requirement(conn, requirement_id: int):
    current = require_requirement(conn, requirement_id)
    target_id = current["merged_into_id"]
    if target_id is None:
        raise ApiError(400, "该需求没有处于已合并状态")
    restore_status = current["pre_merge_status"]
    if restore_status not in EDITABLE_STATUSES:
        restore_status = "planned"
    timestamp = now_iso()
    conn.execute(
        "UPDATE requirements SET merged_into_id = NULL, pre_merge_status = NULL, "
        "status = ?, updated_at = ? WHERE id = ?",
        (restore_status, timestamp, requirement_id),
    )
    add_activity(
        conn,
        current["system_id"],
        requirement_id,
        "解除合并",
        f"从 #{target_id} 独立，状态恢复为 {STATUS_LABELS[restore_status]}",
    )
    target = requirement_row(conn, target_id)
    if target:
        add_activity(
            conn,
            target["system_id"],
            target_id,
            "解除合并",
            f"需求 #{requirement_id} 已从本需求解除合并",
        )
        conn.execute(
            "UPDATE requirements SET updated_at = ? WHERE id = ?", (timestamp, target_id)
        )
    add_history(
        conn,
        current["system_id"],
        "unmerged",
        f"从 #{target_id} 解除合并，状态恢复为 {STATUS_LABELS[restore_status]}",
        {
            "requirement": {"id": requirement_id, "title": current["title"]},
            "former_target": {
                "id": target_id,
                "title": target["title"] if target else _requirement_title(conn, target_id),
            },
        },
    )
    conn.commit()
    return requirement_detail(conn, requirement_id)


def delete_requirement(conn, requirement_id: int):
    current = require_requirement(conn, requirement_id)
    timestamp = now_iso()
    direct_sources = conn.execute(
        "SELECT id, title, pre_merge_status FROM requirements WHERE merged_into_id = ?",
        (requirement_id,),
    ).fetchall()
    for source in direct_sources:
        restore_status = source["pre_merge_status"]
        if restore_status not in EDITABLE_STATUSES:
            restore_status = "planned"
        conn.execute(
            "UPDATE requirements SET merged_into_id = NULL, pre_merge_status = NULL, "
            "status = ?, updated_at = ? WHERE id = ?",
            (restore_status, timestamp, source["id"]),
        )
        add_activity(
            conn,
            current["system_id"],
            source["id"],
            "解除合并",
            f"原主需求 #{requirement_id} 已删除，状态恢复为 {STATUS_LABELS[restore_status]}",
        )
        add_history(
            conn,
            current["system_id"],
            "unmerged",
            f"原主需求 #{requirement_id} 已删除，自动解除合并，状态恢复为 {STATUS_LABELS[restore_status]}",
            {
                "requirement": {"id": source["id"], "title": source["title"]},
                "former_target": {"id": requirement_id, "title": current["title"]},
                "reason": "former_target_deleted",
            },
        )
    deleted_description = "删除需求"
    if current["merged_into_id"] is not None:
        deleted_description += f"（原已合并到 #{current['merged_into_id']}）"
    released = len(direct_sources)
    if released:
        deleted_description += f"；释放 {released} 条合并来源"
    add_history(
        conn,
        current["system_id"],
        "deleted",
        deleted_description,
        {"requirement": {"id": requirement_id, "title": current["title"]}},
    )
    conn.execute("DELETE FROM requirements WHERE id = ?", (requirement_id,))
    conn.commit()
    return {"ok": True}


def export_data(conn):
    systems = conn.execute("SELECT * FROM systems ORDER BY id ASC").fetchall()
    requirements = conn.execute(
        "SELECT * FROM requirements ORDER BY id ASC"
    ).fetchall()
    activities = conn.execute("SELECT * FROM activities ORDER BY id ASC").fetchall()
    history_events = conn.execute(
        "SELECT * FROM history_events ORDER BY id ASC"
    ).fetchall()
    milestones = conn.execute(
        "SELECT * FROM milestones ORDER BY id ASC"
    ).fetchall()
    image_rows = conn.execute("SELECT * FROM images ORDER BY id ASC").fetchall()
    images = []
    for image in image_rows:
        blob = image["data"] or b""
        mime = image["mime_type"]
        images.append(
            {
                "id": image["id"],
                "requirement_id": image["requirement_id"],
                "filename": image["filename"],
                "mime_type": mime,
                "byte_size": image["byte_size"],
                "created_at": image["created_at"],
                "data_url": f"data:{mime};base64,{base64.b64encode(blob).decode('ascii')}",
            }
        )
    return {
        "app": APP_NAME,
        "version": APP_VERSION,
        "exported_at": now_iso(),
        "systems": [_system_payload(row) for row in systems],
        "requirements": [dict(row) for row in requirements],
        "activities": [dict(row) for row in activities],
        "history_events": [dict(row) for row in history_events],
        "milestones": [dict(row) for row in milestones],
        "images": images,
    }


DEMO_REQUIREMENTS = [
    {
        "title": "记录需求时支持自定义标签",
        "description": "希望可以给需求打上业务线、模块等自定义标签，方便筛选。",
        "type": "feature",
        "priority": "P2",
        "status": "planned",
        "created_offset": 11,
    },
    {
        "title": "需求列表筛选条件刷新后丢失",
        "description": "刷新页面或切换系统后，搜索和筛选条件会被清空。",
        "type": "bug",
        "priority": "P1",
        "status": "doing",
        "created_offset": 9,
    },
    {
        "title": "需求详情中增加变更时间线",
        "description": "可以查看每一次状态变化和字段修改记录。",
        "type": "improvement",
        "priority": "P2",
        "status": "done",
        "completion_note": "已完成变更时间线并通过手动验证。\n\n- 记录创建和更新\n- 合并和解除合并可追溯",
        "created_offset": 7,
    },
    {
        "title": "调研移动端需求管理方案",
        "description": "评估是否需要在手机上快速记录和更新需求。",
        "type": "research",
        "priority": "P3",
        "status": "inbox",
        "created_offset": 5,
    },
    {
        "title": "详情页附件预览加载优化",
        "description": "大文件在线预览时首屏加载较慢，先看网络请求再决定是否缓存。",
        "type": "bug",
        "priority": "P2",
        "status": "review",
        "created_offset": 3,
    },
]


def create_demo(conn):
    existing = conn.execute(
        "SELECT id FROM systems WHERE name = ?", ("示例系统",)
    ).fetchone()
    if existing:
        raise ApiError(409, "示例系统已经存在，可以直接体验或删除它")
    timestamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO systems(name, description, created_at, updated_at) VALUES (?, ?, ?, ?)",
        ("示例系统", "用于体验 DevBoard 的记录、流转和合并功能，可随时删除。", timestamp, timestamp),
    )
    system_id = cursor.lastrowid
    ids = []
    for item in DEMO_REQUIREMENTS:
        req_cursor = conn.execute(
            "INSERT INTO requirements(system_id, title, description, type, priority, status, "
            "pre_complete_status, completed_at, completion_note, completed_by, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                system_id,
                item["title"],
                item["description"],
                item["type"],
                item["priority"],
                item["status"],
                "planned" if item["status"] == "done" else None,
                timestamp if item["status"] == "done" else None,
                item.get("completion_note", "") if item["status"] == "done" else "",
                operator_name() if item["status"] == "done" else "",
                timestamp,
                timestamp,
            ),
        )
        rid = req_cursor.lastrowid
        ids.append(rid)
        add_activity(
            conn,
            system_id,
            rid,
            "创建需求",
            f"{TYPE_LABELS[item['type']]} · {PRIORITY_LABELS[item['priority']]} · {STATUS_LABELS[item['status']]}",
        )
        add_history(
            conn,
            system_id,
            "created",
            f"{TYPE_LABELS[item['type']]} · {PRIORITY_LABELS[item['priority']]} · {STATUS_LABELS[item['status']]}",
            {"requirement": {"id": rid, "title": item["title"]}},
            created_at=timestamp,
        )
        if item["status"] == "done":
            add_activity(
                conn,
                system_id,
                rid,
                "完成需求",
                "已完成变更时间线并通过手动验证。",
            )
            add_history(
                conn,
                system_id,
                "completed",
                "完成需求：已完成变更时间线并通过手动验证。",
                {
                    "requirement": {"id": rid, "title": item["title"]},
                    "completed_by": operator_name(),
                    "note": item.get("completion_note", ""),
                },
                created_at=timestamp,
            )
    # One already-merged pair so the merge state is visible immediately.
    merged_target = conn.execute(
        "INSERT INTO requirements(system_id, title, description, type, priority, status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            system_id,
            "需求导出为 CSV",
            "导出当前系统的需求清单，便于周会或离线整理。",
            "improvement",
            "P2",
            "planned",
            timestamp,
            timestamp,
        ),
    ).lastrowid
    merged_source = conn.execute(
        "INSERT INTO requirements(system_id, title, description, type, priority, status, merged_into_id, pre_merge_status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, 'merged', ?, 'inbox', ?, ?)",
        (
            system_id,
            "导出的表格在部分环境打开乱码",
            "在 macOS 上用 Excel 打开时中文显示异常，需要确认编码。",
            "bug",
            "P2",
            merged_target,
            timestamp,
            timestamp,
        ),
    ).lastrowid
    add_activity(
        conn, system_id, merged_target, "创建需求", "优化 · 中 · 待处理"
    )
    add_history(
        conn,
        system_id,
        "created",
        "优化 · 中 · 待处理",
        {"requirement": {"id": merged_target, "title": "需求导出为 CSV"}},
        created_at=timestamp,
    )
    add_activity(conn, system_id, merged_source, "创建需求", "缺陷 · 中 · 待评估")
    add_history(
        conn,
        system_id,
        "created",
        "缺陷 · 中 · 待评估",
        {"requirement": {"id": merged_source, "title": "导出的表格在部分环境打开乱码"}},
        created_at=timestamp,
    )
    add_activity(
        conn,
        system_id,
        merged_source,
        "被合并",
        f"合并到 #{merged_target} 需求导出为 CSV",
    )
    add_activity(
        conn,
        system_id,
        merged_target,
        "合并需求",
        f"并入 #{merged_source} 导出的表格在部分环境打开乱码；说明：示例合并",
    )
    add_history(
        conn,
        system_id,
        "merged",
        "合并 1 条需求到主需求；说明：示例合并",
        {
            "target": {"id": merged_target, "title": "需求导出为 CSV"},
            "sources": [
                {"id": merged_source, "title": "导出的表格在部分环境打开乱码"}
            ],
            "note": "示例合并",
        },
    )
    conn.commit()
    return system_row(conn, system_id)


class DevBoardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, server_address, handler_class, db_path: Path):
        super().__init__(server_address, handler_class)
        self.db_path = db_path
        self.allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    server_version = f"{APP_NAME}/{APP_VERSION}"

    def log_message(self, fmt, *args):
        if os.environ.get("DEVBOARD_DEBUG"):
            super().log_message(fmt, *args)

    @property
    def db_path(self) -> Path:
        return self.server.db_path

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(400, "请求格式错误")
        if length > MAX_BODY_BYTES:
            raise ApiError(413, "请求内容过大")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "请求 JSON 格式错误")
        if not isinstance(payload, dict):
            raise ApiError(400, "请求内容必须是 JSON 对象")
        return payload

    def _dispatch_api(self, method: str):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        with closing(connect(self.db_path)) as conn:
            if method == "GET" and path == "/api/health":
                return 200, {"ok": True, "app": APP_NAME, "version": APP_VERSION}
            if method == "GET" and path == "/api/systems":
                return 200, list_systems(conn)
            if method == "POST" and path == "/api/systems":
                return 201, create_system(conn, self._read_json())
            match = re.fullmatch(r"/api/systems/(\d+)", path)
            if match and method == "GET":
                return 200, require_system(conn, int(match.group(1)))
            if match and method == "PATCH":
                return 200, update_system(conn, int(match.group(1)), self._read_json())
            if match and method == "DELETE":
                return 200, delete_system(conn, int(match.group(1)))
            match = re.fullmatch(r"/api/systems/(\d+)/requirements", path)
            if match and method == "GET":
                return 200, list_requirements(conn, int(match.group(1)))
            match = re.fullmatch(r"/api/systems/(\d+)/history", path)
            if match and method == "GET":
                return 200, list_history(conn, int(match.group(1)))
            match = re.fullmatch(r"/api/systems/(\d+)/refresh-project", path)
            if match and method == "POST":
                payload = self._read_json()
                return 200, refresh_project_meta(
                    conn, int(match.group(1)), bool(payload.get("force"))
                )
            if method == "POST" and path == "/api/requirements":
                return 201, create_requirement(conn, self._read_json())
            if method == "POST" and path == "/api/requirements/merge":
                return 200, merge_requirements(conn, self._read_json())
            match = re.fullmatch(r"/api/requirements/(\d+)", path)
            if match and method == "GET":
                return 200, requirement_detail(conn, int(match.group(1)))
            if match and method == "PATCH":
                return 200, update_requirement(conn, int(match.group(1)), self._read_json())
            if match and method == "DELETE":
                return 200, delete_requirement(conn, int(match.group(1)))
            match = re.fullmatch(r"/api/requirements/(\d+)/unmerge", path)
            if match and method == "POST":
                return 200, unmerge_requirement(conn, int(match.group(1)))
            match = re.fullmatch(r"/api/requirements/(\d+)/complete", path)
            if match and method == "POST":
                return 200, complete_requirement(
                    conn, int(match.group(1)), self._read_json()
                )
            match = re.fullmatch(r"/api/requirements/(\d+)/reopen", path)
            if match and method == "POST":
                return 200, reopen_requirement(conn, int(match.group(1)))
            match = re.fullmatch(r"/api/requirements/(\d+)/milestones", path)
            if match and method == "POST":
                return 201, add_milestone(
                    conn, int(match.group(1)), self._read_json()
                )
            match = re.fullmatch(r"/api/milestones/(\d+)", path)
            if match and method == "PATCH":
                return 200, update_milestone(
                    conn, int(match.group(1)), self._read_json()
                )
            if match and method == "DELETE":
                return 200, delete_milestone(conn, int(match.group(1)))
            if method == "POST" and path == "/api/images":
                return 201, upload_image(conn, self._read_json())
            if method == "GET" and path == "/api/export":
                return 200, export_data(conn)
            if method == "POST" and path == "/api/demo":
                return 201, create_demo(conn)
            if method == "POST" and path == "/api/shutdown":
                return 200, {"ok": True}
            raise ApiError(404, "接口不存在")

    def _handle_api(self, method: str):
        try:
            status, payload = self._dispatch_api(method)
            if method == "POST" and urlparse(self.path).path.rstrip("/") == "/api/shutdown":
                self._send_json(payload, status)
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            self._send_json(payload, status)
        except ApiError as exc:
            self._send_json({"error": exc.message}, exc.status)
        except sqlite3.IntegrityError as exc:
            self._send_json({"error": f"数据约束错误：{exc}"}, 409)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            traceback.print_exc()
            self._send_json({"error": "服务器内部错误，请查看启动窗口中的日志"}, 500)

    def _serve_static(self):
        parsed = urlparse(self.path)
        raw_path = unquote(parsed.path)
        rel_path = raw_path.lstrip("/") or "index.html"
        dist_root = DIST_DIR.resolve()
        candidate = (dist_root / rel_path).resolve()
        try:
            candidate.relative_to(dist_root)
        except ValueError:
            self._send_not_found()
            return
        if not candidate.is_file():
            if "." not in Path(rel_path).name:
                candidate = (dist_root / "index.html").resolve()
            else:
                self._send_not_found()
                return
        if not candidate.is_file():
            self._send_not_found("前端尚未构建，请先在 frontend 目录执行 pnpm build", plain=True)
            return
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
            "application/javascript",
            "application/json",
            "image/svg+xml",
        ):
            content_type += "; charset=utf-8"
        try:
            body = candidate.read_bytes()
        except OSError:
            self._send_not_found()
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if rel_path.startswith("assets/"):
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        else:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_image(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        match = re.fullmatch(r"/api/images/(\d+)", path)
        if not match:
            self._send_json({"error": "图片不存在"}, 404)
            return
        with closing(connect(self.db_path)) as conn:
            row = conn.execute(
                "SELECT mime_type, data FROM images WHERE id = ?",
                (int(match.group(1)),),
            ).fetchone()
        if not row:
            self._send_json({"error": "图片不存在"}, 404)
            return
        body = bytes(row["data"] or b"")
        self.send_response(200)
        self.send_header("Content-Type", row["mime_type"] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_not_found(self, message="Not Found", plain=False):
        body = message.encode("utf-8")
        self.send_response(404)
        self.send_header(
            "Content-Type", "text/plain; charset=utf-8" if plain else "text/plain; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/images/"):
            try:
                self._serve_image()
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception:
                traceback.print_exc()
                try:
                    self._send_json({"error": "图片读取失败"}, 500)
                except Exception:
                    pass
        elif parsed.path.startswith("/api/"):
            self._handle_api("GET")
        else:
            self._serve_static()

    def do_POST(self):
        self._handle_api("POST")

    def do_PATCH(self):
        self._handle_api("PATCH")

    def do_DELETE(self):
        self._handle_api("DELETE")


def existing_instance(port: int) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return payload.get("app") == APP_NAME
    except Exception:
        return False


def report_startup_error(message: str) -> None:
    """Make failures visible when the packaged windowed build has no console."""
    print(message, file=sys.stderr)
    if IS_FROZEN and os.name == "nt" and not os.environ.get("DEVBOARD_NO_DIALOG"):
        try:
            ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)
        except Exception:
            pass


def serve(host: str, port: int, db_path: Path, open_browser: bool) -> int:
    init_db(db_path)
    url = f"http://{'127.0.0.1' if host in ('0.0.0.0', '') else host}:{port}/"
    if open_browser and existing_instance(port):
        print(f"DevBoard 已经在运行：{url}")
        webbrowser.open(url)
        return 0
    try:
        server = DevBoardServer((host, port), Handler, db_path)
    except OSError as exc:
        if open_browser and existing_instance(port):
            print(f"DevBoard 已经在运行：{url}")
            webbrowser.open(url)
            return 0
        report_startup_error(
            f"无法启动 DevBoard：{exc}\n\n"
            f"请确认端口 {port} 没有被其他程序占用，或检查数据目录 {DATA_DIR} 的写入权限。"
        )
        return 1
    print("=" * 60)
    print(f"DevBoard {APP_VERSION} 已启动")
    print(f"访问地址：{url}")
    print(f"数据文件：{db_path}")
    print("关闭此窗口，或点击页面左下角“退出工具”，即可停止服务。")
    print("=" * 60)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\n正在停止 DevBoard ...")
    finally:
        server.server_close()
    print("DevBoard 已停止")
    return 0


def main() -> int:
    ensure_stdio()
    parser = argparse.ArgumentParser(description="DevBoard local requirement manager")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--open", action="store_true", dest="open_browser")
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="do not open the browser automatically (the packaged build opens by default)",
    )
    args = parser.parse_args()
    open_browser = args.open_browser or (IS_FROZEN and not args.no_open)
    try:
        return serve(
            args.host, args.port, Path(args.db).expanduser().resolve(), open_browser
        )
    except Exception:
        traceback.print_exc()
        report_startup_error(
            "DevBoard 启动失败，请查看日志：\n"
            f"{DATA_DIR / 'server.log'}"
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
