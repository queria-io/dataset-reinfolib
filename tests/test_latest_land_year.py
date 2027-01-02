"""地価の最新年の判定のテスト。API の代わりに、手元の HTTP サーバーが応答を返す。

実行: uv run python -m unittest discover -s tests
(shared/ に dataset-shared を置いておく。README の「更新」)
"""

import json
import sys
import threading
import unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

import requests
from reinfolib import ReinfolibClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402


class LatestLandYearTest(unittest.TestCase):
    def latest(self, status, features=()):
        """2027 年を指定した要求に status と features を返す API で、最新年を調べる。"""

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                year = parse_qs(urlparse(self.path).query)["year"][0]
                assert year == "2027", year
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps({"features": list(features)}).encode())

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        today = mock.Mock(wraps=date)
        today.today.return_value = date(2027, 1, 1)
        with (
            mock.patch("reinfolib.client.BASE_URL", f"http://127.0.0.1:{server.server_port}"),
            mock.patch.object(main, "date", today),
            ReinfolibClient("key") as client,
        ):
            return main._latest_land_year(client)

    def test_the_year_before_when_the_api_refuses_the_unpublished_year(self):
        self.assertEqual(self.latest(400), 2026)

    def test_the_year_before_when_the_unpublished_year_is_empty(self):
        self.assertEqual(self.latest(200), 2026)

    def test_this_year_once_it_is_published(self):
        self.assertEqual(self.latest(200, [{"type": "Feature"}]), 2027)

    def test_other_errors_stop_the_build(self):
        with self.assertRaises(requests.HTTPError):
            self.latest(401)


if __name__ == "__main__":
    unittest.main()
