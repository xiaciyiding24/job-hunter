# -*- coding: utf-8 -*-
"""ICS export: event selection, escaping, folding and file writing."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from jobhunter.calendar import build_calendar
from jobhunter.tracker import add_application, empty_board


def _board():
    board = empty_board()
    app = add_application(board, {
        "company": "示例公司", "title": "产品经理", "location": "上海",
        "salary": "25-35K", "url": "https://example.com/job/1",
    }, status="interview")
    app["interview_at"] = "2026-12-05 14:00"
    app["next_action"] = "准备案例"
    app["next_action_at"] = "2026-12-04"
    add_application(board, {
        "company": "已拒公司", "title": "数据分析师",
    }, status="rejected")["next_action_at"] = "2026-12-06"
    add_application(board, {
        "company": "待办公司", "title": "运营",
    }, status="applied")["next_action_at"] = "2026-12-08"
    return board


class TestCalendar(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="jobhunter-cal-"))
        self.path = self.dir / "board.ics"

    def test_events_and_file(self):
        result = build_calendar(_board(), self.path)
        self.assertEqual(result["events"], 3)
        self.assertEqual(result["interviews"], 1)
        self.assertEqual(result["followups"], 2)
        raw = self.path.read_bytes()
        self.assertTrue(raw.startswith(b"BEGIN:VCALENDAR\r\n"))
        self.assertIn(b"\r\nBEGIN:VEVENT\r\n", raw)
        self.assertNotIn(b"\r\r\n", raw)
        self.assertIn(b"SUMMARY:", raw)
        self.assertIn("示例公司".encode("utf-8"), raw)

    def test_status_filtering(self):
        result = build_calendar(_board(), self.path, include_interviews=False)
        self.assertEqual(result["interviews"], 0)
        result = build_calendar(_board(), self.path, include_followups=False)
        self.assertEqual(result["followups"], 0)
        result = build_calendar(_board(), self.path, include_followups=False,
                                include_interviews=False)
        self.assertEqual(result["events"], 0)
        self.assertIn("BEGIN:VCALENDAR", result["content"])

    def test_escaping_and_folding(self):
        board = empty_board()
        app = add_application(board, {
            "company": "很长很长的公司名称" * 8, "title": "岗位;含,特殊\\字符",
        }, status="interview")
        app["interview_at"] = "2026-12-05"
        result = build_calendar(board, self.path)
        self.assertIn("岗位\\;含\\,特殊\\\\字符", result["content"])
        long_lines = [line for line in result["content"].split("\r\n")
                      if len(line.encode("utf-8")) > 75]
        self.assertEqual(long_lines, [])
        self.assertIn("\r\n ", result["content"])

    def test_invalid_dates_are_skipped(self):
        board = empty_board()
        app = add_application(board, {"company": "A", "title": "B"}, status="interview")
        app["interview_at"] = "下周"
        result = build_calendar(board, self.path, include_followups=False)
        self.assertEqual(result["events"], 0)

    def test_default_path_and_markdown(self):
        result = build_calendar(_board(), self.path)
        self.assertIn("## 日历导出", result["markdown"])
        self.assertIn("| 日期 | 类型 | 事件 |", result["markdown"])
        self.assertIn("本地文件", result["notice"])

    def test_uid_is_stable(self):
        first = build_calendar(_board(), self.path)["content"]
        second = build_calendar(_board(), self.path)["content"]
        uids = [line for line in first.split("\r\n") if line.startswith("UID:")]
        self.assertEqual(uids, [line for line in second.split("\r\n")
                                if line.startswith("UID:")])


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# No logging. Temporary directories isolate generated .ics files, and the tests
# assert raw bytes so Windows newline translation and RFC 5545 folding cannot pass
# silently. Invalid dates are expected to be skipped rather than guessed.

