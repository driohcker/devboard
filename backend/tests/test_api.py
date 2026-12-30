#!/usr/bin/env python3
"""End-to-end API tests for DevBoard's local backend."""

from __future__ import annotations

import json
import base64
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "backend" / "server.py"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ApiClient:
    def __init__(self, base: str):
        self.base = base
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, method: str, path: str, body=None, expected=200):
        data = None
        headers = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.base + path, data=data, headers=headers, method=method
        )
        try:
            with self.opener.open(request, timeout=10) as response:
                status = response.status
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            status = exc.code
            payload = json.loads(exc.read().decode("utf-8"))
        if status != expected:
            raise AssertionError(
                f"{method} {path}: expected {expected}, got {status}: {payload}"
            )
        return payload

    def raw_get(self, path: str, expected=200):
        request = urllib.request.Request(
            self.base + path, headers={"Accept": "*/*"}
        )
        try:
            with self.opener.open(request, timeout=10) as response:
                status = response.status
                content_type = response.headers.get("Content-Type")
                body = response.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            content_type = exc.headers.get("Content-Type") if exc.headers else None
            body = exc.read()
        if status != expected:
            raise AssertionError(f"GET {path}: expected {expected}, got {status}")
        return content_type, body


class DevBoardApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory(prefix="devboard-test-")
        cls.port = free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.log_path = Path(cls.temp_dir.name) / "server.log"
        cls.log = open(cls.log_path, "w", encoding="utf-8")
        cls.process = subprocess.Popen(
            [
                sys.executable,
                str(SERVER),
                "--port",
                str(cls.port),
                "--db",
                str(Path(cls.temp_dir.name) / "test.db"),
            ],
            stdout=cls.log,
            stderr=subprocess.STDOUT,
            # Deliberately use a narrow code page so startup output encoding
            # regressions are caught on every platform, not only Windows CI.
            env={
                **os.environ,
                "DEVBOARD_ACTOR": "测试用户",
                "PYTHONIOENCODING": "cp1252",
            },
        )
        cls.client = ApiClient(cls.base)
        deadline = time.time() + 10
        while time.time() < deadline:
            if cls.process.poll() is not None:
                break
            try:
                health = cls.client.request("GET", "/api/health")
                if health.get("ok"):
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise RuntimeError("DevBoard test server did not start")
        if cls.process.poll() is not None:
            cls.log.flush()
            raise RuntimeError(
                "DevBoard test server exited early:\n"
                + cls.log_path.read_text(encoding="utf-8", errors="replace")
            )

    @classmethod
    def tearDownClass(cls):
        try:
            cls.client.request("POST", "/api/shutdown", expected=200)
        except Exception:
            pass
        try:
            cls.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.process.terminate()
            cls.process.wait(timeout=5)
        cls.log.close()
        cls.temp_dir.cleanup()

    def test_completion_milestones_markdown_images_and_export(self):
        c = self.client
        system = c.request(
            "POST",
            "/api/systems",
            {"name": "完成与里程碑测试", "description": "新能力验证"},
            201,
        )
        pixel = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
            "+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
        draft_image = c.request(
            "POST",
            "/api/images",
            {
                "requirement_id": None,
                "filename": "pixel.png",
                "data_url": f"data:image/png;base64,{pixel}",
            },
            201,
        )
        self.assertEqual(draft_image["mime_type"], "image/png")
        self.assertTrue(draft_image["url"].startswith("/api/images/"))
        content_type, image_bytes = c.raw_get(draft_image["url"])
        self.assertEqual(content_type, "image/png")
        self.assertTrue(image_bytes.startswith(b"\x89PNG\r\n\x1a\n"))
        c.request(
            "POST",
            "/api/images",
            {
                "requirement_id": None,
                "filename": "bad.svg",
                "data_url": "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=",
            },
            400,
        )

        requirement = c.request(
            "POST",
            "/api/requirements",
            {
                "system_id": system["id"],
                "title": "支持 Markdown 与完成记录",
                "description": (
                    "# 说明\n\n支持 **Markdown** 与图片。\n\n"
                    f"![pixel]({draft_image['url']})"
                ),
                "type": "feature",
                "priority": "P1",
                "status": "planned",
            },
            201,
        )
        self.assertEqual(requirement["milestone_count"], 0)
        self.assertEqual(requirement["milestones"], [])
        self.assertIsNone(requirement["completed_at"])
        self.assertIn("**Markdown**", requirement["description"])
        c.request(
            "PATCH",
            f"/api/requirements/{requirement['id']}",
            {"status": "done"},
            400,
        )

        milestone_image = c.request(
            "POST",
            "/api/images",
            {
                "requirement_id": requirement["id"],
                "filename": "step.png",
                "data_url": f"data:image/png;base64,{pixel}",
            },
            201,
        )
        first_milestone = c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/milestones",
            {
                "title": "调研",
                "content": (
                    "## 调研结果\n\n- 方案 A\n- 方案 B\n\n"
                    f"![step]({milestone_image['url']})"
                ),
            },
            201,
        )
        self.assertEqual(first_milestone["milestone_count"], 1)
        self.assertEqual(first_milestone["milestones"][0]["title"], "调研")
        self.assertEqual(first_milestone["milestones"][0]["actor"], "测试用户")
        second_milestone = c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/milestones",
            {"title": "", "content": "继续推进，下一步写测试。"},
            201,
        )
        self.assertEqual(second_milestone["milestone_count"], 2)
        milestone_id = second_milestone["milestones"][0]["id"]
        edited = c.request(
            "PATCH",
            f"/api/milestones/{milestone_id}",
            {"title": "测试", "content": "补充自动化测试。"},
        )
        self.assertEqual(edited["milestones"][0]["title"], "测试")
        removed = c.request(
            "DELETE",
            f"/api/milestones/{milestone_id}",
        )
        self.assertEqual(removed["milestone_count"], 1)

        c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/complete",
            {"note": ""},
            400,
        )
        completed = c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/complete",
            {
                "note": (
                    "## 完成情况\n\n验证通过。\n\n"
                    f"![step]({milestone_image['url']})"
                )
            },
        )
        self.assertEqual(completed["status"], "done")
        self.assertEqual(completed["pre_complete_status"], "planned")
        self.assertEqual(completed["completed_by"], "测试用户")
        self.assertIsNotNone(completed["completed_at"])
        self.assertIn("验证通过", completed["completion_note"])
        self.assertEqual(completed["milestone_count"], 1)

        c.request(
            "PATCH",
            f"/api/requirements/{requirement['id']}",
            {"title": "完成后不可改"},
            409,
        )
        c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/complete",
            {"note": "重复完成"},
            409,
        )
        c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/milestones",
            {"content": "完成后不可继续"},
            409,
        )
        active = c.request(
            "POST",
            "/api/requirements",
            {"system_id": system["id"], "title": "待合并的普通需求"},
            201,
        )
        c.request(
            "POST",
            "/api/requirements/merge",
            {"ids": [active["id"], requirement["id"]], "target_id": active["id"]},
            409,
        )

        history = c.request(
            "GET", f"/api/systems/{system['id']}/history"
        )
        event_types = {event["type"] for event in history}
        self.assertTrue({"completed", "milestone"}.issubset(event_types))
        completed_event = next(
            event for event in history if event["type"] == "completed"
        )
        self.assertIn("验证通过", completed_event["description"])
        self.assertEqual(completed_event["participants"][0]["id"], requirement["id"])

        reopened = c.request(
            "POST", f"/api/requirements/{requirement['id']}/reopen"
        )
        self.assertEqual(reopened["status"], "planned")
        self.assertIsNone(reopened["completed_at"])
        self.assertEqual(reopened["completion_note"], "")
        self.assertEqual(reopened["milestone_count"], 1)
        reopened_again = c.request(
            "POST",
            f"/api/requirements/{requirement['id']}/milestones",
            {"content": "重新打开后继续。"},
            201,
        )
        self.assertEqual(reopened_again["milestone_count"], 2)
        history = c.request(
            "GET", f"/api/systems/{system['id']}/history"
        )
        self.assertIn("reopened", {event["type"] for event in history})

        exported = c.request("GET", "/api/export")
        exported_milestones = [
            item
            for item in exported["milestones"]
            if item["requirement_id"] == requirement["id"]
        ]
        self.assertEqual(len(exported_milestones), 2)
        exported_images = {item["id"]: item for item in exported["images"]}
        self.assertEqual(
            exported_images[draft_image["id"]]["requirement_id"],
            requirement["id"],
        )
        self.assertTrue(
            exported_images[milestone_image["id"]]["data_url"].startswith(
                "data:image/png;base64,"
            )
        )

    def test_requirement_workflow_merge_and_access_rules(self):
        c = self.client
        a = c.request(
            "POST",
            "/api/systems",
            {
                "name": "系统 A",
                "description": "A 的描述",
                "project_url": "github.com/example/demo-project",
            },
            201,
        )
        b = c.request("POST", "/api/systems", {"name": "系统 B"}, 201)
        self.assertEqual(a["name"], "系统 A")
        self.assertEqual(a["project_url"], "https://github.com/example/demo-project")
        self.assertEqual(a["project_meta"], {})
        c.request("POST", "/api/systems", {"name": "系统 a"}, 409)

        r1 = c.request(
            "POST",
            "/api/requirements",
            {
                "system_id": a["id"],
                "title": "增加列表筛选",
                "description": "按状态和优先级筛选。",
                "type": "feature",
                "priority": "P1",
                "status": "planned",
            },
            201,
        )
        r2 = c.request(
            "POST",
            "/api/requirements",
            {
                "system_id": a["id"],
                "title": "列表筛选后刷新丢失",
                "type": "bug",
                "priority": "P2",
                "status": "doing",
            },
            201,
        )
        r3 = c.request(
            "POST",
            "/api/requirements",
            {
                "system_id": b["id"],
                "title": "另一个系统的需求",
                "type": "testing",
                "status": "inbox",
            },
            201,
        )
        self.assertEqual(r3["type"], "testing")
        self.assertEqual(r1["status"], "planned")
        self.assertEqual(r1["activities"][0]["action"], "创建需求")

        history = c.request("GET", f"/api/systems/{a['id']}/history")
        created_events = [event for event in history if event["type"] == "created"]
        self.assertEqual(len(created_events), 2)
        self.assertEqual(
            {p["id"] for event in created_events for p in event["participants"]},
            {r1["id"], r2["id"]},
        )
        self.assertTrue(all(event["actor"] == "测试用户" for event in history))
        self.assertTrue(all(event["hash"] for event in history))
        history_b = c.request("GET", f"/api/systems/{b['id']}/history")
        self.assertEqual([event["type"] for event in history_b], ["created"])

        updated = c.request(
            "PATCH",
            f"/api/requirements/{r1['id']}",
            {"status": "doing", "priority": "P0"},
        )
        self.assertEqual(updated["status"], "doing")
        self.assertEqual(updated["priority"], "P0")
        self.assertEqual(updated["activities"][0]["action"], "更新需求")
        self.assertIn("状态：待处理 → 进行中", updated["activities"][0]["detail"])
        history = c.request("GET", f"/api/systems/{a['id']}/history")
        updated_event = next(event for event in history if event["type"] == "updated")
        self.assertIn("状态：待处理 → 进行中", updated_event["description"])
        self.assertEqual(updated_event["participants"][0]["id"], r1["id"])

        systems = c.request("GET", "/api/systems")
        system_a = next(item for item in systems if item["id"] == a["id"])
        self.assertEqual(system_a["total_count"], 2)
        self.assertEqual(system_a["open_count"], 2)

        merged = c.request(
            "POST",
            "/api/requirements/merge",
            {"ids": [r1["id"], r2["id"]], "target_id": r1["id"], "note": "重复记录"},
        )
        self.assertEqual(merged["id"], r1["id"])
        self.assertEqual(len(merged["merged_sources"]), 1)
        self.assertEqual(merged["merged_sources"][0]["id"], r2["id"])
        self.assertEqual(merged["merged_sources"][0]["status"], "merged")
        self.assertEqual(merged["merged_sources"][0]["pre_merge_status"], "doing")
        self.assertIn("重复记录", merged["activities"][0]["detail"])
        history = c.request("GET", f"/api/systems/{a['id']}/history")
        merged_event = next(event for event in history if event["type"] == "merged")
        self.assertEqual(
            next(p for p in merged_event["participants"] if p["role"] == "target")["id"],
            r1["id"],
        )
        self.assertEqual(
            next(p for p in merged_event["participants"] if p["role"] == "source")["id"],
            r2["id"],
        )
        self.assertIn("重复记录", merged_event["description"])
        self.assertTrue(all(p["exists"] for p in merged_event["participants"]))

        # A merged requirement is read-only until it is unmerged.
        c.request(
            "PATCH", f"/api/requirements/{r2['id']}", {"status": "inbox"}, 409
        )
        # Merge is confined to one system and requires at least two items.
        c.request(
            "POST",
            "/api/requirements/merge",
            {"ids": [r1["id"], r3["id"]], "target_id": r1["id"]},
            400,
        )
        c.request(
            "POST",
            "/api/requirements/merge",
            {"ids": [r1["id"]], "target_id": r1["id"]},
            400,
        )

        listed = c.request("GET", f"/api/systems/{a['id']}/requirements")
        by_id = {item["id"]: item for item in listed}
        self.assertEqual(by_id[r2["id"]]["merged_into_id"], r1["id"])
        self.assertEqual(by_id[r2["id"]]["merged_into_title"], "增加列表筛选")
        self.assertEqual(by_id[r1["id"]]["merged_source_count"], 1)

        unmerged = c.request(
            "POST", f"/api/requirements/{r2['id']}/unmerge"
        )
        self.assertEqual(unmerged["status"], "doing")
        self.assertIsNone(unmerged["merged_into_id"])
        self.assertEqual(unmerged["activities"][0]["action"], "解除合并")
        history = c.request("GET", f"/api/systems/{a['id']}/history")
        unmerged_event = history[0]
        self.assertEqual(unmerged_event["type"], "unmerged")
        self.assertEqual(
            next(p for p in unmerged_event["participants"] if p["role"] == "subject")["id"],
            r2["id"],
        )
        self.assertEqual(
            next(
                p
                for p in unmerged_event["participants"]
                if p["role"] == "former_target"
            )["id"],
            r1["id"],
        )

        # Merge again and delete the primary: its source must become active again.
        c.request(
            "POST",
            "/api/requirements/merge",
            {"ids": [r1["id"], r2["id"]], "target_id": r1["id"]},
        )
        c.request("DELETE", f"/api/requirements/{r1['id']}")
        restored = c.request("GET", f"/api/requirements/{r2['id']}")
        self.assertEqual(restored["status"], "doing")
        self.assertIsNone(restored["merged_into_id"])
        c.request("GET", f"/api/requirements/{r1['id']}", expected=404)
        history = c.request("GET", f"/api/systems/{a['id']}/history")
        deleted_event = next(event for event in history if event["type"] == "deleted")
        self.assertEqual(deleted_event["participants"][0]["id"], r1["id"])
        self.assertFalse(deleted_event["participants"][0]["exists"])
        automatic_unmerge = next(
            event
            for event in history
            if event["type"] == "unmerged" and "自动解除合并" in event["description"]
        )
        self.assertEqual(automatic_unmerge["participants"][0]["id"], r2["id"])

        # Deleting a system cascades its requirements.
        c.request("DELETE", f"/api/systems/{a['id']}")
        systems = {item["id"]: item for item in c.request("GET", "/api/systems")}
        self.assertNotIn(a["id"], systems)
        self.assertIn(b["id"], systems)
        c.request("GET", f"/api/systems/{a['id']}/requirements", expected=404)
        c.request("GET", f"/api/systems/{a['id']}/history", expected=404)

        demo = c.request("POST", "/api/demo", expected=201)
        self.assertEqual(demo["name"], "示例系统")
        demo_items = c.request("GET", f"/api/systems/{demo['id']}/requirements")
        self.assertEqual(len(demo_items), 7)
        self.assertEqual(sum(1 for item in demo_items if item["status"] == "merged"), 1)
        demo_history = c.request("GET", f"/api/systems/{demo['id']}/history")
        self.assertEqual(
            sum(1 for event in demo_history if event["type"] == "created"), 7
        )
        self.assertEqual(
            sum(1 for event in demo_history if event["type"] == "merged"), 1
        )
        demo_merge = next(event for event in demo_history if event["type"] == "merged")
        self.assertTrue(
            any(participant["role"] == "source" for participant in demo_merge["participants"])
        )
        c.request("POST", "/api/demo", expected=409)

        exported = c.request("GET", "/api/export")
        self.assertEqual(exported["app"], "DevBoard")
        self.assertGreaterEqual(len(exported["systems"]), 2)
        self.assertGreaterEqual(len(exported["requirements"]), 8)
        self.assertGreaterEqual(len(exported["history_events"]), 8)

        c.request("GET", "/api/not-a-real-endpoint", expected=404)

    def test_existing_activity_data_is_backfilled_into_history(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "devboard_server_backfill_test", SERVER
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(prefix="devboard-backfill-") as tmp:
            db_path = Path(tmp) / "legacy.db"
            conn = sqlite3.connect(db_path)
            conn.executescript(
                """
                CREATE TABLE systems (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE requirements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    type TEXT NOT NULL DEFAULT 'feature',
                    priority TEXT NOT NULL DEFAULT 'P2',
                    status TEXT NOT NULL DEFAULT 'inbox',
                    merged_into_id INTEGER REFERENCES requirements(id) ON DELETE SET NULL,
                    pre_merge_status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
                    requirement_id INTEGER NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                INSERT INTO systems(id, name, description, created_at, updated_at)
                    VALUES (1, '旧系统', '', '2026-12-29T08:00:00Z', '2026-12-29T08:00:00Z');
                INSERT INTO requirements(id, system_id, title, description, type, priority, status, created_at, updated_at)
                    VALUES (1, 1, '旧需求', '旧描述', 'bug', 'P1', 'planned', '2026-12-29T08:01:00Z', '2026-12-29T08:01:00Z');
                INSERT INTO activities(system_id, requirement_id, action, detail, created_at)
                    VALUES (1, 1, '创建需求', '缺陷 · 高 · 待处理', '2026-12-29T08:01:00Z');
                """
            )
            conn.commit()
            conn.close()

            module.init_db(db_path)
            module.init_db(db_path)
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            requirement_columns = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(requirements)").fetchall()
            }
            self.assertTrue(
                {
                    "completed_at",
                    "completion_note",
                    "completed_by",
                    "pre_complete_status",
                }.issubset(requirement_columns)
            )
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            self.assertTrue({"milestones", "images"}.issubset(tables))
            events = conn.execute(
                "SELECT * FROM history_events ORDER BY id ASC"
            ).fetchall()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["event_type"], "created")
            payload = json.loads(events[0]["payload"])
            self.assertEqual(payload["requirement"]["title"], "旧需求")
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM requirements").fetchone()[0], 1
            )
            self.assertIsNotNone(
                conn.execute(
                    "SELECT value FROM meta WHERE key = 'history_backfill_v1'"
                ).fetchone()
            )
            conn.close()

    def test_project_metadata_fetching_and_refresh(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "devboard_server_metadata_test", SERVER
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        def fake_fetch(url, headers=None):
            if url == "https://api.github.com/repos/acme/demo":
                return {
                    "full_name": "acme/demo",
                    "description": "Demo",
                    "default_branch": "main",
                    "language": "Python",
                    "stargazers_count": 5,
                    "forks_count": 2,
                    "open_issues_count": 1,
                    "pushed_at": "2026-12-30T00:00:00Z",
                    "updated_at": "2026-12-30T01:00:00Z",
                }
            if url == "https://gitee.com/api/v5/repos/acme/demo":
                return {
                    "full_name": "acme/demo",
                    "description": "Demo",
                    "default_branch": "master",
                    "language": "Java",
                    "stargazers_count": 7,
                    "forks_count": 3,
                    "open_issues_count": 0,
                    "pushed_at": "2026-12-29T00:00:00+08:00",
                    "updated_at": "2026-12-29T08:00:00+08:00",
                }
            if url == "https://gitlab.com/api/v4/projects/acme%2Fdemo":
                return {
                    "path_with_namespace": "acme/demo",
                    "description": "Demo",
                    "default_branch": "main",
                    "star_count": 9,
                    "forks_count": 4,
                    "open_issues_count": 2,
                    "last_activity_at": "2026-12-28T00:00:00Z",
                    "updated_at": "2026-12-28T01:00:00Z",
                }
            raise AssertionError(f"unexpected metadata URL: {url}")

        with patch.object(module, "_fetch_json", side_effect=fake_fetch):
            github = module.fetch_project_metadata("https://github.com/acme/demo")
            self.assertEqual(github["provider"], "github")
            self.assertEqual(github["latest_update"], "2026-12-30T00:00:00Z")
            self.assertEqual(github["stars"], 5)
            gitee = module.fetch_project_metadata("https://gitee.com/acme/demo")
            self.assertEqual(gitee["provider"], "gitee")
            self.assertEqual(gitee["latest_update"], "2026-12-29T00:00:00+08:00")
            gitlab = module.fetch_project_metadata("https://gitlab.com/acme/demo")
            self.assertEqual(gitlab["provider"], "gitlab")
            self.assertEqual(gitlab["latest_update"], "2026-12-28T00:00:00Z")
            with self.assertRaises(module.ProjectMetadataError):
                module.fetch_project_metadata("https://example.com/acme/demo")

        with tempfile.TemporaryDirectory(prefix="devboard-meta-") as tmp:
            db_path = Path(tmp) / "meta.db"
            module.init_db(db_path)
            conn = module.connect(db_path)
            system = module.create_system(
                conn,
                {"name": "项目 A", "project_url": "github.com/acme/demo"},
            )
            self.assertEqual(system["project_url"], "https://github.com/acme/demo")
            with patch.object(
                module,
                "fetch_project_metadata",
                return_value={
                    "provider": "github",
                    "provider_label": "GitHub",
                    "full_name": "acme/demo",
                    "latest_update": "2026-12-30T00:00:00Z",
                },
            ) as mocked:
                first = module.refresh_project_meta(conn, system["id"], force=True)
                self.assertTrue(first["fetched"])
                self.assertEqual(
                    first["system"]["project_meta"]["latest_update"],
                    "2026-12-30T00:00:00Z",
                )
                second = module.refresh_project_meta(conn, system["id"], force=False)
                self.assertFalse(second["fetched"])
                self.assertIsNone(second["error"])
                self.assertEqual(mocked.call_count, 1)
                mocked.side_effect = module.ProjectMetadataError("获取失败")
                failed = module.refresh_project_meta(conn, system["id"], force=True)
                self.assertFalse(failed["fetched"])
                self.assertEqual(failed["error"], "获取失败")
                self.assertEqual(
                    failed["system"]["project_meta"]["latest_update"],
                    "2026-12-30T00:00:00Z",
                )
            updated = module.update_system(
                conn,
                system["id"],
                {
                    "name": "项目 A",
                    "description": "",
                    "project_url": "https://gitee.com/acme/new-repo",
                },
            )
            self.assertEqual(updated["project_url"], "https://gitee.com/acme/new-repo")
            self.assertEqual(updated["project_meta"], {})
            self.assertIsNone(updated["project_meta_checked_at"])
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
