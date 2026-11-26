"""D1-selected form entry against an off-the-record local Qt page."""

from __future__ import annotations

import json
import os
import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineWidgets import QWebEngineView

from lightbrowse.agent_loop import ActionResult, AgentLoop
from lightbrowse.browser_actions import offer_browser_actions
from lightbrowse.d1_decision import D1Planner, D1SystemOneClient
from lightbrowse.live_goal_verifier import LiveGoalVerifier, needs_form_values, text_entry_postcondition
from lightbrowse.qt_browser import QtBrowser, create_off_the_record_profile
from lightbrowse.translation import LocalJapaneseToEnglish


def main() -> int:
    fail_first_input = os.environ.get("LIGHTBROWSE_FORM_SMOKE_FAIL_FIRST_INPUT") == "1"
    wrong_first_input = os.environ.get("LIGHTBROWSE_FORM_SMOKE_WRONG_FIRST_INPUT") == "1"
    if fail_first_input and wrong_first_input:
        raise ValueError("Choose only one input fault")
    failed_observation_id = None
    wrong_value_entered = False
    retried_on_fresh_observation = False
    submit_search = os.environ.get("LIGHTBROWSE_FORM_SMOKE_SUBMIT", "0") == "1"
    submit_message = os.environ.get("LIGHTBROWSE_FORM_SMOKE_SEND", "0") == "1"
    contenteditable = os.environ.get("LIGHTBROWSE_FORM_SMOKE_EDITOR", "0") == "1"
    if sum((submit_search, submit_message, contenteditable)) > 1:
        raise ValueError("search-submit, message-submit, and contenteditable modes are mutually exclusive")
    default_goal = (
        '「Hello world」をmessage fieldに入力して送信して、confirm "Message sent"'
        if submit_message
        else
        '「Hello world」をarticle editorに入力して'
        if contenteditable
        else '「猫」を検索して'
        if submit_search
        else '「猫」を検索欄に入力して'
    )
    goal = os.environ.get("LIGHTBROWSE_FORM_SMOKE_GOAL", default_goal)
    confirmation_text = os.environ.get("LIGHTBROWSE_FORM_SMOKE_CONFIRMATION", "Message sent")
    message_postcondition = text_entry_postcondition(goal) if submit_message else None
    if submit_message and message_postcondition is None:
        raise ValueError("The submission fixture requires an exact quoted message")
    app = QApplication([])
    view = QWebEngineView()
    view.resize(1000, 700)
    view.setWindowTitle("Lightbrowse D1 form fixture")
    profile = create_off_the_record_profile(view)
    browser = QtBrowser(view, profile)
    view.show()
    loop = QEventLoop()
    view.loadFinished.connect(lambda _ok: loop.quit())
    fixture_html = (
        """<!doctype html><title>Local message fixture</title>
        <main><h1>Send a message</h1>
          <form id="message-form">
            <label for="message">Message</label>
            <input id="message" type="text" aria-label="message field">
            <button type="submit">Send</button>
          </form>
          <p id="status" role="status">Ready to send</p>
        </main>
        <script>
          document.querySelector('#message-form').addEventListener('submit', event => {
            event.preventDefault();
            const value = document.querySelector('#message').value;
            document.querySelector('#status').textContent =
              value === __EXPECTED_MESSAGE__ ? __CONFIRMATION_TEXT__ : 'Message content does not match';
          });
        </script>
        <style>body {font: 20px sans-serif; margin: 3rem} input,button {font: inherit}</style>"""
        .replace("__CONFIRMATION_TEXT__", json.dumps(confirmation_text, ensure_ascii=True))
        .replace("__EXPECTED_MESSAGE__", json.dumps(message_postcondition[0], ensure_ascii=True))
        if submit_message
        else
        """<!doctype html><title>Local editor fixture</title>
        <main><h1>Article editor</h1>
          <div id="editor" role="textbox" aria-label="article editor" contenteditable="true">Draft</div>
          <p id="result">Replace the draft text</p>
        </main>
        <style>body {font: 20px sans-serif; margin: 3rem} #editor {border: 1px solid #777; min-height: 12rem; padding: 1rem}</style>"""
        if contenteditable
        else """<!doctype html><title>Local form fixture</title>
        <main><h1>Search</h1>
          <form id="search-form">
            <label for="query">Search</label>
            <input id="query" name="q" type="search" aria-label="Search field" placeholder="Search">
            <button id="submit" type="submit">Search</button>
          </form>
          <p id="result">Enter a search term</p>
        </main>
        <script>
          document.querySelector('#search-form').addEventListener('submit', event => {
            event.preventDefault();
            const term = document.querySelector('#query').value;
            history.pushState({}, '', '?q=' + encodeURIComponent(term));
            document.title = 'Results for ' + term;
            document.querySelector('#result').textContent = 'Search results for ' + term;
          });
        </script>
        <style>body {font: 20px sans-serif; margin: 3rem} input,button {font: inherit}</style>"""
    )
    view.setHtml(
        fixture_html,
        __import__("PySide6.QtCore", fromlist=["QUrl"]).QUrl("https://form-fixture.invalid/"),
    )
    QTimer.singleShot(8000, loop.quit)
    loop.exec()

    if not submit_search and not needs_form_values(goal):
        raise ValueError("The goal must use a quoted value and a named field")
    models_dir = Path(os.environ.get("LIGHTBROWSE_MODELS_DIR", Path(__file__).resolve().parents[1] / ".models"))
    translator = LocalJapaneseToEnglish(models_dir / "opus-mt-ja-en-ct2")
    translator.ensure_loaded()
    client = D1SystemOneClient(
        os.environ.get("LIGHTBROWSE_D1_ENDPOINT", "http://127.0.0.1:9932/v1/systemone")
    )

    class FormValueAuditClient:
        def __init__(self, delegate):
            self.delegate = delegate
            self.requests = []
            self.call_seconds = []

        def request(self, payload):
            self.requests.append(payload)
            if "form_values" in payload.get("state", {}):
                raise AssertionError("private observed form values must not be sent to D1")
            started = time.perf_counter()
            try:
                return self.delegate.request(payload)
            finally:
                self.call_seconds.append(round(time.perf_counter() - started, 3))

        def decide(self, payload, options):
            self.requests.append(payload)
            if "form_values" in payload.get("state", {}):
                raise AssertionError("private observed form values must not be sent to D1")
            started = time.perf_counter()
            try:
                return self.delegate.decide(payload, options)
            finally:
                self.call_seconds.append(round(time.perf_counter() - started, 3))

    audited_client = FormValueAuditClient(client)
    strategy = os.environ.get("LIGHTBROWSE_FORM_SMOKE_STRATEGY", "hierarchical")
    planner = D1Planner(
        audited_client,
        lambda observation: offer_browser_actions(observation, goal),
        translate_goal=translator.translate,
        strategy=strategy,
    )

    def observe():
        return browser.observe(
            include_form_values=not submit_search and needs_form_values(goal)
        )

    def execute_local_fixture_action(action, observation):
        nonlocal failed_observation_id, retried_on_fresh_observation, wrong_value_entered
        if action.action_type == "navigate":
            return ActionResult(False, False, "external navigation blocked by form fixture")
        if (fail_first_input or wrong_first_input) and action.action_type == "type_text":
            if failed_observation_id is None:
                failed_observation_id = observation.observation_id
                if wrong_first_input:
                    wrong_action = replace(action, parameters={**action.parameters, "text": "Incorrect fixture value"})
                    result = browser.execute(wrong_action, observation)
                    wrong_value_entered = result.success
                    return result
                return ActionResult(False, False, "fixture text entry failed transiently; field unchanged")
            retried_on_fresh_observation |= observation.observation_id != failed_observation_id
        return browser.execute(action, observation)

    started = time.perf_counter()
    result = AgentLoop(
        observe,
        planner,
        execute_local_fixture_action,
        LiveGoalVerifier().check,
        max_actions=4,
    ).run(goal)
    elapsed = time.perf_counter() - started
    final_value = result.final_observation.form_values
    report = {
        "goal": goal,
        "selected_actions": [step.action.action_type for step in result.steps],
        "selected_targets": [step.action.target_id for step in result.steps],
        "loop_status": result.status.value,
        "input_failure_injected": fail_first_input and failed_observation_id is not None,
        "wrong_value_entered": wrong_value_entered,
        "input_retried_on_fresh_observation": retried_on_fresh_observation,
        "independently_verified": result.goal_check.achieved,
        "goal_check": result.goal_check.evidence,
        "form_values_stayed_local": all(
            "form_values" not in request.get("state", {})
            for request in audited_client.requests
        ),
        "final_form_value_count": len(final_value),
        "elapsed_seconds": round(elapsed, 3),
        "strategy": strategy,
        "d1_call_seconds": audited_client.call_seconds,
        "profile_off_the_record": profile.isOffTheRecord(),
        "fixture_network_isolation": (
            "external navigation is rejected; message submission only changes a local status marker"
            if submit_message
            else "external navigate actions are rejected; form submission updates local history only"
        ),
        "search_url": result.final_observation.url if submit_search else None,
    }
    print(json.dumps(report, ensure_ascii=True, indent=2))
    view.close()
    completed = result.goal_check.achieved and result.status.value == "completed"
    recovered = (
        (not fail_first_input or retried_on_fresh_observation)
        and (not wrong_first_input or (wrong_value_entered and retried_on_fresh_observation))
    )
    return 0 if completed and recovered else 1


if __name__ == "__main__":
    raise SystemExit(main())
