import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import urlopen

from scripts.run_local_browser_evaluation import (
    initialize_public_scroll_position, load_local_start_page,
    load_public_start_page, serve_routes,
)


class EvaluationRouteFixtureTests(unittest.TestCase):
    def test_initial_public_scroll_position_is_applied_and_verified(self):
        browser = Mock()
        browser._run_js.side_effect = [True, True]
        with patch("scripts.run_local_browser_evaluation._wait_before_public_retry") as wait:
            initialize_public_scroll_position(browser, "bottom")

        self.assertIn(
            "document.documentElement.scrollHeight - window.innerHeight",
            browser._run_js.call_args_list[0].args[0],
        )
        self.assertIn(
            "document.documentElement.scrollHeight - window.innerHeight - window.scrollY <= 2",
            browser._run_js.call_args_list[1].args[0],
        )
        wait.assert_called_once_with(100)

    def test_initial_public_scroll_position_rejects_unverified_boundary(self):
        browser = Mock()
        browser._run_js.side_effect = [True, False]
        with patch("scripts.run_local_browser_evaluation._wait_before_public_retry"):
            with self.assertRaisesRegex(RuntimeError, "bottom"):
                initialize_public_scroll_position(browser, "bottom")

    def test_initial_public_scroll_position_rejects_unknown_direction(self):
        browser = Mock()
        with self.assertRaisesRegex(ValueError, "top or bottom"):
            initialize_public_scroll_position(browser, "middle")
        browser._run_js.assert_not_called()

    def test_public_start_page_retries_only_setup_failures_before_model_run(self):
        marker = object()
        with patch(
            "scripts.run_local_browser_evaluation.load_url",
            side_effect=[RuntimeError("Could not load evaluation starting page"), marker],
        ) as load, patch("scripts.run_local_browser_evaluation._wait_before_public_retry") as wait:
            observation, attempts = load_public_start_page(object(), "https://example.test/")

        self.assertIs(observation, marker)
        self.assertEqual(attempts, 2)
        self.assertEqual(load.call_count, 2)
        wait.assert_called_once_with()

    def test_public_start_page_keeps_failing_setup_as_an_error(self):
        with patch(
            "scripts.run_local_browser_evaluation.load_url",
            side_effect=RuntimeError("Could not load evaluation starting page"),
        ), patch("scripts.run_local_browser_evaluation._wait_before_public_retry") as wait:
            with self.assertRaisesRegex(RuntimeError, "after 3 attempts"):
                load_public_start_page(object(), "https://example.test/")

        self.assertEqual(wait.call_count, 2)

    def test_local_start_page_retries_only_before_model_run(self):
        marker = object()
        with patch(
            "scripts.run_local_browser_evaluation.load_url",
            side_effect=[RuntimeError("Could not load evaluation starting page"), marker],
        ) as load, patch("scripts.run_local_browser_evaluation._wait_before_public_retry") as wait:
            observation, attempts = load_local_start_page(object(), "http://127.0.0.1/start")

        self.assertIs(observation, marker)
        self.assertEqual(attempts, 2)
        self.assertEqual(load.call_count, 2)
        wait.assert_called_once_with()

    def test_local_start_page_fails_after_bounded_retries(self):
        with patch(
            "scripts.run_local_browser_evaluation.load_url",
            side_effect=RuntimeError("Could not load evaluation starting page"),
        ), patch("scripts.run_local_browser_evaluation._wait_before_public_retry") as wait:
            with self.assertRaisesRegex(RuntimeError, "after 3 attempts"):
                load_local_start_page(object(), "http://127.0.0.1/start")

        self.assertEqual(wait.call_count, 2)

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
