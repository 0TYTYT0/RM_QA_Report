import io
import json
import os
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import history_rmqa as history
import summarize_rmqa as summary


def fake_batch(client, payload, expected):
    records = json.loads(payload["messages"][1]["content"])["新增答疑"]
    items = [
        dict(id=r["id"], category="新增答疑", keywords=["测试"], summary="摘要",
             is_invalid=bool((r["answer"] or "").strip()) and int(r["id"]) % 5 == 0)
        for r in records
    ]
    return summary.validate_response({"items": items}, expected)


class HistoryTests(unittest.TestCase):
    def test_missing_and_bad_progress(self):
        with self.assertRaisesRegex(ValueError, "QA489"):
            history.history_batch({"490": {}}, 490)
        for value in (-1, 491, True, "490"):
            with self.assertRaises(ValueError):
                history.history_batch({}, value)

    def test_full_history(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            progress = root / history.PROGRESS.name
            progress.write_text('{"next_id": 490}', encoding="utf-8")
            output = root / "out"
            argv = ["summarize_rmqa.py", "--history", "--output-dir", str(output)]
            with (
                patch.object(history, "PROGRESS", progress),
                patch.object(sys, "argv", argv),
                patch.dict(os.environ, DASHSCOPE_API_KEY="test"),
                patch.object(summary, "OpenAI"),
                patch.object(summary, "request_batch", side_effect=fake_batch) as request,
                redirect_stdout(io.StringIO()),
            ):
                with patch.object(sys, "argv", argv + ["--export-requests"]):
                    summary.main()
                draft = output / progress.name
                self.assertFalse(draft.exists())
                request.assert_not_called()
                with patch.object(summary, "request_batch", side_effect=RuntimeError("模拟请求失败")):
                    with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        summary.main()
                self.assertFalse(draft.exists())
                self.assertEqual(json.loads(progress.read_text())["next_id"], 490)
                for high in range(490, 0, -30):
                    summary.main()
                    low = max(1, high - 29)
                    report, = output.glob(f"*-QA{low}-{high}.md")
                    text = report.read_text(encoding="utf-8")
                    self.assertIn("## 历史答疑", text)
                    self.assertNotIn("## 新增答疑", text)
                    ids = re.findall(r"^### QA([0-9]+) ", text, re.MULTILINE)
                    self.assertCountEqual(map(int, ids), range(low, high + 1))
                    changes = json.loads((output / "changes.json").read_text(encoding="utf-8"))
                    self.assertEqual([int(r["id"]) for r in changes["新增答疑"]], list(range(high, low - 1, -1)))
                    self.assertEqual(json.loads(progress.read_text())["next_id"], high)
                    self.assertEqual(json.loads(draft.read_text())["next_id"], low - 1)
                    draft.replace(progress)
                summary.main()
                self.assertFalse(draft.exists())
                self.assertEqual(request.call_count, 33)

                # 同一批数据走原来的增量入口，报告应保留日期文件名和新增答疑分组。
                normal = root / "normal"
                args = ["summarize_rmqa.py", "--changes", str(output / "changes.json"),
                        "--output-dir", str(normal), "--date", "2026-12-15"]
                with patch.object(sys, "argv", args):
                    summary.main()
                report = (normal / "2026-12-15.md").read_text(encoding="utf-8")
                self.assertIn("## 新增答疑", report)
                self.assertNotIn("历史回顾", report)
                self.assertFalse((normal / progress.name).exists())
