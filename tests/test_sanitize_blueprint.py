import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from sanitize_blueprint import REDACTED, leftovers, sanitize  # noqa: E402

SAMPLE = {
    "name": "Email content assistant",
    "flow": [
        {
            "id": 1,
            "module": "gateway:CustomMailHook",
            "parameters": {"hook": 123456, "maxResults": 1},
            "metadata": {"restore": {"hook": {"label": "inbox@hook.us1.make.com"}}},
        },
        {
            "id": 2,
            "module": "openai-gpt-3:CreateCompletion",
            "parameters": {"__IMTCONN__": 98765},
            "mapper": {
                "assistantId": "asst_AbCdEf1234567890",
                "message": "{{1.text}}",
                "instructions": "Reply to someone@example.com with an outline.",
            },
        },
        {
            "id": 3,
            "module": "google-sheets:addRow",
            "mapper": {
                "spreadsheetId": "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abc",
                "values": {"0": "{{1.sender.address}}"},
            },
        },
        {
            "id": 4,
            "module": "http:ActionSendData",
            "mapper": {
                "url": "https://hook.us1.make.com/abc123def456",
                "data": '{\n    "scenario_id": "1234567"\n}',
            },
        },
        {
            "id": 5,
            "module": "notion:createAPage",
            "mapper": {
                "database": "{{0.databaseId}}",
                "fields": {"rel": ["22c1fbff-7e98-47a3-b8a6-c3460098a1d1"]},
                "sharedDrive": "0AbCdEfGhIjKlMnOpQr",
                "note": "Drive 0AbCdEfGhIjKlMnOpQr holds the tracker",
            },
        },
    ],
}


class SanitizeTests(unittest.TestCase):
    def setUp(self):
        self.report = []
        self.cleaned = sanitize(SAMPLE, report=self.report)
        self.text = json.dumps(self.cleaned)

    def test_removes_secrets(self):
        for secret in (
            "asst_AbCdEf1234567890",
            "someone@example.com",
            "inbox@hook.us1.make.com",
            "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abc",
            "hook.us1.make.com/abc123",
            "98765",
            "123456",
            "1234567",
            "22c1fbff-7e98-47a3-b8a6-c3460098a1d1",
            "0AbCdEfGhIjKlMnOpQr",
        ):
            self.assertNotIn(secret, self.text)
        self.assertEqual(leftovers(self.cleaned), [])

    def test_keeps_workflow_logic(self):
        self.assertIn("{{1.text}}", self.text)
        self.assertIn("{{1.sender.address}}", self.text)
        self.assertIn("openai-gpt-3:CreateCompletion", self.text)
        self.assertEqual(self.cleaned["flow"][0]["parameters"]["maxResults"], 1)

    def test_keeps_mapped_notion_database(self):
        self.assertEqual(self.cleaned["flow"][4]["mapper"]["database"], "{{0.databaseId}}")

    def test_leftover_check_catches_new_id_types(self):
        dirty = {"a": "22c1fbff-7e98-47a3-b8a6-c3460098a1d1", "b": "0AbCdEfGhIjKlMnOpQr"}
        self.assertEqual(set(leftovers(dirty)), {"uuid", "google shared drive id"})

    def test_reports_every_change(self):
        self.assertGreaterEqual(len(self.report), 6)
        self.assertTrue(any("assistantId" in line for line in self.report))

    def test_does_not_mutate_input(self):
        self.assertEqual(SAMPLE["flow"][1]["mapper"]["assistantId"], "asst_AbCdEf1234567890")

    def test_cli_round_trip(self):
        script = os.path.join(os.path.dirname(__file__), "..", "scripts", "sanitize_blueprint.py")
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = os.path.join(tmp, "in.json"), os.path.join(tmp, "out.json")
            with open(src, "w") as fh:
                json.dump(SAMPLE, fh)
            result = subprocess.run([sys.executable, script, src, dst], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(dst) as fh:
                self.assertIn(REDACTED, fh.read())


if __name__ == "__main__":
    unittest.main()
