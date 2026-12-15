import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import feishu


@patch.dict(os.environ, FEISHU_ADMIN_OPEN_ID="ou_admin", clear=True)
@patch.object(feishu.Feishu, "get_token", return_value="token")
class FeishuTests(unittest.TestCase):
    def test_review_only_messages_admin(self, _token):
        url = "https://github.com/example/repo/pull/42"
        with TemporaryDirectory() as directory:
            report = Path(directory) / "2026-12-15-QA10-12.md"
            report.write_text("### QA12\n### #10\n### QA12\n", encoding="utf-8")
            with patch.object(sys, "argv", ["feishu.py", "--review-url", url, "--", str(report)]), \
                    patch.object(feishu.Feishu, "request") as request:
                feishu.main()

        request.assert_called_once()
        self.assertEqual(request.call_args.args, ("POST", "/im/v1/messages"))
        args = request.call_args.kwargs
        self.assertEqual(args["params"], {"receive_id_type": "open_id"})
        self.assertEqual(args["json"]["receive_id"], "ou_admin")
        card = json.loads(args["json"]["content"])
        message = card["body"]["elements"][0]["content"]
        self.assertIn("#10–#12（共 2 条）", message)
        self.assertIn(url, message)
        self.assertNotIn("已发布", message)

    @patch.dict(os.environ, DOC_DOMAIN="https://example.feishu.cn")
    def test_publish_still_messages_group(self, _token):
        client = feishu.Feishu()
        with patch.object(client, "create_document", return_value="doc"), \
                patch.object(client, "request") as request:
            client.publish_report(["oc_group"], "报告", "### QA10")
        args = request.call_args.kwargs
        self.assertEqual(args["params"], {"receive_id_type": "chat_id"})
        self.assertEqual(args["json"]["receive_id"], "oc_group")
        self.assertIn("https://example.feishu.cn/docx/doc", args["json"]["content"])
