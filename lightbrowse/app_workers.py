"""Qt worker objects for browser goals and local model setup."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .agent_loop import AgentLoop
from .agent_loop_types import Action, ActionResult, GoalCheck, Observation
from .browser_actions import offer_browser_actions
from .d1_decision import D1Planner
from .d1_transport import D1SystemOneClient
from .d1_verifiers import D1AudioFieldVerifier
from .goal_state_verifier import LiveGoalVerifier
from .goal_language import (
    is_form_entry_only_goal,
    needs_form_values,
    with_approved_search_query,
)
from .provisioning import provision_local_assets

AUTO_MICROPHONE_DECISION_CONTEXT = (
    "Input origin: this text was submitted automatically after the editable transcript window for continuous "
    "microphone input. The user may have corrected it. The current text is the request to evaluate, but it may "
    "still be incidental speech or contain recognition errors. Decide from the words and current browser state "
    "whether they clearly ask for a browser action. A clear direct or goal-oriented browser request is actionable "
    "even though submission was automatic; a greeting, unrelated statement, or genuinely unclear request is not. "
    "Choose an action for a clear request, and ask_user when intent cannot be determined."
)


@dataclass
class _BridgeRequest:
    event: threading.Event
    result: object = None
    error: Exception | None = None

    @classmethod
    def create(cls):
        return cls(threading.Event())


class _AgentWorker(QThread):
    observation_requested = Signal(object)
    action_requested = Signal(object, object, object)
    progress = Signal(str)
    result_ready = Signal(object)
    failure = Signal(str)

    def __init__(
        self, goal: str, client: D1SystemOneClient, translate_goal,
        decision_context: str | None = None, input_audio_wav: bytes | None = None,
        input_language: str | None = None, input_requires_review: bool = False,
        input_alternative_transcript: str | None = None, goal_verifier=None, parent=None,
    ) -> None:
        super().__init__(parent)
        self.goal = goal
        self.client = client
        self.translate_goal = translate_goal
        self.decision_context = decision_context
        self.input_audio_wav = input_audio_wav
        self.input_language = input_language
        self.input_requires_review = input_requires_review
        self.input_alternative_transcript = input_alternative_transcript
        self.goal_verifier = goal_verifier
        self._cancel_requested = threading.Event()
        self._verify_spoken_fields = False

    @property
    def cancel_requested(self) -> bool:
        return self._cancel_requested.is_set()

    def cancel(self) -> None:
        self._cancel_requested.set()

    def _request(self, signal, *args):
        pending = _BridgeRequest.create()
        signal.emit(*args, pending)
        if not pending.event.wait(30):
            raise TimeoutError("Browser UI did not answer the observation/action request")
        if pending.error is not None:
            raise pending.error
        return pending.result

    def run(self) -> None:
        try:
            live_verifier = self.goal_verifier or LiveGoalVerifier()
            audio_field_verifier = (
                D1AudioFieldVerifier(
                    self.client,
                    self.input_audio_wav,
                    input_language=self.input_language,
                )
                if self.input_audio_wav is not None else None
            )
            spoken_text_was_entered = False
            approved_spoken_values: list[dict[str, str | None]] = []
            approved_spoken_search: tuple[str, str] | None = None
            last_goal_check: GoalCheck | None = None

            def verify(goal: str, observation: Observation) -> GoalCheck:
                nonlocal last_goal_check
                verification_goal = goal
                if approved_spoken_search is not None:
                    search_site, approved_query = approved_spoken_search
                    verification_goal = with_approved_search_query(
                        goal, search_site, approved_query
                    )
                check = live_verifier.check(verification_goal, observation)
                verified = check
                form_entry_only = is_form_entry_only_goal(verification_goal)
                if (
                    audio_field_verifier is not None
                    and (needs_form_values(verification_goal) or spoken_text_was_entered)
                ):
                    # Before D1 has typed anything, an empty/unmet field is
                    # normal. Do not turn that intermediate observation into
                    # a clarification; the audio check becomes a gate once a
                    # candidate value exists or the live goal already passes.
                    if not spoken_text_was_entered and not check.achieved:
                        last_goal_check = check
                        return check
                    try:
                        audio_check = audio_field_verifier.check(
                            verification_goal,
                            observation,
                            tuple(approved_spoken_values) if spoken_text_was_entered else None,
                        )
                        if form_entry_only or check.achieved or not audio_check.achieved:
                            # ASR text may have been corrected by D1 against
                            # the original audio. For dictated forms, the
                            # approved audio value plus the live field state is
                            # the completion contract; the ASR-derived value
                            # must not veto or falsely certify it.
                            verified = audio_check
                    except Exception:
                        # Do not report dictation complete unless the current
                        # field state matches a value D1 approved against audio.
                        verified = GoalCheck(
                            False,
                            "D1 could not validate the observed form value against original speech; review the transcript",
                            requires_user=True,
                        )
                last_goal_check = verified
                return verified

            planner = D1Planner(
                self.client,
                lambda observation: offer_browser_actions(
                    observation, self.goal,
                    allow_finish=bool(last_goal_check and last_goal_check.achieved),
                ),
                translate_goal=self.translate_goal,
                decision_context=self.decision_context,
                require_intent_approval=self.decision_context == AUTO_MICROPHONE_DECISION_CONTEXT,
                input_audio_wav=self.input_audio_wav,
                input_language=self.input_language,
                input_requires_review=self.input_requires_review,
                verify_visual_clicks=True,
            )

            def observe() -> Observation:
                self.progress.emit("Observing browser page")
                return self._request(self.observation_requested)

            def execute(action: Action, observation: Observation) -> ActionResult:
                nonlocal spoken_text_was_entered, approved_spoken_search
                self.progress.emit(f"D1 selected: {action.action_type}")
                result = self._request(self.action_requested, action, observation)
                if (
                    result.success
                    and action.action_type == "navigate"
                    and action.parameters.get("mode") == "search"
                    and isinstance(action.parameters.get("search_site"), str)
                    and action.parameters.get("spoken_value_preflight_approved")
                    == action.parameters.get("destination")
                ):
                    approved_spoken_search = (
                        action.parameters["search_site"],
                        action.parameters["destination"],
                    )
                if action.action_type == "type_text" and result.success:
                    spoken_text_was_entered = True
                    self._verify_spoken_fields = True
                    text = action.parameters.get("text")
                    approved_text = action.parameters.get("spoken_value_preflight_approved")
                    if isinstance(text, str) and text and approved_text == text:
                        field = observation.candidate_descriptions.get(action.target_id or "", "")
                        role = observation.candidate_roles.get(action.target_id or "")
                        approval = {
                            "target_id": action.target_id,
                            "field": field,
                            "role": role,
                            "value": text,
                        }
                        approved_spoken_values[:] = [
                            existing for existing in approved_spoken_values
                            if not (
                                existing.get("field") == field
                                and existing.get("role") == role
                            )
                        ]
                        approved_spoken_values.append(approval)
                return result

            loop = AgentLoop(
                observe,
                planner,
                execute,
                verify,
                max_actions=12,
                is_cancelled=self._cancel_requested.is_set,
            )
            self.result_ready.emit(loop.run(self.goal))
        except Exception as exc:
            self.failure.emit(str(exc))





class _AssetSetupWorker(QThread):
    progress = Signal(str)
    succeeded = Signal()
    failure = Signal(str)

    def __init__(self, model_dir: Path, root: Path, parent=None, *, runtime_backend: str = "cpu") -> None:
        super().__init__(parent)
        self.model_dir = model_dir
        self.root = root
        self.runtime_backend = runtime_backend

    def run(self) -> None:
        try:
            provision_local_assets(
                self.model_dir,
                root=self.root,
                progress=self.progress.emit,
                runtime_backend=self.runtime_backend,
            )
            self.succeeded.emit()
        except Exception as exc:
            self.failure.emit(f"Local model setup failed: {exc}")


