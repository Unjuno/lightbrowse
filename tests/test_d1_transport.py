import threading
import time
import unittest
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError

from lightbrowse.d1_transport import D1SystemOneClient, _read_d1_response_before_deadline



class D1TransportTests(unittest.TestCase):

    def test_d1_client_rejects_non_loopback_and_malformed_endpoints(self):
        invalid_endpoints = (
            "https://127.0.0.1:9932/v1/systemone",
            "http://localhost.attacker.example:9932/v1/systemone",
            "http://127.0.0.1.attacker.example:9932/v1/systemone",
            "http://user@127.0.0.1:9932/v1/systemone",
            "http://127.0.0.1:9932/v1/other",
            "http://127.0.0.1:9932/v1/systemone?redirect=https://example.com",
        )
        for endpoint in invalid_endpoints:
            with self.subTest(endpoint=endpoint):
                with self.assertRaisesRegex(ValueError, "local /v1/systemone"):
                    D1SystemOneClient(endpoint)

    def test_d1_client_accepts_only_supported_loopback_systemone_urls(self):
        for endpoint in (
            "http://127.0.0.1:9932/v1/systemone",
            "http://localhost:55218/v1/systemone/",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(D1SystemOneClient(endpoint).endpoint, endpoint.replace("localhost", "127.0.0.1"))

    def test_http_error_omits_private_response_body(self):
        client = D1SystemOneClient()
        response = BytesIO(b"private-request-content")
        error = HTTPError(client.endpoint, 400, "Bad request", {}, response)
        with patch("lightbrowse.d1_transport.local_d1_opener") as opener:
            opener.return_value.open.side_effect = error
            with self.assertRaisesRegex(RuntimeError, "^D1 local server returned HTTP 400$"):
                client.request({})
        self.assertTrue(response.closed)

    def test_http_error_reports_only_numeric_batch_diagnostics(self):
        client = D1SystemOneClient()
        response = BytesIO(
            b'{"error":"Private page text: secret marker. Prompt has 4,525 input tokens; n_batch is 4,096."}'
        )
        error = HTTPError(client.endpoint, 500, "Server error", {}, response)
        with patch("lightbrowse.d1_transport.local_d1_opener") as opener:
            opener.return_value.open.side_effect = error
            with self.assertRaises(RuntimeError) as caught:
                client.request({"private_test_marker": "secret marker"})
        self.assertIn("HTTP 500", str(caught.exception))
        self.assertIn("input_tokens=4525, batch_limit=4096", str(caught.exception))
        self.assertNotIn("secret marker", str(caught.exception))
        self.assertTrue(response.closed)

    def test_d1_response_read_uses_total_deadline_even_if_chunks_keep_arriving(self):
        class StreamingResponse:
            def __init__(self):
                self.chunks = [b"{", b'"answer":', b'1}', b""]

            def read1(self, _size):
                return self.chunks.pop(0)

        with patch(
            "lightbrowse.d1_transport.time.monotonic",
            side_effect=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9],
        ):
            result = _read_d1_response_before_deadline(StreamingResponse(), 2.0)

        self.assertEqual(result, b'{"answer":1}')

    def test_d1_response_read_rejects_continuous_chunks_after_total_deadline(self):
        class StreamingResponse:
            def read1(self, _size):
                return b"x"

        with patch("lightbrowse.d1_transport.time.monotonic", side_effect=[0.0, 0.6, 1.1]):
            with self.assertRaisesRegex(TimeoutError, "total deadline"):
                _read_d1_response_before_deadline(StreamingResponse(), 1.0)

    def test_d1_response_read_rejects_oversized_response(self):
        class StreamingResponse:
            def __init__(self):
                self.chunks = [b"123", b""]

            def read1(self, _size):
                return self.chunks.pop(0)

        with self.assertRaisesRegex(ValueError, "maximum allowed size"):
            _read_d1_response_before_deadline(StreamingResponse(), 1.0, max_bytes=2)

    def test_d1_client_does_not_follow_redirects_to_another_local_service(self):
        target_seen = threading.Event()

        class TargetHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                target_seen.set()
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        target_server = ThreadingHTTPServer(("127.0.0.1", 0), TargetHandler)

        class RedirectHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                # Consume the request body before closing the connection with
                # the redirect response. Otherwise Windows may abort the
                # client's in-flight body write before it can observe HTTP 302.
                body_length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(body_length)
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{target_server.server_port}/capture",
                )
                self.end_headers()

            def log_message(self, *_args):
                pass

        source_server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        servers = (target_server, source_server)
        threads = [
            threading.Thread(target=server.serve_forever, daemon=True)
            for server in servers
        ]
        for thread in threads:
            thread.start()
        try:
            endpoint = f"http://127.0.0.1:{source_server.server_port}/v1/systemone"
            with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
                D1SystemOneClient(endpoint).request({"private_test_marker": "do-not-forward"})
            self.assertFalse(target_seen.wait(0.1))
        finally:
            for server in servers:
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=1)

    def test_d1_client_total_deadline_stops_a_continuous_chunked_response(self):
        class StreamingHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                for chunk in (b'{"answers":', b'{"next_action":', b'{"choice":', b'"finish"}}}') * 3:
                    time.sleep(0.08)
                    try:
                        self.wfile.write(f"{len(chunk):X}\r\n".encode("ascii") + chunk + b"\r\n")
                        self.wfile.flush()
                    except OSError:
                        break

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), StreamingHandler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        started = time.monotonic()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/v1/systemone"
            with self.assertRaisesRegex(RuntimeError, "total deadline"):
                D1SystemOneClient(endpoint, timeout=0.2).request({"state": {}})
            self.assertLess(time.monotonic() - started, 1.5)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=1)
