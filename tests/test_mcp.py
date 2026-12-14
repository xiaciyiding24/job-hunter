# -*- coding: utf-8 -*-
"""MCP server: tool catalog, in-process requests and a real stdio subprocess."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _layout

from jobhunter import __version__
from jobhunter.mcp_server import HANDLERS, SERVER_NAME, TOOLS, handle_request, serve
from jobhunter.tracker import demo_board


def _call(name, arguments=None, req_id=1):
    return handle_request({"jsonrpc": "2.0", "id": req_id, "method": "tools/call",
                           "params": {"name": name, "arguments": arguments or {}}})


def _payload(response):
    return json.loads(response["result"]["content"][0]["text"])


class TestToolCatalog(unittest.TestCase):
    def test_tool_catalog_is_consistent(self):
        names = [t["name"] for t in TOOLS]
        self.assertEqual(len(TOOLS), 23)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), set(HANDLERS))
        for tool in TOOLS:
            self.assertTrue(tool["description"])
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_server_identity(self):
        response = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                   "params": {"protocolVersion": "2024-11-05"}})
        info = response["result"]["serverInfo"]
        self.assertEqual(info["name"], SERVER_NAME)
        self.assertEqual(info["version"], __version__)
        self.assertIn("tools", response["result"]["capabilities"])


class TestHandleRequest(unittest.TestCase):
    def test_ping_and_notifications(self):
        self.assertEqual(handle_request({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
                         {"jsonrpc": "2.0", "id": 2, "result": {}})
        self.assertIsNone(handle_request({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_tools_list(self):
        response = handle_request({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        self.assertEqual(len(response["result"]["tools"]), 23)

    def test_unknown_method_and_tool(self):
        unknown = handle_request({"jsonrpc": "2.0", "id": 4, "method": "nope"})
        self.assertEqual(unknown["error"]["code"], -32601)
        missing = _call("nope")
        self.assertEqual(missing["error"]["code"], -32601)

    def test_v11_tools(self):
        offers = _payload(_call("offer_compare", {"offers": [
            {"company": "A", "base_monthly": 30000, "months": 14},
            {"company": "B", "base_monthly": 35000, "months": 12},
        ]}))
        self.assertEqual(offers["count"], 2)
        self.assertTrue(offers["ranking"])
        timeline = _payload(_call("timeline_plan", {
            "job_type": "campus", "start": "2026-12-01", "weeks": 8}))
        self.assertEqual(timeline["start"], "2026-12-01")
        self.assertTrue(timeline["phases"])
        target = Path(tempfile.mkdtemp(prefix="jobhunter-mcp-ics-")) / "board.ics"
        calendar = _payload(_call("calendar_export", {
            "board": demo_board(), "path": str(target)}))
        self.assertGreater(calendar["events"], 0)
        self.assertTrue(target.is_file())

    def test_demo_profile_and_match(self):
        profile = _payload(_call("demo_profile", {"kind": "experienced"}))["profile"]
        self.assertEqual(profile["basic"]["name"], "林晓")
        jobs = [_layout.demo_jobs()[0].to_dict()]
        result = _payload(_call("match_jobs", {"profile": profile, "jobs": jobs}))
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["results"][0]["tier"], "优先投递")
        self.assertIn("## 岗位筛选结果", result["markdown"])

    def test_validate_and_forms_and_report(self):
        bad = {"basic": {"name": "林晓", "email": "bad", "phone": "123"}}
        validation = _payload(_call("profile_validate", {"profile": bad}))
        self.assertIn("邮箱格式不正确", validation["errors"])

        fields = [{"label": "姓名", "name": "name", "type": "text", "required": True},
                  {"label": "身份证号", "name": "id_number", "type": "text"}]
        plan = _payload(_call("web_form_plan", {"profile": bad, "fields": fields}))
        self.assertEqual(plan["counts"]["total"], 2)
        id_item = next(i for i in plan["fields"] if i["key"] == "id_number")
        self.assertTrue(id_item["sensitive"])
        self.assertEqual(id_item["action"], "ask_user")
        self.assertEqual(id_item["value"], "")

        report = _payload(_call("report", {"profile": bad, "jobs": [
            {"raw_text": "数据分析师\n上海\n20-30K\n任职要求：本科，3年经验，熟悉 SQL"}]}))
        self.assertIn("## 求职档案", report["markdown"])

    def test_tool_error_keeps_stream_alive(self):
        response = _call("parse_jd", {"text": "数据分析师\n上海\n20-30K\n任职要求：本科，熟悉 SQL"})
        self.assertFalse(response["result"].get("isError"))
        broken = _call("resume_build", {"profile": {"basic": {"name": "林晓"}}})
        self.assertTrue(broken["result"]["isError"])
        payload = _payload(broken)
        self.assertFalse(payload["ok"])

    def test_batch_in_process(self):
        import io
        stdin = io.StringIO(
            '{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
            '{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n')
        stdout = io.StringIO()
        serve(stdin, stdout)
        lines = [json.loads(x) for x in stdout.getvalue().splitlines() if x.strip()]
        self.assertEqual([x["id"] for x in lines], [1, 2])
        self.assertEqual(len(lines[1]["result"]["tools"]), 23)


class TestStdioSubprocess(unittest.TestCase):
    """The real protocol path: newline-delimited frames over a pipe."""

    def test_round_trip_frames(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(_layout.SKILL_ROOT)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["JOB_HUNTER_HOME"] = os.environ["JOB_HUNTER_HOME"]
        proc = subprocess.Popen(
            [sys.executable, "-m", "jobhunter.mcp_server"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=str(_layout.SKILL_ROOT), env=env, text=True, encoding="utf-8")
        try:
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2024-11-05"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "demo_profile", "arguments": {"kind": "campus"}}},
            ]
            stdout, stderr = proc.communicate(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in requests) + "not-json\n",
                timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
        frames = [json.loads(line) for line in stdout.splitlines() if line.strip()]
        self.assertEqual(frames[0]["result"]["serverInfo"]["name"], "jobhunter")
        self.assertEqual(len(frames[1]["result"]["tools"]), 23)
        profile = json.loads(frames[2]["result"]["content"][0]["text"])["profile"]
        self.assertEqual(profile["basic"]["name"], "林晓")
        self.assertEqual(profile["job_search"]["type"], "campus")
        self.assertEqual(frames[3]["error"]["code"], -32700)
        self.assertIn("MCP server", stderr)
        for line in stdout.splitlines():
            if line.strip():
                json.loads(line)

    def test_cli_entry_matches_version(self):
        env = os.environ.copy()
        env["PYTHONPATH"] = str(_layout.SKILL_ROOT)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run([sys.executable, "-m", "jobhunter", "--version"],
                              cwd=str(_layout.SKILL_ROOT), env=env, capture_output=True,
                              text=True, encoding="utf-8", timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("jobhunter %s" % __version__, proc.stdout)


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# no logging. The subprocess test is intentional: testing only handle_request() in
# process would miss stdout framing regressions, which are fatal for a stdio MCP
# server. Assertions read raw stdout lines so a stray print is caught as parse noise.
