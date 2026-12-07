import base64
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import socket
import time
import unittest
import wave
import threading
from unittest.mock import Mock, patch

from huggingface_hub.errors import LocalEntryNotFoundError

from PySide6.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer, QUrl
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.goal_contracts import ContractGoalVerifier, GoalCondition, GoalContract
from lightbrowse.live_goal_verifier import LiveGoalVerifier
from lightbrowse.d1_decision import build_systemone_request
from lightbrowse.qt_browser import QtBrowser, _image_has_visual_content, create_off_the_record_profile
from lightbrowse.app import (
    AUTO_MICROPHONE_DECISION_CONTEXT,
    LightbrowseWindow,
    _BridgeRequest,
    _open_source_notices_text,
)
from lightbrowse.speech import ASRResult


def _dispose_test_view(view: QWebEngineView) -> None:
    """Release the page/profile and drain deferred Qt deletion before the next test."""
    try:
        view.stop()
        view.close()
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        QTest.qWait(25)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        if app is not None:
            app.processEvents()
    except RuntimeError:
        # A test may already have deleted the wrapper during a shutdown path.
        pass


class QtBrowserIntegrationTests(unittest.TestCase):
    def test_youtube_result_captures_video_id_only_in_internal_observation(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Video results</title>
            <a href="https://www.youtube.com/watch?v=abc123_XYZ">Requested video</a>""",
            QUrl("https://www.youtube.com/results?search_query=video"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        observation = self.browser.observe()
        candidate = next(
            item_id for item_id, description in observation.candidate_descriptions.items()
            if "Requested video" in description
        )

        self.assertEqual(observation.candidate_video_ids[candidate], "abc123_XYZ")
        self.assertEqual(observation.candidate_link_paths[candidate], "/watch")
        self.assertNotIn("abc123_XYZ", observation.candidate_descriptions[candidate])

    def test_named_offscreen_same_origin_link_is_offered_and_scrolls_before_fresh_click(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Library index</title>
            <main style="height:2200px"><a href="/heapq.html" style="position:absolute;top:1800px">
              heapq — Heap queue algorithm</a></main>""",
            QUrl("https://python-fixture.invalid/3/library/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        initial = self.browser.observe(matched_link_terms=("heapq",))
        offscreen_id = next(
            candidate for candidate, description in initial.candidate_descriptions.items()
            if "heapq" in description.casefold() and initial.candidate_visible.get(candidate) is False
        )
        repeated = self.browser.observe(matched_link_terms=("heapq",))
        repeated_id = next(
            candidate for candidate, description in repeated.candidate_descriptions.items()
            if "heapq" in description.casefold() and repeated.candidate_visible.get(candidate) is False
        )

        self.assertNotEqual(offscreen_id, repeated_id)
        scrolled = self.browser.execute(Action("click", repeated.observation_id, repeated_id), repeated)

        self.assertTrue(scrolled.success)
        self.assertIn("observe again", scrolled.message)
        self.assertEqual(self.view.url().path(), "/3/library/")
        fresh = self.browser.observe(matched_link_terms=("heapq",))
        self.assertTrue(any(
            "heapq" in fresh.candidate_descriptions.get(candidate, "").casefold()
            and fresh.candidate_visible.get(candidate) is True
            for candidate in fresh.candidates
        ))

    def test_offscreen_link_ranking_keeps_exact_name_ahead_of_common_title_terms(self):
        links = "".join(
            f"<a href='/module{index}.html' style='position:absolute;top:{1200 + index * 200}px'>"
            f"file utilities {index}</a>"
            for index in range(12)
        )
        links += "<a href='/csv.html' style='position:absolute;top:5000px'>csv — CSV File Reading and Writing</a>"
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            f"<!doctype html><title>Standard library index</title><main style='height:6200px'>{links}</main>",
            QUrl("https://python-fixture.invalid/3/library/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        observation = self.browser.observe(
            matched_link_terms=("csv", "csv", "file", "reading", "and", "writing")
        )

        self.assertTrue(any(
            "csv file reading and writing" in description.casefold()
            for description in observation.candidate_descriptions.values()
        ))

    def test_named_page_observation_can_read_only_searchbox_values_without_form_values(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Search value fixture</title>
            <form action="/search"><input type="search" aria-label="Quick search" value="heapq"></form>
            <input type="email" aria-label="Private email" value="person@example.invalid">
            <input type="password" aria-label="Password" value="secret-value">""",
            QUrl("https://search-fixture.invalid/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        observation = self.browser.observe(include_search_values=True)
        search_id = next(
            target for target, description in observation.candidate_descriptions.items()
            if description == "searchbox Quick search"
        )

        self.assertEqual(observation.form_values, {search_id: "heapq"})
        self.assertEqual(observation.candidate_search_same_origin.get(search_id), True)
        self.assertNotIn("person@example.invalid", observation.form_values.values())
        self.assertNotIn("secret-value", observation.form_values.values())
        self.assertNotIn("heapq", observation.dom_summary)

    def test_same_origin_link_destination_path_is_available_to_decision_model(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Link destination fixture</title>
            <a href='/tutorial/errors.html'>Errors and Exceptions</a>
            <a href='https://other.invalid/private-path'>External link</a>""",
            QUrl("https://docs-fixture.invalid/tutorial/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        observation = self.browser.observe()
        same_origin = next(
            target for target, description in observation.candidate_descriptions.items()
            if "Errors and Exceptions" in description
        )
        external = next(
            target for target, description in observation.candidate_descriptions.items()
            if "External link" in description
        )

        self.assertIn("destination=/tutorial/errors.html", observation.candidate_descriptions[same_origin])
        self.assertNotIn("private-path", observation.candidate_descriptions[external])

    def test_search_observation_marks_cross_origin_form_without_revealing_values(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>External search fixture</title>
            <form action="https://www.google.com/search"><input type="search" aria-label="Quick search" value="private query"></form>""",
            QUrl("https://search-fixture.invalid/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        observation = self.browser.observe(include_search_values=True)
        target = next(
            candidate for candidate, description in observation.candidate_descriptions.items()
            if description == "searchbox Quick search"
        )

        self.assertEqual(observation.candidate_search_same_origin.get(target), False)
        self.assertEqual(observation.form_values.get(target), "private query")
        self.assertNotIn("private query", observation.dom_summary)

    def test_about_blank_can_be_opened_as_an_offline_url(self):
        observation = self.browser.observe()

        result = self.browser.execute(
            Action("navigate", observation.observation_id,
                   parameters={"destination": "about:blank", "mode": "url"}),
            observation,
        )

        self.assertTrue(result.success)
        self.assertEqual(self.view.url().toString(), "about:blank")

    def test_submit_search_requires_exact_visible_focused_query(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Search submit fixture</title>
            <form role="search" onsubmit="event.preventDefault(); document.body.dataset.submitted=document.querySelector('input').value">
              <input type="search" aria-label="Search"><button type="submit">Search</button>
            </form>""",
            QUrl("https://www.youtube.com/results?search_query=Sintel"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)
        self.browser._run_js("(() => { document.querySelector('input').value='Sintel'; document.querySelector('input').focus(); return true; })()", 3000)
        observation = self.browser.observe()
        target = observation.focused_candidate
        self.assertIsNotNone(target)
        self.assertEqual(observation.candidate_roles.get(target), "searchbox")

        result = self.browser.execute(
            Action("submit_search", observation.observation_id, target, {"query": "Sintel"}),
            observation,
        )

        self.assertTrue(result.success)
        self.assertEqual(self.browser._run_js("document.body.dataset.submitted", 3000), "Sintel")

    def test_automatic_microphone_context_matches_editable_transcript_flow(self):
        context = AUTO_MICROPHONE_DECISION_CONTEXT
        self.assertIn("editable transcript window", context)
        self.assertIn("user may have corrected it", context)
        self.assertIn("clear direct or goal-oriented browser request is actionable", context)
        self.assertIn("ask_user when intent cannot be determined", context)
        self.assertIn("A bare phrase or statement is not a browser request", context)
        self.assertIn("\u672d\u5e4c\u30b9\u30af\u30fc\u30ea\u30f3\u30b0\u3078\u884c\u304f", context)

    def test_reload_verifier_observes_a_second_successful_http_load(self):
        visits = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/report":
                    self.send_error(404)
                    return
                visits.append(self.path)
                body = f"<title>Report visit {len(visits)}</title>".encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        observation = self.browser.observe()
        url = f"http://127.0.0.1:{server.server_port}/report"
        self.assertTrue(self.browser.execute(Action("navigate", observation.observation_id,
            parameters={"destination": url, "mode": "url"}), observation).success)
        before = self.browser.observe()
        self.assertEqual(before.title, "Report visit 1")
        goal = "このページをもう一度読み込んで"
        verifier = LiveGoalVerifier()
        self.assertFalse(verifier.check(goal, before).achieved)

        self.assertTrue(self.browser.execute(Action("reload", before.observation_id), before).success)
        after = self.browser.observe()

        self.assertEqual(after.title, "Report visit 2")
        self.assertEqual(visits, ["/report", "/report"])
        self.assertTrue(verifier.check(goal, after).achieved)

    def test_navigation_waits_for_delayed_dynamic_page_content(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b"""<!doctype html><title>Dynamic result</title><main>Loading</main>
                    <script>setTimeout(() => {
                      document.querySelector('main').innerHTML = '<a href="#result">Delayed result</a>';
                    }, 700);</script>"""
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        before = self.browser.observe()

        result = self.browser.execute(
            Action("navigate", before.observation_id, parameters={
                "destination": f"http://127.0.0.1:{server.server_port}/dynamic", "mode": "url",
            }),
            before,
        )

        self.assertTrue(result.success)
        self.assertEqual(
            self.browser._run_js("document.querySelector('main').textContent.trim()", 3000),
            "Delayed result",
        )

    def test_evaluation_start_page_waits_for_matching_webengine_load_attempt(self):
        from scripts.run_local_browser_evaluation import load_url, serve_routes

        server = serve_routes({"/ready": "<!doctype html><title>Ready</title><main>Fixture ready</main>"})
        try:
            load_url(self.browser, f"http://127.0.0.1:{server.server_port}/ready")
            observation = self.browser.observe()
        finally:
            server.shutdown()
            server.server_close()

        self.assertEqual(observation.title, "Ready")
        self.assertEqual(observation.url, f"http://127.0.0.1:{server.server_port}/ready")

    def test_wait_for_navigation_ignores_late_completion_while_new_load_is_active(self):
        from types import SimpleNamespace
        from lightbrowse.qt_browser import QtBrowser

        class Signal:
            def __init__(self):
                self.callbacks = []

            def connect(self, callback):
                self.callbacks.append(callback)

            def disconnect(self, callback):
                self.callbacks.remove(callback)

            def emit(self, *args):
                for callback in tuple(self.callbacks):
                    callback(*args)

        class Loop:
            def __init__(self):
                self.quit_count = 0

            def quit(self):
                self.quit_count += 1

            def exec(self):
                view.loadFinished.emit(True)

        view = SimpleNamespace(loadStarted=Signal(), loadFinished=Signal())
        page = SimpleNamespace(isLoading=lambda: True)
        view.page = lambda: page
        browser = SimpleNamespace(view=view, _load_attempt=2)
        loop = Loop()

        with patch("lightbrowse.qt_browser.QEventLoop", return_value=loop), \
             patch("lightbrowse.qt_browser.QTimer.singleShot"):
            QtBrowser._wait_for_navigation(browser, 100)

        self.assertEqual(loop.quit_count, 0)
        self.assertEqual(view.loadFinished.callbacks, [])

    def test_wait_action_waits_for_an_active_navigation_to_finish(self):
        request_started = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                request_started.set()
                time.sleep(2.0)
                body = b"<!doctype html><title>Wait result</title><main>Loaded</main>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                try:
                    self.wfile.write(body)
                except OSError:
                    pass

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.view.load(QUrl(f"http://127.0.0.1:{server.server_port}/slow"))
        request_deadline = time.monotonic() + 3
        while not request_started.is_set() and time.monotonic() < request_deadline:
            QTest.qWait(25)
        self.assertTrue(request_started.is_set())
        QTest.qWait(50)
        observation = self.browser.observe()
        self.assertTrue(observation.is_loading)

        result = self.browser.execute(
            Action("wait", observation.observation_id, parameters={"milliseconds": 100}), observation,
        )

        self.assertTrue(result.success)
        after = self.browser.observe()
        self.assertFalse(after.is_loading)
        self.assertEqual(after.title, "Wait result")

    def test_click_waits_for_delayed_navigation_start(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b"<!doctype html><title>Target</title><main>Arrived</main>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            f"""<!doctype html><title>Start</title>
            <a id='delayed' href='/target' onclick="setTimeout(() => location.href='/target', 250); return false">Go</a>""",
            QUrl(f"http://127.0.0.1:{server.server_port}/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)
        before = self.browser.observe()
        target_id = next(
            candidate for candidate, description in before.candidate_descriptions.items()
            if "Go" in description
        )

        result = self.browser.execute(Action("click", before.observation_id, target_id), before)

        self.assertTrue(result.success, result.message)
        self.assertTrue(
            self.browser.view.url().toString().endswith("/target"),
            self.browser.view.url().toString(),
        )

    def test_empty_search_form_submit_is_blocked_without_exposing_field_value(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Search fixture</title>
            <form role="search" action="/search" method="get">
              <input type="search" name="q" aria-label="Search">
              <button type="submit">Search</button>
            </form>""",
            QUrl("https://search-fixture.invalid/"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)
        observation = self.browser.observe()
        self.assertNotIn("button Search", "\n".join(observation.candidate_descriptions.values()))
        self.assertNotIn("formValue", observation.dom_summary)

        # A candidate observed while populated must still be revalidated at click time.
        self.browser._run_js("document.querySelector('input').value = 'Python'", 3000)
        populated_observation = self.browser.observe()
        search_button = next(
            target for target, description in populated_observation.candidate_descriptions.items()
            if "button Search" in description
        )
        self.browser._run_js("document.querySelector('input').value = ''", 3000)

        result = self.browser.execute(
            Action("click", populated_observation.observation_id, search_button), populated_observation
        )

        self.assertFalse(result.success)
        self.assertIn("search query is empty", result.message)
        self.assertEqual(self.view.url().toString(), "https://search-fixture.invalid/")

        self.browser._run_js("document.querySelector('input').value = 'Python'", 3000)
        coordinate_observation = self.browser.observe()
        coordinate_button = next(
            target for target, description in coordinate_observation.candidate_descriptions.items()
            if "button Search" in description
        )
        bounds = coordinate_observation.candidate_bounds[coordinate_button]
        self.browser._run_js("document.querySelector('input').value = ''", 3000)
        coordinate_result = self.browser.execute(
            Action("click", coordinate_observation.observation_id, parameters={
                "coordinate": {
                    "x": bounds[0] + bounds[2] / 2,
                    "y": bounds[1] + bounds[3] / 2,
                    "observation_id": coordinate_observation.observation_id,
                },
            }),
            coordinate_observation,
        )
        self.assertFalse(coordinate_result.success)
        self.assertIn("search query is empty", coordinate_result.message)

        self.browser._run_js("document.querySelector('input').value = 'Python'", 3000)
        filled = self.browser.observe()
        search_button = next(
            target for target, description in filled.candidate_descriptions.items()
            if "button Search" in description
        )
        submitted = self.browser.execute(Action("click", filled.observation_id, search_button), filled)

        self.assertTrue(submitted.success)
        self.assertIn("/search?q=Python", self.view.url().toString())

    def test_page_stability_timeout_does_not_replace_page_result(self):
        with patch.object(self.browser, "_run_js", side_effect=[
            True,
            TimeoutError("page JavaScript did not respond before timeout"),
            True,
        ]):
            self.browser._wait_for_page_stability(1000)

    def test_observation_retries_transient_javascript_snapshot_errors_twice(self):
        payload = {
            "url": self.view.url().toString(), "title": "Recovered observation",
            "width": 900, "height": 600, "scrollY": 0, "scrollHeight": 1800,
            "active": None, "selectedAll": False, "text": "fixture", "statusMessages": [],
            "formValues": {}, "candidates": [], "omitted": 0, "shadowScanLimited": False,
        }
        for transient_error in (
            TimeoutError("transient renderer delay"),
            ValueError("page JavaScript returned invalid JSON data"),
        ):
            with self.subTest(error=type(transient_error).__name__):
                with patch.object(self.browser, "_run_js", side_effect=[
                    transient_error, transient_error, payload,
                ]) as run_js:
                    observation = self.browser.observe()

                self.assertEqual(run_js.call_count, 3)
                self.assertEqual(observation.title, "Recovered observation")

    def test_observation_surfaces_persistent_javascript_snapshot_errors(self):
        error = ValueError("page JavaScript returned invalid JSON data")
        with patch.object(self.browser, "_run_js", side_effect=[error, error, error]) as run_js:
            with self.assertRaisesRegex(ValueError, "invalid JSON data"):
                self.browser.observe()

        self.assertEqual(run_js.call_count, 3)

    def test_exact_url_redirect_asks_for_confirmation(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/original":
                    self.send_response(302)
                    self.send_header("Location", "/canonical")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"<title>Canonical page</title>")

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        before = self.browser.observe()
        action = Action("navigate", before.observation_id, parameters={
            "destination": origin + "/original", "mode": "url",
        })
        self.assertTrue(self.browser.execute(action, before).success)
        after = self.browser.observe()
        self.assertEqual(after.url, origin + "/canonical")
        check = LiveGoalVerifier().check(f"Open {origin}/original", after)
        self.assertFalse(check.achieved)
        self.assertTrue(check.requires_user)

    def test_connection_failure_reports_a_general_error_without_the_url(self):
        with socket.socket() as unused_server:
            unused_server.bind(("127.0.0.1", 0))
            port = unused_server.getsockname()[1]
            before = self.browser.observe()
            action = Action("navigate", before.observation_id, parameters={
                "destination": f"http://127.0.0.1:{port}/private", "mode": "url",
            })
            self.browser.execute(action, before)
        after = self.browser.observe()
        self.assertTrue(after.page_load_failed)
        self.assertEqual(after.page_load_error, "Connection failed")

    def test_stop_verifier_observes_a_cancelled_http_load(self):
        received = threading.Event()
        release = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received.set()
                release.wait(10)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(release.set)

        self.browser.navigate(f"http://127.0.0.1:{server.server_port}/slow")
        for _ in range(100):
            if received.is_set():
                break
            QTest.qWait(20)
        self.assertTrue(received.is_set())
        before = self.browser.observe()
        self.assertTrue(before.is_loading)
        goal = "ページの読み込みを止めて"
        verifier = LiveGoalVerifier()
        self.assertFalse(verifier.check(goal, before).achieved)

        action = Action("stop_loading", before.observation_id)
        stale = replace(before, load_attempt=before.load_attempt - 1)
        self.assertFalse(self.browser.execute(action, stale).success)
        self.assertTrue(self.view.page().isLoading())

        stopped = self.browser.execute(action, before)
        self.assertTrue(stopped.success)
        self.assertTrue(stopped.state_changed)
        after = self.browser.observe()
        self.assertTrue(verifier.check(goal, after).achieved)
        self.assertFalse(self.browser.execute(Action("stop_loading", after.observation_id), after).success)

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.view = QWebEngineView()
        self.view.resize(900, 600)
        self.profile = create_off_the_record_profile(self.view)
        self.browser = QtBrowser(self.view, self.profile)
        self.view.show()
        self.view.raise_()
        self.view.activateWindow()
        loop = QEventLoop()
        self.view.loadFinished.connect(lambda _ok: loop.quit())
        self.view.setHtml(
            """<!doctype html><title>Lightbrowse fixture</title>
            <a id='downloads' href='#' onclick="document.body.dataset.clicked='yes';return false">Downloads</a>
            <input id='query' aria-label='Search query' placeholder='Search' value='private-value-sentinel'>
            <input id='password' type='password' value='never-capture-this'>
            <select id='kind' aria-label='Type'><option>Video</option><option>Article</option></select>
            <div id='notes' contenteditable='true' aria-label='Notes'>Initial note</div>
            <p id='status' role='status'>Ready</p>
            <video id='video' aria-label='Video controls' controls width='320' height='180'></video>
            <p>Local browser test page.</p>
            <style>body { min-height: 1800px; }</style>"""
        )
        QTimer.singleShot(5000, loop.quit)
        loop.exec()

    def test_microphone_disabled_startup_is_visibly_paused(self):
        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None

        self.assertEqual(window.listen_label.text(), "Microphone: paused")
        self.assertEqual(window.mic_button.text(), "Resume microphone")
        window.close()

    def test_normal_window_starts_on_offline_blank_page(self):
        with patch("lightbrowse.app._D1Server.ensure_running"):
            window = LightbrowseWindow(start_microphone=False)
            window._server.close = lambda: None
            self.app.processEvents()

            self.assertEqual(window.view.url().toString(), "about:blank")
            self.assertEqual(window.address.text(), "about:blank")
            with patch.object(window.browser, "navigate") as navigate:
                window.address.setText("about:blank")
                window._navigate_from_address()
                navigate.assert_called_once_with("about:blank", "url")
            window.close()

    def test_missing_models_show_setup_action_instead_of_permanent_loading_state(self):
        with patch(
            "lightbrowse.app._D1Server.ensure_running",
            side_effect=RuntimeError("D1 local files are missing: model.gguf"),
        ):
            window = LightbrowseWindow(start_microphone=False)
            window._server.close = lambda: None
            deadline = time.monotonic() + 3
            while window.model_label.text() == "D1: loading" and time.monotonic() < deadline:
                QTest.qWait(20)

            self.assertEqual(
                window.model_label.text(), "D1: unavailable; check local model setup"
            )
            self.assertTrue(window.setup_models_button.isEnabled())
            self.assertEqual(window.setup_models_button.text(), "Install local AI models")
            self.assertEqual(window.listen_label.text(), "Microphone: paused")
            self.assertEqual(window.view.url().toString(), "about:blank")
            window.close()

    def test_packaged_smoke_window_skips_models_microphone_and_network_start_page(self):
        with patch("lightbrowse.app._D1Server.ensure_running") as start_model:
            window = LightbrowseWindow(start_microphone=False, smoke_test=True)
            window._server.close = lambda: None
            self.app.processEvents()

            self.assertEqual(window.listen_label.text(), "Microphone: paused")
            self.assertEqual(window.view.url().toString(), "")
            start_model.assert_not_called()
            window.close()

    def test_open_source_notices_are_discoverable_and_identify_webengine_components(self):
        with patch("lightbrowse.app._D1Server.ensure_running"):
            window = LightbrowseWindow(start_microphone=False, smoke_test=True)
            window._server.close = lambda: None
            action = next(
                action for action in window.menuBar().actions()
                if action.text() == "Open-source notices"
            )
            notice, details = _open_source_notices_text(window.root / "licenses")
            self.assertIn("Qt WebEngine", notice)
            self.assertIn("Chromium", notice)
            self.assertIn("package license folder", details)
            self.assertIn("licenses", details)
            self.assertIn("LGPL", details)
            self.assertIn("CORRESPONDING-SOURCE.txt", details)
            self.assertIn("does not by itself satisfy all redistribution or relinking requirements", details)
            window.close()

    def test_microphone_input_can_be_selected_but_not_changed_while_listening(self):
        with patch("lightbrowse.app.available_input_devices", return_value=[
            (1, "USB Condenser Microphone — MME"),
            (26, "USB Condenser Microphone — WASAPI"),
        ]), patch("lightbrowse.app._D1Server.ensure_running"):
            window = LightbrowseWindow(start_microphone=False)
            window._server.close = lambda: None
            self.assertEqual(window.input_device_combo.count(), 3)
            self.assertIsNone(window.input_device_combo.itemData(0))
            self.assertEqual(window.input_device_combo.itemData(1), 1)
            self.assertEqual(window.input_device_combo.itemData(2), 26)

            window._on_microphone_status("listening (48000 Hz)")
            self.assertFalse(window.input_device_combo.isEnabled())
            window._on_microphone_status("paused")
            self.assertTrue(window.input_device_combo.isEnabled())
            self.assertEqual(window.mic_button.text(), "Resume microphone")
            window._on_microphone_status("unavailable")
            self.assertEqual(window.mic_button.text(), "Resume microphone")
            window.close()

    def test_selected_input_device_is_passed_to_microphone_listener(self):
        started = threading.Event()
        selected = []

        class FakeASR:
            def warm_up(self):
                pass

        class FakeListener:
            def __init__(
                self, _asr, _on_transcript, _on_status, _on_error, _on_level,
                *, input_device=None,
            ):
                selected.append(input_device)

            def start(self):
                started.set()

            def stop(self):
                pass

        with patch("lightbrowse.app.available_input_devices", return_value=[(26, "USB WASAPI")]), patch(
            "lightbrowse.app._D1Server.ensure_running"
        ), patch(
            "lightbrowse.app.ContinuousVoiceListener", FakeListener
        ):
            window = LightbrowseWindow(start_microphone=False)
            window._server.close = lambda: None
            window._asr = FakeASR()
            window.input_device_combo.setCurrentIndex(1)
            window._start_microphone()
            self.assertTrue(started.wait(1))
            self.assertEqual(selected, [26])
            window.close()

    def test_hands_free_asr_transcript_starts_d1_without_pressing_run(self):
        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        window._server_ready = True
        calls = []
        window._start_goal = lambda goal, *, automatic_microphone=False, input_audio_wav=None, input_language=None, input_alternative_transcript=None: calls.append(
            (goal, automatic_microphone, input_audio_wav, input_language)
        )

        audio = b"RIFFaudioWAVE"
        window._on_transcript(ASRResult("open Python Downloads", "en", 1.0, 0.2, -0.2, 0.02, audio))
        self.assertEqual(calls, [("open Python Downloads", True, audio, "en")])
        self.assertIn("no button needed", window.statusBar().currentMessage())

        window._on_transcript(ASRResult("cancel this", "ja", 1.0, 0.2, -0.2, 0.02, audio))
        window.cancel_pending_button.click()
        QTest.qWait(120)
        self.assertEqual(len(calls), 2)
        window.close()

    def test_conflicting_japanese_asr_is_sent_through_d1_intent_gate_first(self):
        window = LightbrowseWindow(start_microphone=False)
        self.addCleanup(window.close)
        window._server.close = lambda: None
        window._server_ready = True
        calls = []
        window._start_goal = lambda goal, *, automatic_microphone=False, input_audio_wav=None, input_language=None, input_requires_review=False, input_alternative_transcript=None: calls.append(
            (goal, automatic_microphone, input_audio_wav, input_language, input_requires_review)
        )
        recognized = "検索欄に電気予報と入力して"
        window._on_transcript(ASRResult(
            recognized, "ja", 0.98, 0.7, -0.2, 0.01, b"RIFFaudioWAVE", True
        ))

        self.assertEqual(window.transcript.text(), recognized)
        self.assertEqual(calls, [(recognized, True, b"RIFFaudioWAVE", "ja", True)])
        self.assertIn("checking", window.statusBar().currentMessage().casefold())

        window.transcript.setText("検索欄に天気予報と入力して")
        window.transcript.textEdited.emit(window.transcript.text())
        window.run_button.click()
        self.assertEqual(calls[-1], ("検索欄に天気予報と入力して", False, None, None, False))

    def test_new_transcript_during_active_task_is_queued_until_task_finishes(self):
        class FakeWorker:
            def __init__(self):
                self.running = True

            def isRunning(self):
                return self.running

        window = LightbrowseWindow(start_microphone=False)
        self.addCleanup(window.close)
        window._server.close = lambda: None
        window._server_ready = True
        worker = FakeWorker()
        window._worker = worker
        starts = []
        window._start_goal = lambda goal, *, automatic_microphone=False, input_audio_wav=None, input_language=None, input_requires_review=False, input_alternative_transcript=None: starts.append(
            (goal, automatic_microphone, input_audio_wav, input_language, input_requires_review)
        )

        self.assertEqual(window.transcript.text(), "")
        self.assertIsNone(window._pending_audio_wav)
        audio = b"RIFFaudioWAVE"
        window._on_transcript(ASRResult(
            "open downloads", "en", 0.99, 0.2, -0.2, 0.02, audio
        ))
        self.assertFalse(window.run_button.isEnabled())
        self.assertEqual(window._queued_transcripts, [("open downloads", audio, True, "en", False, None)])
        self.assertIn("current browser task", window.statusBar().currentMessage())

        worker.running = False
        window.sender = lambda: worker
        window._on_worker_finished()

        self.assertTrue(window.run_button.isEnabled())
        self.assertEqual(window._queued_transcripts, [])
        self.assertEqual(window.transcript.text(), "open downloads")
        self.assertEqual(window._pending_audio_wav, audio)
        self.assertEqual(starts, [("open downloads", True, audio, "en", False)])

    def test_cancel_request_signals_active_agent_worker(self):
        class FakeWorker:
            def __init__(self):
                self.cancelled = False

            def isRunning(self):
                return True

            def cancel(self):
                self.cancelled = True

        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        worker = FakeWorker()
        window._worker = worker
        window._pending_goal = "Open a page"
        window.transcript.setText("Open a page")

        window._cancel_pending_voice_goal()

        self.assertTrue(worker.cancelled)
        self.assertEqual(window._pending_goal, "")
        self.assertEqual(window.transcript.text(), "")
        self.assertIn("waiting for the current local model response", window.statusBar().currentMessage())
        window.close()

    def test_cancelled_worker_action_is_blocked_at_ui_execution_boundary(self):
        class CancelledWorker:
            cancel_requested = True

        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        window._worker = CancelledWorker()
        executed = []
        window.browser.execute = lambda *_args: executed.append(True)
        pending = _BridgeRequest.create()

        window._service_action(
            Action("navigate", "obs-1", parameters={"destination": "https://example.test/"}),
            Observation("obs-1", "https://example.test/"),
            pending,
        )

        self.assertEqual(executed, [])
        self.assertFalse(pending.result.success)
        self.assertIn("cancelled before execution", pending.result.message)
        self.assertTrue(pending.event.is_set())
        window.close()

    def test_low_confidence_hands_free_speech_is_silently_ignored(self):
        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        window._server_ready = True
        calls = []
        window._start_goal = lambda goal, *, automatic_microphone=False, **_kwargs: calls.append(
            (goal, automatic_microphone)
        )

        window._on_transcript(ASRResult("unclear request", "ja", 0.99, 0.2, -1.5, 0.3))
        QTest.qWait(40)
        self.assertEqual(window.transcript.text(), "")
        self.assertEqual(window._pending_transcript, "")
        self.assertIsNone(window._pending_audio_wav)
        self.assertEqual(window.statusBar().currentMessage(), "")
        self.assertEqual(calls, [])

        window.hands_free_checkbox.setChecked(False)
        window._on_transcript(ASRResult("unclear request", "ja", 0.99, 0.2, -1.5, 0.3))
        self.assertEqual(window.transcript.text(), "unclear request")
        self.assertIn("correct it before submitting", window.statusBar().currentMessage())

        window.transcript.setText("corrected request")
        window.transcript.textEdited.emit("corrected request")
        QTest.qWait(40)
        self.assertEqual(calls, [])
        window.run_button.click()
        self.assertEqual(calls, [("corrected request", False)])
        window.close()

    def test_editing_asr_transcript_never_submits_without_explicit_run(self):
        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        window._server_ready = True
        window.hands_free_checkbox.setChecked(False)
        calls = []
        window._start_goal = lambda goal, *, automatic_microphone=False, **_kwargs: calls.append(
            (goal, automatic_microphone)
        )

        window._on_transcript(ASRResult("wrong text", "ja", 1.0, 0.2, -0.2, 0.02))
        QTest.qWait(50)
        window.transcript.setText("corrected text")
        window._on_transcript_edit("corrected text")
        QTest.qWait(60)
        self.assertEqual(calls, [])
        QTest.qWait(100)
        self.assertEqual(calls, [])
        window.run_button.click()
        self.assertEqual(calls, [("corrected text", False)])
        window.close()

    def test_pausing_microphone_rejects_late_transcripts_from_old_session(self):
        window = LightbrowseWindow(start_microphone=False)
        self.addCleanup(window.close)
        window._listener = Mock()
        window._mic_session = 1
        result = ASRResult("search", "ja", 1.0, 0.2)
        window._pending_goal = "queued voice request"
        with patch("lightbrowse.app.threading.Thread"):
            window._toggle_microphone()
        window._listener = Mock()
        window._mic_session = 3
        with patch.object(window, "_on_transcript") as accept:
            window._accept_microphone_transcript(1, result)
            accept.assert_not_called()
            window._accept_microphone_transcript(3, result)
            accept.assert_called_once_with(result)
        self.assertEqual(window._pending_goal, "")

    def test_resume_resolves_newly_installed_asr_after_missing_model(self):
        window = LightbrowseWindow(start_microphone=False)
        self.addCleanup(window.close)
        missing = Mock()
        missing.warm_up.side_effect = LocalEntryNotFoundError("missing")
        installed = Mock()
        failed_listener, resumed_listener = Mock(), Mock()
        with (
            patch("lightbrowse.app.installed_asr_model", side_effect=["repo-id", "local-snapshot"]) as resolve,
            patch("lightbrowse.app.installed_asr_verifier_model", return_value="verifier-model") as resolve_verifier,
            patch("lightbrowse.app.installed_japanese_asr_model", return_value="ja-model") as resolve_ja,
            patch("lightbrowse.app.LocalSpeechRecognizer", side_effect=[missing, Mock(), installed, Mock()]) as create_asr,
            patch("lightbrowse.app.LanguageRoutedSpeechRecognizer", side_effect=lambda multilingual, _japanese, _english_verifier: multilingual),
            patch("lightbrowse.app.ContinuousVoiceListener", side_effect=[failed_listener, resumed_listener]),
            patch("lightbrowse.app.threading.Thread") as thread,
            patch.object(window, "_report_microphone_error") as report,
        ):
            window._start_microphone()
            window._warm_and_start_microphone(*thread.call_args.kwargs["args"])
            failed_listener.start.assert_not_called()
            self.assertIn("Install local AI models", report.call_args.args[0])
            self.assertIsNone(window._asr)

            window._toggle_microphone()
            window._warm_and_start_microphone(*thread.call_args.kwargs["args"])
            resumed_listener.start.assert_called_once()
            self.assertEqual(resolve.call_count, 2)
            self.assertEqual(resolve_verifier.call_count, 2)
            self.assertEqual(resolve_ja.call_count, 2)
            self.assertEqual(create_asr.call_args_list[2].kwargs["model_id"], "local-snapshot")
            self.assertEqual(create_asr.call_args_list[3].kwargs["model_id"], "verifier-model")
            self.assertTrue(create_asr.call_args_list[2].kwargs["local_files_only"])

    def test_pausing_while_asr_warms_prevents_microphone_from_opening(self):
        warmup_started = threading.Event()
        release_warmup = threading.Event()
        microphone_started = threading.Event()

        class FakeASR:
            def warm_up(self):
                warmup_started.set()
                release_warmup.wait(2)

        class FakeListener:
            def __init__(
                self, _asr, _on_transcript, _on_status, _on_error, _on_level,
                *, input_device=None,
            ):
                self.input_device = input_device
                self.stopped = threading.Event()

            def start(self):
                microphone_started.set()

            def stop(self):
                self.stopped.set()

        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        with (
            patch("lightbrowse.app.installed_asr_model", return_value="en-model"),
            patch("lightbrowse.app.installed_asr_verifier_model", return_value="en-verifier"),
            patch("lightbrowse.app.installed_japanese_asr_model", return_value="ja-model"),
            patch("lightbrowse.app.LocalSpeechRecognizer", return_value=FakeASR()),
            patch("lightbrowse.app.LanguageRoutedSpeechRecognizer", side_effect=lambda multilingual, _japanese, _english_verifier: multilingual),
            patch("lightbrowse.app.ContinuousVoiceListener", FakeListener),
        ):
            window._start_microphone()
            self.assertTrue(warmup_started.wait(1))
            window._toggle_microphone()
            release_warmup.set()
            QTest.qWait(40)

        self.assertFalse(microphone_started.is_set())
        self.assertEqual(window.listen_label.text(), "Microphone: paused")
        window.close()

    def test_closing_window_requests_microphone_release(self):
        stopped = threading.Event()

        class FakeListener:
            def stop(self):
                stopped.set()

        window = LightbrowseWindow(start_microphone=False)
        window._server.close = lambda: None
        window._listener = FakeListener()

        window.close()

        self.assertTrue(stopped.wait(1))

    def tearDown(self):
        view = self.view
        self.browser = None
        self.profile = None
        self.view = None
        _dispose_test_view(view)

    def test_profile_is_ephemeral_and_observation_contains_image_and_visible_controls(self):
        observation = self.browser.observe()

        self.assertTrue(self.profile.isOffTheRecord())
        self.assertTrue(observation.screenshot.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertGreater(observation.viewport_size[0], 0)
        self.assertEqual(len(observation.candidates), 6)
        self.assertEqual(set(observation.candidate_bounds), set(observation.candidates))
        for x, y, width, height in observation.candidate_bounds.values():
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
            self.assertLess(x, observation.viewport_size[0])
            self.assertLess(y, observation.viewport_size[1])
        self.assertTrue(any("Downloads" in label for label in observation.candidate_descriptions.values()))
        self.assertIn("Local browser test page.", observation.dom_summary)

    def test_observation_exposes_link_path_without_query_or_fragment(self):
        self.view.setHtml(
            '<title>Link paths</title>'
            '<a href="/guide/getting-started.html?session=private#top">Getting started</a>'
            '<a href="https://other.test/remote/guide">Remote guide</a>',
            QUrl("https://example.test/"),
        )
        loaded = QEventLoop()
        self.view.loadFinished.connect(loaded.quit)
        QTimer.singleShot(3000, loaded.quit)
        loaded.exec()

        observation = self.browser.observe()
        target = next(
            key for key, label in observation.candidate_descriptions.items()
            if label == "link Getting started destination=/guide/getting-started.html"
        )
        self.assertEqual(observation.candidate_link_paths[target], "/guide/getting-started.html")
        self.assertEqual(len(observation.candidate_link_paths), 1)
        self.assertNotIn("session", repr(observation.candidate_link_paths))

    def test_profile_is_configured_for_memory_only_cookies_and_cache(self):
        # Qt returns a default path string even for an in-memory profile; the
        # authoritative contract is the off-the-record flag and forced policies.
        self.assertTrue(self.profile.isOffTheRecord())
        self.assertEqual(
            self.profile.httpCacheType(), QWebEngineProfile.HttpCacheType.NoCache
        )
        self.assertEqual(
            self.profile.persistentCookiesPolicy(),
            QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies,
        )

    def test_profile_lifetime_is_bound_to_the_page_that_uses_it(self):
        self.assertIs(self.profile.parent(), self.view.page())

    def test_new_ephemeral_profile_does_not_reuse_cookie_or_site_storage(self):
        fixtures = []

        def open_profile():
            view = QWebEngineView()
            fixtures.append(view)
            browser = QtBrowser(view, create_off_the_record_profile(view))
            loaded = QEventLoop()
            expected_title = "Storage fixture"
            view.titleChanged.connect(lambda title: loaded.quit() if title == expected_title else None)
            view.setHtml("<title>Storage fixture</title>", QUrl("https://storage-fixture.invalid/"))
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(loaded.quit)
            if view.title() != expected_title:
                timer.start(5000)
                loaded.exec()
            self.assertEqual(view.title(), "Storage fixture")
            return view, browser

        read_storage = """(() => ({
            cookie: document.cookie.includes('lightbrowse_fixture=present'),
            local: localStorage.getItem('lightbrowse-fixture')
        }))()"""

        def check_indexed_db(view, browser, script, expected_title):
            loaded = QEventLoop()
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(loaded.quit)
            view.titleChanged.connect(loaded.quit)
            try:
                browser._run_js(script, 3000)
                if view.title() == "Storage fixture":
                    timer.start(5000)
                    loaded.exec()
                self.assertEqual(view.title(), expected_title)
            finally:
                timer.stop()
                view.titleChanged.disconnect(loaded.quit)

        try:
            view, first = open_profile()
            first._run_js("""(() => {
                document.cookie = 'lightbrowse_fixture=present; Max-Age=3600; Path=/';
                localStorage.setItem('lightbrowse-fixture', 'present');
                return true;
            })()""", 3000)
            self.assertEqual(first._run_js(read_storage, 3000), {"cookie": True, "local": "present"})
            check_indexed_db(view, first, """(() => {
                const request = indexedDB.open('lightbrowse-fixture', 1);
                request.onupgradeneeded = () => request.result.createObjectStore('fixture');
                request.onsuccess = () => {
                    request.result.close();
                    document.title = 'Database created';
                };
                return true;
            })()""", "Database created")
            view.close()

            second_view, second = open_profile()
            self.assertEqual(second._run_js(read_storage, 3000), {"cookie": False, "local": None})
            check_indexed_db(second_view, second, """(() => {
                indexedDB.databases().then(databases => {
                    document.title = databases.some(db => db.name === 'lightbrowse-fixture')
                        ? 'Database leaked' : 'Database absent';
                });
                return true;
            })()""", "Database absent")
        finally:
            for view in fixtures:
                _dispose_test_view(view)
            fixtures.clear()

    def test_first_observation_screenshot_contains_rendered_fixture_content(self):
        observation = self.browser.observe()
        image = QImage.fromData(observation.screenshot, "PNG").convertToFormat(
            QImage.Format.Format_RGB32
        )
        non_white_pixels = sum(
            image.pixelColor(x, y).lightness() < 245
            for x in range(0, image.width(), 2)
            for y in range(0, image.height(), 2)
        )

        self.assertGreater(non_white_pixels, 100)

    def test_model_grid_marks_capture_without_changing_viewport_geometry(self):
        plain = self.browser.observe()
        marked = self.browser.observe(mark_visual_grid=True)
        original = QImage.fromData(plain.screenshot)
        model_image = QImage.fromData(marked.screenshot)
        self.assertEqual(model_image.size(), original.size())
        self.assertEqual(marked.viewport_size, plain.viewport_size)
        self.assertEqual(model_image.pixelColor(model_image.width() // 3, 100).name(), "#345678")
        self.assertNotEqual(original.pixelColor(original.width() // 3, 100).name(), "#345678")
        live_view = self.view.grab().toImage()
        self.assertNotEqual(live_view.pixelColor(live_view.width() // 3, 100).name(), "#345678")

    def test_blank_browser_capture_is_not_considered_visual_evidence(self):
        blank = QImage(32, 32, QImage.Format.Format_RGB32)
        blank.fill("white")
        self.assertFalse(_image_has_visual_content(blank))

        blank.setPixelColor(9, 9, "black")
        self.assertTrue(_image_has_visual_content(blank))

    def test_selected_text_action_changes_the_requested_field(self):
        observation = self.browser.observe()
        target = next(
            key for key, role in observation.candidate_roles.items() if role == "textbox"
        )

        result = self.browser.execute(
            Action("type_text", observation.observation_id, target, {"text": "blue whales"}),
            observation,
        )

        self.assertTrue(result.success)
        self.assertEqual(
            self.browser._run_js("document.querySelector('#query').value", 3000),
            "blue whales",
        )

    def test_select_option_changes_the_selected_form_value(self):
        observation = self.browser.observe()
        target = next(key for key, role in observation.candidate_roles.items() if role == "combobox")

        result = self.browser.execute(
            Action("select_option", observation.observation_id, target, {"option": "Article"}),
            observation,
        )

        self.assertTrue(result.success)
        updated = self.browser.observe(include_form_values=True)
        updated_target = next(
            key for key, description in updated.candidate_descriptions.items() if "Type" in description
        )
        self.assertEqual(updated.form_values[updated_target], "Article")

    def test_observation_uses_accessible_labels_for_named_controls(self):
        self.browser._run_js(
            """(() => { document.body.insertAdjacentHTML('afterbegin',
                '<label for=public-name>Public name</label><input id=public-name>' +
                '<span id=notes-label>Notes label</span><textarea aria-labelledby=notes-label>old text</textarea>' +
                '<label>Language<select><option>English</option><option>Deutsch</option></select></label>'
            ); return true; })()""",
            3000,
        )
        labels = self.browser.observe().candidate_descriptions.values()
        self.assertIn("textbox Public name", labels)
        self.assertIn("textarea Notes label", labels)
        self.assertIn("combobox Language", labels)

    def test_target_blank_link_opens_in_the_existing_browser_page(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b"<!doctype html><title>Opened in same page</title><p>Destination</p>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            destination = f"http://127.0.0.1:{server.server_port}/new-window"
            encoded_destination = json.dumps(destination)
            self.browser._run_js(
                "(() => { const link=document.createElement('a'); link.id='new-window'; "
                f"link.href={encoded_destination}; "
                "link.target='_blank'; link.textContent='Open page'; "
                "document.body.prepend(link); return true; })()",
                3000,
            )
            observation = self.browser.observe()
            target = next(
                candidate_id
                for candidate_id, description in observation.candidate_descriptions.items()
                if "Open page" in description
            )

            result = self.browser.execute(Action("click", observation.observation_id, target), observation)

            self.assertTrue(result.success)
            self.assertTrue(result.state_changed)
            self.assertEqual(self.view.url().toString(), destination)
            self.assertEqual(self.browser._run_js("document.title", 3000), "Opened in same page")
        finally:
            server.shutdown()
            server.server_close()

    def test_open_shadow_dom_controls_are_observed_and_clickable(self):
        self.browser._run_js(
            """(() => {
                customElements.define('lightbrowse-shadow-fixture', class extends HTMLElement {
                    connectedCallback() {
                        const root = this.attachShadow({mode: 'open'});
                        root.innerHTML = '<button aria-label="Shadow target">Open shadow page</button>';
                        root.querySelector('button').addEventListener('click', () => {
                            this.dataset.clicked = 'yes';
                        });
                    }
                });
                document.body.insertAdjacentHTML('afterbegin', '<lightbrowse-shadow-fixture></lightbrowse-shadow-fixture>');
                return true;
            })()""",
            10000,
        )

        observation = self.browser.observe()
        target = next(
            (key for key, description in observation.candidate_descriptions.items()
             if description == "button Shadow target"),
            None,
        )
        self.assertIsNotNone(target)
        self.assertTrue(self.browser.execute(Action("click", observation.observation_id, target), observation).success)
        self.assertEqual(
            self.browser._run_js("document.querySelector('lightbrowse-shadow-fixture').dataset.clicked", 10000),
            "yes",
        )

    def test_input_backed_combobox_is_observed_as_editable_text(self):
        self.browser._run_js(
            "(() => { document.body.insertAdjacentHTML('afterbegin', '<input role=combobox aria-label=Lookup>'); return true; })()",
            3000,
        )
        observation = self.browser.observe()
        target = next(key for key, label in observation.candidate_descriptions.items() if label == "textbox Lookup")
        action = Action("type_text", observation.observation_id, target, {"text": "example", "replace": True})
        self.assertTrue(self.browser.execute(action, observation).success)
        self.assertEqual(self.browser._run_js("document.querySelector('[aria-label=Lookup]').value", 3000), "example")

    def test_type_text_replaces_editable_web_editor_content(self):
        observation = self.browser.observe()
        target = next(
            key for key, role in observation.candidate_roles.items() if role == "contenteditable"
        )

        result = self.browser.execute(
            Action("type_text", observation.observation_id, target, {"text": "Draft response"}),
            observation,
        )

        self.assertTrue(result.success)
        updated = self.browser.observe(include_form_values=True)
        updated_target = next(
            key for key, description in updated.candidate_descriptions.items() if "Notes" in description
        )
        self.assertEqual(updated.form_values[updated_target], "Draft response")

    def test_scroll_action_changes_scroll_position_and_observation(self):
        observation = self.browser.observe()
        self.assertTrue(observation.can_scroll_down)

        result = self.browser.execute(
            Action("scroll", observation.observation_id, parameters={"direction": "down", "fraction": 0.5}),
            observation,
        )

        self.assertTrue(result.success)
        self.assertGreater(self.browser._run_js("window.scrollY", 3000), 0)
        updated = self.browser.observe()
        self.assertTrue(updated.can_scroll_up)
        self.assertGreater(updated.scroll_y, 0)
        self.assertGreater(updated.scroll_height, updated.viewport_size[1])

    def test_scroll_to_page_edges_in_one_action_each(self):
        observation = self.browser.observe()
        for direction in ("bottom", "top"):
            result = self.browser.execute(
                Action("scroll", observation.observation_id, parameters={"direction": direction}), observation
            )
            self.assertTrue(result.success)
            observation = self.browser.observe()
            expected = observation.scroll_height - observation.viewport_size[1] if direction == "bottom" else 0
            self.assertAlmostEqual(observation.scroll_y, expected, delta=4)

    def test_coordinate_click_dispatches_to_screenshot_position(self):
        loop = QEventLoop()
        callback = lambda _ok: loop.quit()
        self.view.loadFinished.connect(callback)
        self.view.setHtml("""<!doctype html><title>Canvas click</title>
          <canvas id='surface' width='900' height='600' style='position:fixed;left:0;top:0;width:900px;height:600px'></canvas>
          <script>
            const c=document.querySelector('#surface'), x=c.getContext('2d');
            x.fillStyle='#ffd400'; x.fillRect(400,250,100,100);
            c.addEventListener('click', e => {
              const r=c.getBoundingClientRect();
              if(e.clientX-r.left>=400 && e.clientX-r.left<=500 && e.clientY-r.top>=250 && e.clientY-r.top<=350)
                document.body.dataset.clicked='yes';
            });
          </script>""")
        QTimer.singleShot(5000, loop.quit)
        loop.exec()
        try:
            self.view.loadFinished.disconnect(callback)
        except RuntimeError:
            pass
        self.view.activateWindow()
        self.view.setFocus()
        self.app.processEvents()
        observation = self.browser.observe()

        result = self.browser.execute(
            Action(
                "click",
                observation.observation_id,
                parameters={
                    "coordinate": {
                        "x": 450,
                        "y": 300,
                        "observation_id": observation.observation_id,
                    }
                },
            ),
            observation,
        )

        self.assertTrue(result.success)
        self.assertEqual(self.browser._run_js("document.body.dataset.clicked || ''", 3000), "yes")

    def test_dom_target_click_uses_a_trusted_browser_pointer_event(self):
        self.browser._run_js(
            """(() => {
                const button = document.createElement('button');
                button.setAttribute('aria-label', 'Trusted action');
                button.textContent = 'Trusted action';
                button.addEventListener('click', event => {
                    document.body.dataset.clickTrusted = String(event.isTrusted);
                });
                document.body.prepend(button);
                return true;
            })()""",
            3000,
        )
        observation = self.browser.observe()
        target = next(
            key for key, label in observation.candidate_descriptions.items()
            if label == "button Trusted action"
        )

        result = self.browser.execute(Action("click", observation.observation_id, target), observation)

        self.assertTrue(result.success)
        self.assertEqual(
            self.browser._run_js("document.body.dataset.clickTrusted || ''", 3000),
            "true",
            "DOM-target actions must use the same trusted pointer path as a screen coordinate click",
        )

    def test_media_action_plays_and_pauses_local_pcm_audio(self):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(bytes(5 * 16000 * 2))
        source = base64.b64encode(buffer.getvalue()).decode("ascii")
        self.browser._run_js(
            f"""(() => {{
                const audio = document.createElement('audio');
                audio.controls = true;
                audio.preload = 'auto';
                audio.style.cssText = 'display:block;width:320px;height:60px';
                audio.src = 'data:audio/wav;base64,{source}';
                document.body.prepend(audio);
                return true;
            }})()""",
            3000,
        )

        def control(command):
            observation = self.browser.observe()
            target = next(key for key, role in observation.candidate_roles.items() if role == "audio")
            result = self.browser.execute(
                Action("media", observation.observation_id, target, {"command": command}), observation
            )
            self.assertTrue(result.success, result.message)

        def playback_state():
            return self.browser._run_js(
                "(() => { const a=document.querySelector('audio'); return [a.paused,a.currentTime]; })()", 3000
            )

        def sampled_audio_state():
            observation = self.browser.observe(sample_playback=True)
            return next(state for key, state in observation.candidate_media_state.items()
                        if observation.candidate_roles[key] == "audio")

        settings = self.view.page().settings()
        gesture = QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture
        settings.setAttribute(gesture, True)
        control("play")
        self.assertTrue(settings.testAttribute(gesture))
        playing = playback_state()
        self.assertFalse(playing[0])
        self.assertGreater(playing[1], 0)
        self.assertIs(sampled_audio_state().get("clockAdvanced"), True)
        control("play")
        self.assertFalse(playback_state()[0])
        control("pause")
        paused = playback_state()
        QTest.qWait(300)
        self.assertTrue(paused[0])
        self.assertEqual(playback_state(), paused)
        self.assertIsNot(sampled_audio_state().get("clockAdvanced"), True)

    def test_playback_startup_reports_a_disappearing_browser_target(self):
        with patch.object(self.browser, "_run_target_js", side_effect=[True, True, None]):
            result = self.browser._set_media_playback('"old-target"', "play", 3000)
        self.assertFalse(result.success)
        self.assertIn("observe the page again", result.message)

    def test_media_playback_allows_a_slow_but_successful_startup(self):
        with patch.object(self.browser, "_run_target_js", side_effect=[
            True, True, *(["pending"] * 21), "playing",
        ]) as run_target, patch.object(self.browser, "_wait"):
            result = self.browser._set_media_playback('"slow-player"', "play", 3000)

        self.assertTrue(result.success, result.message)
        self.assertEqual(run_target.call_count, 24)

    def test_media_action_reports_unplayable_source_and_restores_gesture_setting(self):
        self.browser._run_js(
            "(() => { document.querySelector('#video').src='data:video/webm;base64,AA=='; return true; })()",
            3000,
        )
        settings = self.view.page().settings()
        gesture = QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture
        settings.setAttribute(gesture, True)
        observation = self.browser.observe()
        target = next(key for key, role in observation.candidate_roles.items() if role == "video")

        result = self.browser.execute(
            Action("media", observation.observation_id, target, {"command": "play_pause"}),
            observation,
        )

        self.assertFalse(result.success)
        self.assertFalse(result.state_changed)
        self.assertTrue(settings.testAttribute(gesture))
        self.assertTrue(self.browser._run_js("document.querySelector('#video').paused", 3000))

    def test_browser_actions_reach_visible_same_origin_frame(self):
        self.browser._run_js(
            """(() => {
                const frame = document.createElement('iframe');
                frame.srcdoc = '<input aria-label="Embedded query"><button onclick="this.dataset.clicked=1">Apply</button>' +
                    '<video controls aria-label="Embedded video" width="250" height="90"></video>';
                document.body.prepend(frame);
                return true;
            })()""",
            3000,
        )
        for _ in range(20):
            embedded_ready = self.browser._run_js(
                "Boolean(document.querySelector('iframe')?.contentDocument?.querySelector('video'))", 3000
            )
            if embedded_ready:
                break
            QTest.qWait(50)
        self.assertTrue(embedded_ready, "embedded fixture did not load")
        observation = self.browser.observe()
        target = next(key for key, label in observation.candidate_descriptions.items()
                      if label.startswith("video Embedded video"))
        result = self.browser.execute(
            Action("media", observation.observation_id, target, {"command": "mute"}), observation
        )
        self.assertTrue(result.success)
        self.assertTrue(self.browser._run_js(
            "document.querySelector('iframe').contentDocument.querySelector('video').muted", 3000
        ))

        observation = self.browser.observe()
        target = next(key for key, label in observation.candidate_descriptions.items()
                      if label == "textbox Embedded query")
        result = self.browser.execute(
            Action("type_text", observation.observation_id, target, {"text": "frame input"}), observation
        )
        self.assertTrue(result.success)
        self.assertEqual(self.browser._run_js(
            "document.querySelector('iframe').contentDocument.querySelector('input').value", 3000
        ), "frame input")

        observation = self.browser.observe()
        target = next(key for key, label in observation.candidate_descriptions.items()
                      if label == "button Apply")
        self.assertTrue(self.browser.execute(Action("click", observation.observation_id, target), observation).success)
        self.assertEqual(self.browser._run_js(
            "document.querySelector('iframe').contentDocument.querySelector('button').dataset.clicked", 3000
        ), "1")

    def test_sandboxed_frame_document_remains_inaccessible_to_dom_observation(self):
        self.browser._run_js(
            """(() => {
                for (const [id, isolate] of [['accessible', false], ['isolated', true]]) {
                    const frame = document.createElement('iframe');
                    frame.id = id;
                    if (isolate) frame.setAttribute('sandbox', '');
                    frame.srcdoc = '<button>' + id + ' fixture control</button>';
                    frame.addEventListener('load', () => frame.dataset.loaded = 'yes');
                    document.body.prepend(frame);
                }
                return true;
            })()""",
            3000,
        )
        for _ in range(20):
            ready = self.browser._run_js(
                "document.querySelectorAll('iframe[data-loaded=yes]').length === 2", 3000
            )
            if ready:
                break
            QTest.qWait(50)
        self.assertTrue(ready, "embedded fixtures did not load")
        self.assertTrue(self.browser._run_js("document.querySelector('#isolated').contentDocument === null", 3000))

        observation = self.browser.observe()
        labels = observation.candidate_descriptions.values()
        self.assertIn("button accessible fixture control", labels)
        self.assertNotIn("button isolated fixture control", labels)

    def test_media_action_sets_and_observes_exact_video_volume(self):
        observation = self.browser.observe()
        target = next(key for key, role in observation.candidate_roles.items() if role == "video")
        action = Action("media", observation.observation_id, target, {"command": "set_volume", "volume": 0.3})
        self.assertTrue(self.browser.execute(action, observation).success)
        updated = self.browser.observe()
        self.assertEqual(next(iter(updated.candidate_media_state.values()))["volume"], 0.3)

    def test_media_action_toggles_video_mute_state(self):
        observation = self.browser.observe()
        target = next(key for key, role in observation.candidate_roles.items() if role == "video")

        result = self.browser.execute(
            Action("media", observation.observation_id, target, {"command": "mute"}),
            observation,
        )

        self.assertTrue(result.success)
        self.assertTrue(self.browser._run_js("document.querySelector('#video').muted", 3000))
        refreshed = self.browser.observe()
        refreshed_video = next(key for key, role in refreshed.candidate_roles.items() if role == "video")
        self.assertTrue(refreshed.candidate_media_state[refreshed_video]["muted"])

    def test_ctrl_a_shortcut_selects_text_in_the_focused_web_field(self):
        observation = self.browser.observe()
        target = next(
            key for key, role in observation.candidate_roles.items() if role == "textbox"
        )
        self.browser._run_js(
            "(() => { const e=document.querySelector('#query'); window.focus(); e.focus(); return document.activeElement.id; })()",
            3000,
        )
        self.view.activateWindow()
        self.view.setFocus()
        self.app.processEvents()

        self.browser._press_key("CTRL+A")
        selected = self.browser._run_js(
            "(() => { const e=document.querySelector('#query'); return {active:document.activeElement.id,start:e.selectionStart,end:e.selectionEnd,valueLength:e.value.length}; })()",
            3000,
        )

        self.assertEqual(selected["start"], 0)
        self.assertEqual(selected["end"], selected["valueLength"])
        self.assertTrue(self.browser.observe().focused_text_selected_all)

    def test_observation_does_not_copy_current_input_values_into_text(self):
        observation = self.browser.observe()

        self.assertNotIn("private-value-sentinel", observation.dom_summary)
        self.assertNotIn("private-value-sentinel", " ".join(observation.candidate_descriptions.values()))
        self.assertEqual(observation.form_values, {})

    def test_visible_status_feedback_is_captured_for_local_verification_only(self):
        initial = self.browser.observe()
        self.assertIn("Ready", initial.status_messages)

        self.browser._run_js(
            "document.querySelector('#status').textContent='Message sent'", 3000
        )
        updated = self.browser.observe()
        self.assertIn("Message sent", updated.status_messages)

        request = build_systemone_request(
            "Wait for the message sent status",
            updated,
            {"ask-user": "Ask the user"},
        )
        self.assertNotIn("status_messages", request["state"])

    def test_form_postcondition_is_opt_in_and_values_stay_out_of_d1_request(self):
        observation = self.browser.observe(include_form_values=True)
        query_id = next(key for key, desc in observation.candidate_descriptions.items() if "Search query" in desc)

        self.assertEqual(observation.form_values[query_id], "private-value-sentinel")
        self.assertNotIn("password", " ".join(observation.form_values.values()))
        contract = ContractGoalVerifier(GoalContract((
            GoalCondition("form_value", target_id=query_id, equals="private-value-sentinel"),
        )))
        self.assertTrue(contract.check("confirm the query", observation).achieved)

        request = build_systemone_request("confirm the query", observation, {"ask_user": "Ask for clarification"})
        self.assertNotIn("private-value-sentinel", repr(request))

    def test_selected_dom_click_uses_fresh_target(self):
        observation = self.browser.observe()
        target = next(
            key
            for key, description in observation.candidate_descriptions.items()
            if "Downloads" in description
        )

        result = self.browser.execute(Action("click", observation.observation_id, target), observation)

        self.assertTrue(result.success)
        self.assertEqual(self.browser._run_js("document.body.dataset.clicked", 3000), "yes")

    def test_youtube_unsupported_player_state_is_observed(self):
        loop = QEventLoop()
        self.view.loadFinished.connect(loop.quit)
        self.view.setHtml(
            """<!doctype html><title>Unplayable video</title>
            <p>ご利用のブラウザではこの動画を再生できません。</p>
            <div id='movie_player'><video controls width='320' height='180'></video></div>""",
            QUrl("https://www.youtube.com/watch?v=fixture"),
        )
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        self.view.loadFinished.disconnect(loop.quit)

        observation = self.browser.observe(sample_playback=True)
        primary = next(
            state for candidate, state in observation.candidate_media_state.items()
            if observation.candidate_roles[candidate] == "video" and state.get("primary") is True
        )

        self.assertTrue(primary["playbackUnsupported"])
        self.assertEqual(primary["readyState"], 0)


if __name__ == "__main__":
    unittest.main()
