# -*- coding: utf-8 -*-
"""Application tracker: records, statuses, due/stale views, stats and CSV."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import _layout  # noqa: F401  (bootstrap)

from jobhunter.tracker import (add_application, demo_board, due, empty_board, export_csv,
                               find, load_board, render_board, render_due, save_board,
                               set_interview, stale, stats, update_status)
from jobhunter.util import add_days, today_iso

JOB = {"id": "j-1", "title": "产品经理", "company": "示例科技", "location": "上海",
       "salary_text": "25-35K·14薪", "url": "https://example.com/j/1",
       "source": "演示", "company_type": "private"}


class TestRecords(unittest.TestCase):
    def setUp(self):
        self.board = empty_board()

    def test_empty_board_shape(self):
        self.assertEqual(self.board["applications"], [])
        self.assertEqual(self.board["version"], 1)

    def test_add_records_job_fields_and_defaults(self):
        app = add_application(self.board, JOB, status="applied")
        self.assertEqual(app["title"], "产品经理")
        self.assertEqual(app["company"], "示例科技")
        self.assertEqual(app["status"], "applied")
        self.assertEqual(app["applied_at"], today_iso())
        self.assertEqual(app["next_action_at"], add_days(today_iso(), 3))
        self.assertIn("简历已被查看", app["next_action"])
        self.assertEqual(len(app["history"]), 1)

    def test_add_rejects_duplicates_and_empty_jobs(self):
        add_application(self.board, JOB)
        with self.assertRaises(ValueError):
            add_application(self.board, JOB)
        with self.assertRaises(ValueError):
            add_application(self.board, {"title": "", "company": ""})
        with self.assertRaises(ValueError):
            add_application(self.board, JOB, status="unknown")

    def test_find_returns_none_for_missing(self):
        self.assertIsNone(find(self.board, "nope"))

    def test_update_status_history_and_closed_clears_followup(self):
        app = add_application(self.board, JOB, status="saved")
        update_status(self.board, app["id"], "applied", note="已投")
        self.assertEqual(app["status"], "applied")
        self.assertEqual(app["applied_at"], today_iso())
        self.assertEqual(len(app["history"]), 2)
        update_status(self.board, app["id"], "rejected", note="未通过")
        self.assertEqual(app["next_action_at"], "")
        self.assertEqual(app["next_action"], "")
        with self.assertRaises(ValueError):
            update_status(self.board, app["id"], "invalid")
        with self.assertRaises(KeyError):
            update_status(self.board, "missing", "applied")

    def test_set_interview(self):
        app = add_application(self.board, JOB)
        set_interview(self.board, app["id"], "2026-12-01 14:00", note="一面")
        self.assertEqual(app["status"], "interview")
        self.assertEqual(app["interview_at"], "2026-12-01 14:00")
        self.assertEqual(app["next_action_at"], "2026-12-02")
        self.assertIn("面试复盘", app["next_action"])
        self.assertEqual(app["history"][-1]["status"], "interview")

    def test_board_roundtrip_outside_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "board.json"
            add_application(self.board, JOB)
            save_board(self.board, path)
            loaded = load_board(path)
            self.assertEqual(len(loaded["applications"]), 1)
            self.assertEqual(loaded["applications"][0]["company"], "示例科技")

    def test_missing_board_file_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            board = load_board(Path(tmp) / "absent.json")
            self.assertEqual(board["applications"], [])


class TestViews(unittest.TestCase):
    def setUp(self):
        self.board = empty_board()
        self.board["applications"] = [
            {"id": "a", "company": "B公司", "title": "岗位1", "status": "applied",
             "next_action_at": "2026-11-10", "next_action": "跟进"},
            {"id": "b", "company": "A公司", "title": "岗位2", "status": "interview",
             "next_action_at": "2026-11-12", "next_action": "准备"},
            {"id": "c", "company": "C公司", "title": "岗位3", "status": "rejected",
             "next_action_at": "2026-11-01"},
            {"id": "d", "company": "D公司", "title": "岗位4", "status": "applied",
             "next_action_at": "2026-11-20", "next_action": "等待"},
        ]

    def test_due_sorted_by_overdue_and_skips_closed(self):
        rows = due(self.board, today="2026-11-12")
        self.assertEqual([x["id"] for x in rows], ["a", "b"])
        self.assertEqual([x["overdue_days"] for x in rows], [2, 0])

    def test_stale_only_applied_or_screening(self):
        board = empty_board()
        board["applications"] = [
            {"id": "a", "company": "A", "status": "applied", "applied_at": "2026-11-01"},
            {"id": "b", "company": "B", "status": "screening", "applied_at": "2026-11-10"},
            {"id": "c", "company": "C", "status": "interview", "applied_at": "2026-10-01"},
            {"id": "d", "company": "D", "status": "applied", "created_at": "2026-10-20T09:00:00"},
        ]
        rows = stale(board, days=7, today="2026-11-12")
        self.assertEqual([x["id"] for x in rows], ["d", "a"])
        self.assertEqual([x["silent_days"] for x in rows], [23, 11])

    def test_stats_rates(self):
        board = empty_board()
        board["applications"] = [
            {"id": "1", "status": "saved"},
            {"id": "2", "status": "applied"},
            {"id": "3", "status": "screening"},
            {"id": "4", "status": "interview"},
            {"id": "5", "status": "offer"},
            {"id": "6", "status": "rejected"},
        ]
        s = stats(board)
        self.assertEqual(s["total"], 6)
        self.assertEqual(s["active"], 5)
        self.assertEqual(s["applied"], 5)
        self.assertEqual(s["interviews"], 2)
        self.assertEqual(s["offers"], 1)
        self.assertEqual(s["interview_rate"], 40.0)
        self.assertEqual(s["response_rate"], 60.0)
        self.assertEqual(s["offer_rate"], 20.0)
        self.assertEqual(s["by_status"]["saved"], 1)

    def test_empty_stats_have_zero_rates(self):
        s = stats(empty_board())
        self.assertEqual(s["interview_rate"], 0.0)
        self.assertEqual(s["total"], 0)

    def test_render_board(self):
        text = render_board(self.board)
        self.assertIn("## 投递看板", text)
        self.assertIn("已投递", text)
        self.assertIn("面试中", text)
        inactive = render_board(self.board, only_active=True)
        self.assertNotIn("C公司", inactive)
        self.assertIn("A公司", inactive)

    def test_render_empty_board(self):
        self.assertIn("暂无记录", render_board(empty_board()))

    def test_render_due(self):
        text = render_due(self.board, today="2026-11-12")
        self.assertIn("B公司", text)
        self.assertIn("逾期 2 天", text)
        self.assertIn("没有到期", render_due(empty_board(), today="2026-11-12"))


class TestExport(unittest.TestCase):
    def test_csv_is_excel_friendly(self):
        board = empty_board()
        add_application(board, JOB, status="applied")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "board.csv"
            export_csv(board, path)
            text = path.read_text(encoding="utf-8-sig")
        self.assertIn("company,title,location", text)
        self.assertIn("示例科技", text)
        self.assertIn("已投递", text)

    def test_demo_board_has_two_records(self):
        board = demo_board()
        self.assertEqual(len(board["applications"]), 2)
        self.assertEqual({x["status"] for x in board["applications"]}, {"applied", "interview"})


if __name__ == "__main__":
    unittest.main()


# LOGGING_AND_COMMENTS_DECISIONS
# Tests use explicit dates for due/stale so the suite is deterministic; board files
# are written to TemporaryDirectory outside the package. No logging in tests.
