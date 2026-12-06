import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app


class RentalTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = Path(directory.name) / "db.sqlite"
        previous = app.DATABASE
        app.DATABASE = self.database
        self.addCleanup(setattr, app, "DATABASE", previous)
        app.initialize()
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.request("/api/owners", {"name": "Demo owner"})
        for title, price, area in (("A", 120000, 35), ("B", 180000, 48), ("C", 260000, 70)):
            status, _ = self.request("/api/properties", {
                "title": title, "price": price, "area": area, "owner_id": 1
            })
            self.assertEqual(status, 201)

    def request(self, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        request = Request(self.url + path, data=body, headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=3)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def titles(self, query):
        status, rows = self.request("/api/properties?" + query)
        self.assertEqual(status, 200)
        return [row["title"] for row in rows]

    def test_price_inclusive(self):
        self.assertEqual(self.titles("min_price=120000&max_price=180000"), ["A", "B"])

    def test_area_inclusive(self):
        self.assertEqual(self.titles("min_area=48&max_area=70"), ["B", "C"])

    def test_combined_and_empty_search(self):
        self.assertEqual(self.titles("max_price=190000&min_area=48"), ["B"])
        self.assertEqual(self.titles("max_area=10"), [])

    def test_invalid_filters(self):
        for query in ("min_area=-1", "min_price=150&max_price=100", "min_area=no",
                      "district=x", "min_area=35&min_area=40", "min_area="):
            with self.subTest(query=query):
                self.assertEqual(self.request("/api/properties?" + query)[0], 400)

    def test_requests_and_foreign_keys(self):
        self.assertEqual(self.request("/api/requests", {"applicant": "Demo", "property_id": 99})[0], 409)
        self.assertEqual(self.request("/api/requests", {"applicant": "Demo", "property_id": 2})[0], 201)
        self.assertEqual(self.request("/api/requests")[1][0]["property"], "B")

    def test_health_failure_and_recovery(self):
        self.assertEqual(self.request("/health"), (200, {"status": "ok"}))
        with closing(app.connect()) as db:
            db.execute("ALTER TABLE requests RENAME TO unavailable")
        self.assertEqual(self.request("/health")[0], 503)
        with closing(app.connect()) as db:
            db.execute("ALTER TABLE unavailable RENAME TO requests")
        self.assertEqual(self.request("/health")[0], 200)

    def test_sql_dump_restore_and_reject_invalid_dump(self):
        self.request("/api/requests", {"applicant": "Before backup", "property_id": 2})
        env = dict(os.environ, DB_PATH=str(self.database))
        tool = [sys.executable, str(app.ROOT / "dbtool.py")]
        snapshot = subprocess.check_output([*tool, "dump"], env=env)
        self.request("/api/requests", {"applicant": "After backup", "property_id": 1})
        failed = subprocess.run([*tool, "restore"], input=b"SELECT error;", env=env, capture_output=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(len(self.request("/api/requests")[1]), 2)
        result = subprocess.check_output([*tool, "restore"], input=snapshot, env=env, text=False)
        print(result.decode().strip(), flush=True)
        self.assertEqual([r["applicant"] for r in self.request("/api/requests")[1]], ["Before backup"])


if __name__ == "__main__":
    unittest.main()
