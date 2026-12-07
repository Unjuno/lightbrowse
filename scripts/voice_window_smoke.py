"""Replay a synthetic command through the desktop voice path."""

import argparse
import hashlib
import json
from pathlib import Path
import time
from unittest.mock import patch
from urllib.parse import quote, urlsplit

import numpy as np
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from d1_form_action_smoke import load_fixture
from hf_audio_d1_smoke import read_mono_16khz
from lightbrowse.agent_loop import ActionResult
from lightbrowse.app import LightbrowseWindow
from lightbrowse.speech import ContinuousVoiceListener, LocalJapaneseASR, VoiceActivitySegmenter, input_frame_for_vad
from lightbrowse.voice_evaluation import (
    character_edit_distance, idle_voice_outcome_passed, idle_voice_replay_ready, idle_voice_terminal_state,
    transcript_review_requested,
)
from voice_fixture_pages import (
    VoiceFixtureGoalVerifier,
    VoiceFixtureServer,
    fixture_evidence_from_observation,
    history_setup_paths,
    initial_path,
)


def load_fixture_url(browser, url: str, *, action: str = "navigate", timeout_ms: int = 12000) -> None:
    """Load one known local setup page and pump Qt until its navigation ends."""
    loop = QEventLoop()
    callback = lambda _ok: loop.quit()
    browser.view.loadFinished.connect(callback)
    if action == "back":
        browser.view.back()
    else:
        browser.navigate(url)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    try:
        browser.view.loadFinished.disconnect(callback)
    except RuntimeError:
        pass
    if browser.view.page().isLoading():
        raise TimeoutError(f"local voice fixture did not finish loading: {url}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--silent", action="store_true", help="Replay silence of equal duration")
    mode.add_argument("--non-command", action="store_true", help="Expect D1 clarification for unrelated speech")
    mode.add_argument("--idle", action="store_true", help="Require no browser action on unrelated audio")
    mode.add_argument("--low-confidence", action="store_true", help="Expect a nonempty transcript to be held for review")
    mode.add_argument("--youtube-volume", action="store_true", help="Expect the public test video's volume to become 30 percent")
    parser.add_argument("--submit-correction", action="store_true", help="Explicitly run the corrected low-confidence request")
    parser.add_argument("--correction-text", default='Enter "猫の動画" in the Search box',
                        help="Correction that requests the fixture value 猫の動画 in the Search box")
    parser.add_argument("--expected-text", default="猫の動画",
                        help="Exact expected value for the local search field")
    parser.add_argument("--reference-text",
                        help="Exact spoken reference for aggregate character edit distance; do not pass the expected browser field value")
    parser.add_argument("--extra-field", action="store_true", help="Include a second field that must remain unchanged")
    parser.add_argument("--voice-fixture-id", help="Run a frozen jp01–jp25 or en01–en25 task on local fixture pages")
    parser.add_argument("--record-id", help="Opaque held-out record ID to include in the sanitized result")
    args = parser.parse_args()
    if args.submit_correction and not args.low_confidence:
        parser.error("--submit-correction requires --low-confidence")
    if args.extra_field and args.youtube_volume:
        parser.error("--extra-field requires the local form fixture")
    if args.voice_fixture_id and (
        args.silent or args.non_command or args.idle or args.low_confidence
        or args.youtube_volume or args.submit_correction or args.extra_field
    ):
        parser.error("--voice-fixture-id cannot be combined with development smoke modes")
    fixture_language = None
    if args.voice_fixture_id:
        if not args.reference_text:
            parser.error("--voice-fixture-id requires the frozen prompt --reference-text")
        from lightbrowse.voice_fixtures import voice_fixture_contract
        fixture_language = "ja" if args.voice_fixture_id.startswith("jp") else "en"
        try:
            voice_fixture_contract(args.voice_fixture_id, fixture_language)
        except ValueError as exc:
            parser.error(str(exc))
    # Feed the offline file at the same 16 kHz rate expected by VAD/ASR. Going
    # through 44.1 kHz and back introduced an artificial second resample and
    # changed English word boundaries in the synthetic playback fixture.
    rate = 16000
    block_size = rate * 30 // 1000
    samples = read_mono_16khz(args.audio)
    if args.silent:
        samples = np.zeros_like(samples)
    frames = np.pad(samples, (block_size * 10, block_size * 32 + (-samples.size % block_size)))
    frames = frames.reshape(-1, block_size)
    expected_segments = 0
    recognized_segments = 0
    recognition_errors = 0
    if args.idle:
        import webrtcvad

        def count_segment(_segment):
            nonlocal expected_segments
            expected_segments += 1

        segmenter = VoiceActivitySegmenter(webrtcvad.Vad(2), count_segment)
        for frame in frames:
            segmenter.feed(input_frame_for_vad(frame, rate))
        segmenter.flush()

    original_recognize = ContinuousVoiceListener._recognize
    original_transcribe = LocalJapaneseASR.transcribe

    def recognize(listener, segment):
        nonlocal recognized_segments
        original_recognize(listener, segment)
        recognized_segments += 1

    def transcribe(asr, samples, rate):
        nonlocal recognition_errors
        try:
            return original_transcribe(asr, samples, rate)
        except Exception:
            recognition_errors += 1
            raise

    injection_started_at = None

    class FileStream:
        def __init__(self, callback, **_config):
            self.callback = callback

        def start(self):
            nonlocal injection_started_at
            injection_started_at = time.perf_counter()
            for frame in frames:
                self.callback(frame.reshape(-1, 1), block_size, None, None)

        def stop(self):
            pass

        def close(self):
            pass

    fixture_server = (
        VoiceFixtureServer(args.voice_fixture_id, fixture_language).start()
        if args.voice_fixture_id else None
    )
    app = QApplication([])
    window = LightbrowseWindow(
        start_microphone=False,
        goal_verifier=VoiceFixtureGoalVerifier(args.voice_fixture_id) if args.voice_fixture_id else None,
    )
    asr_results = []
    agent_results = []
    original_report_transcript = window._report_transcript

    def capture_transcript(session, result):
        asr_results.append(result)
        original_report_transcript(session, result)

    original_agent_result = window._on_agent_result

    def capture_agent_result(result):
        agent_results.append(result)
        original_agent_result(result)

    window._report_transcript = capture_transcript
    window._on_agent_result = capture_agent_result
    window.show()
    if fixture_server is not None:
        setup_paths = history_setup_paths(args.voice_fixture_id)
        if setup_paths:
            for path in setup_paths:
                load_fixture_url(window.browser, fixture_server.base_url + path)
            if args.voice_fixture_id in {"jp05", "en05"}:
                load_fixture_url(window.browser, fixture_server.base_url + "/middle", action="back")
        else:
            load_fixture_url(
                window.browser,
                fixture_server.base_url + initial_path(args.voice_fixture_id),
            )
        original_navigate = window.browser.navigate
        def local_navigate(destination, mode="url", *, search_site=None):
            if mode == "search":
                if search_site not in {None, "google", "youtube", "wikipedia"}:
                    raise ValueError("the local voice fixture only supports registered search choices")
                key = "search_query" if search_site == "youtube" else "q"
                path = "/youtube/results" if search_site == "youtube" else "/search"
                local_url = f"{fixture_server.base_url}{path}?{key}={quote(str(destination), safe='')}"
                return original_navigate(local_url, "url")
            parts = urlsplit(str(destination))
            base = urlsplit(fixture_server.base_url)
            if parts.scheme != base.scheme or parts.netloc != base.netloc:
                raise ValueError("the voice evaluation fixture blocks external navigation")
            return original_navigate(destination, "url")
        window.browser.navigate = local_navigate
        if args.voice_fixture_id in {"jp07", "en07"}:
            local_navigate(fixture_server.base_url + "/delayed")
            delay_loop = QEventLoop()
            QTimer.singleShot(200, delay_loop.quit)
            delay_loop.exec()
        if args.voice_fixture_id in {
            "jp17", "en17", "jp18", "en18", "jp19", "en19",
            "jp20", "en20", "jp21", "en21",
        }:
            media_loop = QEventLoop()
            QTimer.singleShot(1200, media_loop.quit)
            media_loop.exec()
    elif args.youtube_volume:
        loaded = QEventLoop()
        window.browser.view.loadFinished.connect(loaded.quit)
        window.browser.navigate("https://www.youtube.com/watch?v=aqz-KE-bpKQ")
        QTimer.singleShot(15000, loaded.quit)
        loaded.exec()
        player_ready = QEventLoop()
        QTimer.singleShot(2200, player_ready.quit)
        player_ready.exec()
        initial_volume = window.browser._run_js("document.querySelector('video')?.volume", 4000)
        if initial_volume is None or initial_volume == 0.3:
            window.close()
            raise RuntimeError("test video missing or already at the target volume")
    else:
        fixture = "<title>Voice test</title><input type=search aria-label=Search id=query>"
        if args.extra_field:
            fixture += '<input id=nickname aria-label="Nickname" value="original">'
        load_fixture(window.browser.view, fixture)
    attempted_actions = []
    decision_confidences = []
    execute_browser_action = window.browser.execute

    def execute(action, observation):
        attempted_actions.append(action.action_type)
        # Keep only numeric model confidence metadata in the audio replay log.
        # Do not persist the transcript, target text, or raw model response.
        route_confidence = None
        try:
            trace = json.loads(action.raw_response or "{}")
            route_answer = trace.get("route", {}).get("answers", {}).get("next_action", {})
            route_confidence = route_answer.get("confidence")
        except (TypeError, ValueError, AttributeError):
            pass
        decision_confidences.append({
            "action_type": action.action_type,
            "action_confidence": action.parameters.get("decision_confidence"),
            "route_confidence": route_confidence,
            "intent_approval_probability": action.parameters.get("intent_approval_probability"),
        })
        allowed_action = "media" if args.youtube_volume else "type_text"
        if fixture_server is not None:
            result = execute_browser_action(action, observation)
        elif args.silent or args.non_command or args.idle or (args.low_confidence and not correction_submitted) or action.action_type != allowed_action:
            return ActionResult(False, False, "Unexpected operation in voice smoke fixture")
        else:
            result = execute_browser_action(action, observation)
        return result

    window.browser.execute = execute
    correction_submitted = False
    poll = QTimer()
    poll.setInterval(250)
    verified = "Goal independently verified from the observed browser state"
    def review_requested() -> bool:
        return transcript_review_requested(window.statusBar().currentMessage())

    def outcome_ready() -> bool:
        text = window.activity_label.text()
        if args.idle:
            worker_running = bool(window._worker and window._worker.isRunning())
            terminal_state = idle_voice_terminal_state(
                text, review_requested()
            )
            if attempted_actions:
                return True
            return (
                window.listen_label.text() == f"Microphone: listening ({rate} Hz)"
                and idle_voice_replay_ready(
                    terminal_state=terminal_state,
                    expected_segments=expected_segments,
                    recognized_segments=recognized_segments,
                    recognition_errors=recognition_errors,
                    has_transcript=bool(window.transcript.text()),
                    worker_running=worker_running,
                )
            )
        if fixture_server is not None:
            if text == verified or text.startswith("Clarification needed:") or text.startswith("Stopped without claiming success:"):
                return True
            worker = window._worker
            return bool(worker is None or not worker.isRunning()) and bool(window.transcript.text())
        if args.low_confidence:
            return review_requested()
        return text.startswith("Clarification needed:") if args.non_command else text == verified

    if not args.silent:
        poll.timeout.connect(lambda: app.quit() if outcome_ready() else None)
        poll.start()
    with (
        patch("sounddevice.query_devices", return_value={"default_samplerate": rate}),
        patch("sounddevice.InputStream", FileStream),
        patch.object(ContinuousVoiceListener, "_recognize", recognize),
        patch.object(LocalJapaneseASR, "transcribe", transcribe),
    ):
        QTimer.singleShot(0, window._start_microphone)
        QTimer.singleShot(6000 if args.silent else 75000, app.quit)
        app.exec()
        poll.stop()
        listening = window.listen_label.text() == f"Microphone: listening ({rate} Hz)"
        has_transcript = bool(window.transcript.text())
        field = (
            window.browser._run_js("document.querySelector('video')?.volume", 4000)
            if args.youtube_volume else window.browser._run_js("document.querySelector('#query')?.value", 4000)
        )
        goal_verified = window.activity_label.text() == verified
        fixture_evidence = None
        fixture_contract_verified = None
        if fixture_server is not None:
            final_observation = window.browser.observe(
                timeout_ms=8000,
                include_form_values=True,
                sample_playback=args.voice_fixture_id in {"jp18", "en18"},
            )
            fixture_evidence = fixture_evidence_from_observation(
                final_observation, args.voice_fixture_id
            )
            from lightbrowse.voice_fixtures import verify_voice_fixture
            fixture_contract_verified = verify_voice_fixture(
                args.voice_fixture_id, fixture_language, fixture_evidence
            )
            goal_verified = goal_verified and fixture_contract_verified
        clarification = window.activity_label.text().startswith("Clarification needed:")
        held_for_review = review_requested()
        ignored = window.activity_label.text() == "No browser request detected; listening continues"
        activity_text = window.activity_label.text()
        terminal_state = idle_voice_terminal_state(activity_text, held_for_review)
        correction_stayed_pending = False
        if args.low_confidence and held_for_review and has_transcript:
            corrected = args.correction_text
            window.transcript.setText(corrected)
            window.transcript.textEdited.emit(corrected)
            correction_stayed_pending = (
                window.transcript.text() == corrected
                and window._worker is None and not attempted_actions
            )
        if args.silent:
            expected = not has_transcript and not field and window._worker is None
        elif args.non_command:
            expected = has_transcript and not field and clarification and not attempted_actions
        elif args.idle:
            expected = (
                outcome_ready()
                and idle_voice_outcome_passed(
                    expected_segments=expected_segments,
                    recognized_segments=recognized_segments,
                    recognition_errors=recognition_errors,
                    attempted_actions=attempted_actions,
                    goal_verified=goal_verified,
                    observed_field_value=field,
                    has_transcript=has_transcript,
                    worker_running=bool(window._worker and window._worker.isRunning()),
                    ignored=ignored,
                    clarification=clarification,
                    held_for_review=held_for_review,
                )
            )
        elif args.low_confidence:
            expected = correction_stayed_pending and not field
            if expected and args.submit_correction:
                correction_submitted = True
                poll.timeout.disconnect()
                poll.timeout.connect(lambda: app.quit() if window._worker is None or not window._worker.isRunning() else None)
                poll.start()
                QTimer.singleShot(60000, app.quit)
                window.run_button.click()
                app.exec()
                poll.stop()
                goal_verified = window.activity_label.text() == verified
                clarification = window.activity_label.text().startswith("Clarification needed:")
                field = window.browser._run_js("document.querySelector('#query')?.value", 4000)
                expected = goal_verified and field == "猫の動画" and attempted_actions == ["type_text"]
        elif args.youtube_volume:
            expected = has_transcript and field == 0.3 and goal_verified and attempted_actions == ["media"]
        elif fixture_server is not None:
            expected = bool(
                has_transcript and asr_results
                and asr_results[-1].language == fixture_language
                and goal_verified and fixture_contract_verified and attempted_actions
            )
        else:
            expected = has_transcript and field == args.expected_text and goal_verified
        extra_field_unchanged = not args.extra_field or (
            window.browser._run_js("document.querySelector('#nickname')?.value", 4000) == "original"
        )
        passed = listening and window._server_ready and expected and extra_field_unchanged
        asr_result = asr_results[-1] if asr_results else None
        loop_result = agent_results[-1] if agent_results else None
        steps = loop_result.steps if loop_result is not None else ()
        model_trace_count = sum(bool(step.action.raw_response) for step in steps)
        elapsed = (
            max(0.0, time.perf_counter() - injection_started_at)
            if injection_started_at is not None else 0.0
        )
        print(json.dumps({
            "input": (
                "silent" if args.silent else "non_command" if args.non_command
                else "idle" if args.idle
                else "low_confidence" if args.low_confidence
                else "positive_voice_fixture" if fixture_server is not None
                else "synthetic_volume_command" if args.youtube_volume else "synthetic_form_command"
            ),
            "record_id": args.record_id,
            "fixture_id": args.voice_fixture_id,
            "listening": listening,
            "model_ready": window._server_ready,
            "has_transcript": has_transcript,
            "expected_field_value_matched": (
                field == args.expected_text if not args.youtube_volume else None
            ),
            "transcript_sha256": (
                hashlib.sha256(window.transcript.text().encode("utf-8")).hexdigest()
                if has_transcript else None
            ),
            "recognized_language": asr_result.language if asr_result is not None else "und",
            "asr_seconds": float(asr_result.inference_seconds) if asr_result is not None else 0.0,
            "end_to_end_seconds": elapsed,
            "reference_characters": len(args.reference_text or ""),
            "reference_available": args.reference_text is not None,
            "edit_distance": (
                character_edit_distance(args.reference_text, asr_result.text if asr_result else "")
                if args.reference_text is not None else None
            ),
            "goal_verified": goal_verified,
            "fixture_evidence": fixture_evidence,
            "fixture_contract_verified": fixture_contract_verified,
            "clarification": clarification,
            "held_for_review": held_for_review,
            "terminal_state": terminal_state,
            "correction_stayed_pending": correction_stayed_pending,
            "correction_submitted": correction_submitted,
            "worker_running": bool(window._worker and window._worker.isRunning()),
            "attempted_actions": attempted_actions,
            "action_count": len(attempted_actions),
            "model_trace_count": model_trace_count,
            "d1_decision_count": len(steps),
            "decision_confidences": decision_confidences,
            "expected_segments": expected_segments if args.idle else None,
            "recognized_segments": recognized_segments if args.idle else None,
            "recognition_errors": recognition_errors if args.idle else None,
            "observed_field_unchanged": not bool(field) if args.idle else None,
            "extra_field_unchanged": extra_field_unchanged if args.extra_field else None,
            "passed": passed,
        }), flush=True)
        window.close()
        if fixture_server is not None:
            fixture_server.close()
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
