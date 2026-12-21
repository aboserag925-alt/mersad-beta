import io
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from urllib.parse import urlsplit

from demo_local import running_demo, verify_demo, call

class DemoTests(unittest.TestCase):
    def test_disposable_demo_ignores_live_environment(self):
        with patch.dict(os.environ,{"MERSAD_URL":"https://not-a-real-relay.ts.net",
                                   "MERSAD_READ_TOKEN":"r"*40,
                                   "MERSAD_WRITE_TOKEN":"w"*40,
                                   "MERSAD_DECISION_TOKEN":"d"*40}):
            with running_demo() as first:
                self.assertEqual(urlsplit(first["url"]).hostname,"127.0.0.1")
                self.assertNotEqual(first["read_token"],"r"*40)
                self.assertNotEqual(first["decision_token"],"d"*40)
                with redirect_stdout(io.StringIO()) as output:verify_demo(first)
                self.assertIn("PASS",output.getvalue())
            with running_demo() as second:
                self.assertNotEqual(first["read_token"],second["read_token"])
                self.assertNotEqual(first["decision_token"],second["decision_token"])
                self.assertEqual(len(call(second["base_url"],"/v1/pending",second["read_token"])[1]["events"]),3)
