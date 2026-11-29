import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from scripts.run_local_browser_evaluation import serve_routes


class EvaluationRouteFixtureTests(unittest.TestCase):
    def test_serves_declared_local_pages_and_rejects_unknown_routes(self):
        server = serve_routes({
            "/start": "<title>Start</title>",
            "/wrong": "<title>Wrong</title>",
        })
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(origin + "/start", timeout=2) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b"<title>Start</title>", response.read())
            with urlopen(origin + "/wrong", timeout=2) as response:
                self.assertIn(b"<title>Wrong</title>", response.read())
            with self.assertRaises(HTTPError) as error:
                urlopen(origin + "/undeclared", timeout=2)
            self.assertEqual(error.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
