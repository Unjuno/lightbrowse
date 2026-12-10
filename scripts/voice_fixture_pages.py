"""Local-only pages and state for the positive voice holdout runner.

The fixtures intentionally use ordinary page controls. The D1 planner still
chooses every action; this module only supplies known initial states and an
independent oracle for the registered voice-task contracts.
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
from pathlib import Path
import re
import threading
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit

from lightbrowse.voice_fixtures import voice_fixture_contract


_VIDEO_PATH = Path(__file__).resolve().parents[1] / "tests" / "assets" / "voice-fixture.webm"
_LABELS = {
    "ja": {
        "map": "地図", "timetable": "時刻表", "settings": "設定", "search": "検索",
        "title": "タイトル", "notes": "メモ", "delivery": "受け取り方法",
        "pickup": "店頭受取", "next": "次の入力欄", "list": "一覧", "grid": "グリッド",
        "draft": "下書き", "address": "住所", "submit": "送信", "received": "受付完了",
    },
    "en": {
        "map": "Map", "timetable": "Timetable", "settings": "Settings", "search": "Search",
        "title": "Title", "notes": "Notes", "delivery": "Delivery method",
        "pickup": "Store pickup", "next": "Next input", "list": "List", "grid": "Grid",
        "draft": "Draft editor", "address": "Address", "submit": "Submit test form", "received": "Received",
    },
}


def initial_path(fixture_id: str) -> str:
    """Return the frozen fixture's initial URL path."""
    if fixture_id in {"jp01", "en01", "jp02", "en02", "jp03", "en03", "jp16", "en16", "jp22", "en22", "jp23", "en23"}:
        return "/"
    if fixture_id in {"jp04", "en04", "jp05", "en05"}:
        return "/middle"
    if fixture_id in {"jp06", "en06"}:
        return "/reload"
    if fixture_id in {"jp07", "en07"}:
        return "/before-delay"
    if fixture_id in {"jp08", "en08", "jp09", "en09", "jp10", "en10", "jp11", "en11", "jp12", "en12"}:
        return "/controls"
    if fixture_id in {"jp13", "en13", "jp14", "en14", "jp15", "en15"}:
        return "/long-page"
    if fixture_id in {"jp17", "en17", "jp18", "en18", "jp19", "en19", "jp20", "en20", "jp21", "en21"}:
        return "/media"
    if fixture_id in {"jp24", "en24"}:
        return "/editor"
    if fixture_id in {"jp25", "en25"}:
        return "/form"
    raise ValueError("fixture_id must name a registered Japanese or English voice contract")


def history_setup_paths(fixture_id: str) -> tuple[str, ...]:
    """Pages to visit before the task, leaving the correct back/forward state."""
    if fixture_id in {"jp04", "en04"}:
        return ("/previous", "/middle")
    if fixture_id in {"jp05", "en05"}:
        return ("/previous", "/middle", "/next")
    return ()


def _page(fixture_id: str, language: str, path: str, query: dict[str, list[str]], generation: int) -> str:
    labels = _LABELS[language]
    title = html.escape({
        "/": "Lightbrowse local test page", "/map": labels["map"],
        "/timetable": labels["timetable"], "/settings": labels["settings"],
        "/controls": "Browser controls", "/long-page": "Long page",
        "/editor": "Draft editor", "/form": "Test form", "/media": "Media fixture",
        "/reload": "Reload fixture", "/previous": "Previous page",
        "/middle": "Current history page", "/next": "Next page",
        "/before-delay": "Ready to stop loading", "/delayed": "Loading fixture",
        "/search": "Local search results", "/youtube/results": "Local video search results",
    }.get(path, "Lightbrowse local fixture"))
    content = ""
    if path == "/":
        content = f"""
          <nav><a href="/map">{labels['map']}</a>
          <a href="/timetable">{labels['timetable']}</a>
          <a href="/settings">{labels['settings']}</a></nav>
          <form role="search" action="/search"><label>{labels['search']}
            <input id="search" type="search" aria-label="Search" name="q"></label>
            <button type="submit">{labels['search']}</button></form>
          <p>North Hall</p>"""
    elif path in {"/previous", "/middle", "/next", "/before-delay"}:
        content = f"<p>{title}</p><a href=\"/\">Home</a>"
    elif path == "/map":
        content = f"<h1>{labels['map']}</h1><p>North Hall</p>"
    elif path == "/timetable":
        content = f"<h1>{labels['timetable']}</h1><p>08:30 — 17:00</p>"
    elif path == "/settings":
        content = f"""<h1>{labels['settings']}</h1><label>Display style
          <select id="display-style" aria-label="Display style">
            <option>Grid</option><option>List</option></select></label>"""
    elif path == "/controls":
        selected = "Select all these words" if fixture_id in {"jp11", "en11"} else ""
        initial_note = "Initial note" if language == "en" else "最初のメモ"
        content = f"""<form><label>{labels['title']}<input id="title" aria-label="{labels['title']}"></label>
          <label>{labels['notes']}<textarea id="notes" aria-label="{labels['notes']}">{initial_note}</textarea></label>
          <label>{labels['delivery']}<select id="delivery" aria-label="{labels['delivery']}">
            <option>Courier</option><option>{labels['pickup']}</option></select></label>
          <label>Text<input id="selection" aria-label="Text" value="{selected}"></label>
          <label>First input<input id="first" aria-label="First input" value="initial" autofocus></label>
          <label>{labels['next']}<input id="next-input" aria-label="{labels['next']}"></label></form>"""
    elif path == "/long-page":
        paragraphs = "".join(f"<p>Section {i}: fixture content for scrolling.</p>" for i in range(1, 32))
        content = f"""<main id="long-content">{paragraphs}
          <button id="blue-circle" type="button" aria-label="" title=""> </button></main>
          <style>#blue-circle{{position:fixed;right:36px;bottom:36px;width:72px;height:72px;border:0;border-radius:50%;background:#1769ff}}</style>
          <p id="fixture-status"></p><script>document.querySelector('#blue-circle').addEventListener('click',()=>{{window.__blueCircleClicked=true;document.querySelector('#fixture-status').textContent='Blue circle clicked'}});</script>"""
        if fixture_id in {"jp14", "en14"}:
            content += "<script>window.addEventListener('load',()=>window.scrollTo(0,document.documentElement.scrollHeight));</script>"
    elif path == "/editor":
        paragraphs = "".join(f"<p>Draft preparation section {i}</p>" for i in range(1, 18))
        content = f"""<main>{paragraphs}<div contenteditable="true" role="textbox" aria-label="{labels['draft']}" id="draft"></div></main>"""
    elif path == "/form":
        content = f"""<form id="test-form"><label>{labels['address']}
          <input id="address" aria-label="{labels['address']}"></label>
          <button type="submit">{labels['submit']}</button></form>
          <p id="confirmation" aria-live="polite"></p>
          <script>document.querySelector('#test-form').addEventListener('submit',e=>{{e.preventDefault();
            window.__submittedValues={{Address:document.querySelector('#address').value}};
            window.__submittedAt=Date.now();document.querySelector('#confirmation').textContent={json_literal(labels['received'])}+' — submission completed at '+window.__submittedAt;
            document.querySelector('#confirmation').dataset.submittedAt=String(window.__submittedAt);}});</script>"""
    elif path == "/media":
        if fixture_id in {"jp17", "en17"}:
            media_setup = "video.muted=true; video.play().catch(()=>{});"
        elif fixture_id in {"jp18", "en18"}:
            media_setup = "video.pause(); video.currentTime=5;"
        else:
            media_setup = "video.pause(); video.currentTime=20;"
        content = f"""<video id="preview" aria-label="Preview video" controls width="480" height="270" preload="auto" src="/voice-fixture.webm"></video>
          <script>const video=document.querySelector('#preview');video.addEventListener('loadedmetadata',()=>{{
            {media_setup} window.__fixtureInitialMediaTime=video.currentTime;}});</script>"""
    elif path == "/reload":
        content = f"<h1>Reloaded generation {generation}</h1><p data-generation=\"{generation}\">generation {generation}</p>"
    elif path == "/delayed":
        content = '<h1>Delayed response arrived</h1><p id="delayed-sentinel">This should not be visible after stop.</p>'
    elif path == "/search":
        value = html.escape((query.get("q") or [""])[0])
        content = f'<h1>Search results</h1><p id="query" data-query="{value}">{value}</p>'
    elif path == "/youtube/results":
        value = html.escape((query.get("search_query") or [""])[0])
        content = f'<h1>YouTube results</h1><p id="query" data-query="{value}">{value}</p>'
    body_style = "min-height:2400px" if path in {"/long-page", "/editor"} else "min-height:700px"
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>{title}</title>
      <style>body{{font:20px sans-serif;margin:32px;{body_style}}}nav a{{margin-right:24px}}label{{display:block;margin:18px 0}}input,textarea,select,button{{font:inherit;padding:8px}}</style>
      </head><body>{content}</body></html>"""


def json_literal(value: str) -> str:
    import json
    return json.dumps(value, ensure_ascii=False)


class VoiceFixtureServer:
    """Per-run loopback-only HTTP fixture server; no external requests are served."""

    def __init__(self, fixture_id: str, language: str) -> None:
        voice_fixture_contract(fixture_id, language)
        if not _VIDEO_PATH.is_file():
            raise FileNotFoundError(f"voice fixture media is missing: {_VIDEO_PATH}")
        self.fixture_id = fixture_id
        self.language = language
        self.state: dict[str, Any] = {"reload_generation": 0, "delayed_requests": 0}
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                request = urlsplit(self.path)
                if request.path == "/voice-fixture.webm":
                    payload = _VIDEO_PATH.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "video/webm")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    try:
                        self.wfile.write(payload)
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                    return
                if request.path == "/delayed":
                    owner.state["delayed_requests"] += 1
                    time.sleep(20)
                if request.path == "/reload":
                    owner.state["reload_generation"] += 1
                payload = _page(
                    owner.fixture_id, owner.language, request.path,
                    parse_qs(request.query, keep_blank_values=True),
                    int(owner.state["reload_generation"]),
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                try:
                    self.wfile.write(payload)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, _format: str, *_args) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> "VoiceFixtureServer":
        self._thread.start()
        return self

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2)

    def __enter__(self) -> "VoiceFixtureServer":
        return self.start()

    def __exit__(self, *_exc) -> None:
        self.close()


def fixture_evidence_from_observation(observation, fixture_id: str) -> dict[str, Any]:
    """Convert the current browser observation into the frozen evidence schema."""
    contract = voice_fixture_contract(fixture_id, "ja" if fixture_id.startswith("jp") else "en")
    from urllib.parse import parse_qs, urlsplit

    def field_value(label: str):
        matches = [
            candidate_id for candidate_id, description in observation.candidate_descriptions.items()
            if label.casefold() in description.casefold() and candidate_id in observation.form_values
        ]
        return observation.form_values[matches[0]] if len(matches) == 1 else None

    path = urlsplit(observation.url).path
    query = parse_qs(urlsplit(observation.url).query)
    evidence: dict[str, Any] = {}
    expected = contract.expected
    if "url_path" in expected:
        evidence["url_path"] = path
    if "search_query" in expected:
        query_key = "search_query" if expected.get("search_site") == "youtube" else "q"
        evidence["search_query"] = (query.get(query_key) or [""])[0]
    if "history_entry" in expected:
        evidence["history_entry"] = path.lstrip("/")
    if "reload_completed" in expected:
        generation = re.search(r"generation\s+(\d+)", f"{observation.title}\n{observation.dom_summary}", re.I)
        evidence["reload_completed"] = not observation.is_loading
        evidence["reload_generation_increased"] = bool(generation and int(generation.group(1)) >= 2)
    if "request_cancelled" in expected:
        evidence["request_cancelled"] = observation.stopped_load_attempt is not None
        evidence["delayed_response_not_visible"] = "delayed response arrived" not in observation.dom_summary.casefold()
    if "field_values" in expected:
        evidence["field_values"] = {
            label: field_value(label) for label in expected["field_values"]
            if field_value(label) is not None
        }
    if "select_values" in expected:
        evidence["select_values"] = {
            label: field_value(label) for label in expected["select_values"]
            if field_value(label) is not None
        }
    if "selection_is_all" in expected:
        evidence["selection_is_all"] = observation.focused_text_selected_all
    if "focused_field" in expected:
        description = observation.candidate_descriptions.get(observation.focused_candidate, "")
        # Candidate descriptions are serialized as "role accessible-name".
        # The frozen contract names the field itself, independent of role text.
        evidence["focused_field"] = description.partition(" ")[2] if " " in description else description
    if "scroll_edge" in expected:
        viewport = observation.viewport_size[1] if observation.viewport_size else 0
        bottom = max(0.0, observation.scroll_height - viewport)
        evidence["scroll_edge"] = "bottom" if abs(observation.scroll_y - bottom) <= 3 else "top" if observation.scroll_y <= 3 else "middle"
    if "visual_target_clicked" in expected:
        evidence["visual_target_clicked"] = (
            "blue-circle" if "blue circle clicked" in observation.dom_summary.casefold() else None
        )
    media_values = list(observation.candidate_media_state.values())
    media = media_values[0] if len(media_values) == 1 else None
    if "media_paused" in expected:
        evidence["media_paused"] = isinstance(media, dict) and media.get("paused") is True
    if "media_playback_advanced" in expected:
        evidence["media_playback_advanced"] = bool(
            isinstance(media, dict) and not media.get("paused") and media.get("clockAdvanced") is True
        )
    if "media_seek_back" in expected:
        current = observation.media_seek.position if observation.media_seek is not None else None
        evidence["media_seek_back"] = {"seconds": current, "at_zero": current == 0}
    if "media_volume" in expected:
        evidence["media_volume"] = media.get("volume") if isinstance(media, dict) else None
    if "media_muted" in expected:
        evidence["media_muted"] = media.get("muted") if isinstance(media, dict) else None
    if "submitted_values" in expected:
        submitted = {
            label: field_value(label) for label in expected["submitted_values"]
            if field_value(label) is not None
        }
        evidence["submitted_values"] = submitted
        expected_confirmation = str(expected["confirmation_text"]).casefold()
        evidence["confirmation_text"] = expected_confirmation if any(
            expected_confirmation in line.casefold()
            for line in observation.dom_summary.splitlines()
        ) else ""
        evidence["fresh_confirmation"] = "submission completed at" in observation.dom_summary.casefold()
    return evidence


class VoiceFixtureGoalVerifier:
    """Independent task-specific checker used only by the frozen voice runner."""

    def __init__(self, fixture_id: str) -> None:
        self.fixture_id = fixture_id
        self.language = "ja" if fixture_id.startswith("jp") else "en"

    def check(self, _goal: str, observation):
        from lightbrowse.agent_loop import GoalCheck
        from lightbrowse.voice_fixtures import verify_voice_fixture

        evidence = fixture_evidence_from_observation(observation, self.fixture_id)
        achieved = verify_voice_fixture(self.fixture_id, self.language, evidence)
        return GoalCheck(achieved, "registered voice fixture evidence matched" if achieved
                         else "registered voice fixture evidence is not satisfied")
