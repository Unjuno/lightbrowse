"""Background workers for model setup and browser-goal execution."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from .agent_loop import Action, ActionResult, AgentLoop, GoalCheck, Observation
from .browser_actions import offer_browser_actions
from .d1_decision import D1AudioFieldVerifier, D1Planner, D1SystemOneClient
from .live_goal_verifier import (
    LiveGoalVerifier,
    form_value_postconditions,
    is_form_entry_only_goal,
    needs_form_values,
    with_approved_search_query,
)
from .provisioning import ProvisioningCancelled, provision_local_assets

AUTO_MICROPHONE_DECISION_CONTEXT = (
    "Input origin: this text was submitted automatically after the editable transcript window for continuous "
    "microphone input. The user may have corrected it. The current text is the request to evaluate, but it may "
    "still be incidental speech or contain recognition errors. Decide from the words and current browser state "
    "whether they clearly ask for a browser action. A clear direct or goal-oriented browser request is actionable "
    "even though submission was automatic; a greeting, unrelated statement, or genuinely unclear request is not. "
    "A bare phrase or statement is not a browser request, even if it could be typed into a search box. "
    "For example, ‘札幌スクーリングへ行く’ is only a spoken statement: do not infer a request to search, type, "
    "or navigate from it. Wait for the user to ask for a browser task. "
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

class _Signals(QObject):
    transcript = Signal(int, object)
    microphone_status = Signal(str)
    microphone_level = Signal(float)
    error = Signal(str)
    model_status = Signal(str)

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
        input_alternative_transcript: str | None = None, parent=None,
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
            live_verifier = LiveGoalVerifier()
            audio_field_verifier = (
                D1AudioFieldVerifier(
                    self.client,
                    self.input_audio_wav,
                    input_language=self.input_language,
                )
                if self.input_audio_wav is not None else None
            )
            spoken_value_was_entered = False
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
                    and (needs_form_values(verification_goal) or spoken_value_was_entered)
                ):
                    requested_fields = form_value_postconditions(verification_goal)
                    if (
                        not form_entry_only
                        and requested_fields
                        and len(approved_spoken_values) < len(requested_fields)
                    ):
                        # A composite form goal is checked after all requested
                        # values have been approved and entered. The live
                        # verifier remains authoritative for completion, but
                        # its partial state must not be turned into a user
                        # clarification while D1 is still filling later fields.
                        pending = GoalCheck(
                            False,
                            "waiting for D1 to approve and enter every requested spoken field value",
                            verifiable=check.verifiable,
                        )
                        last_goal_check = pending
                        return pending
                    # Before D1 has typed anything, an empty/unmet field is
                    # normal. Do not turn that intermediate observation into
                    # a clarification; the audio check becomes a gate once a
                    # candidate value exists or the live goal already passes.
                    if not spoken_value_was_entered and not check.achieved:
                        last_goal_check = check
                        return check
                    try:
                        audio_check = audio_field_verifier.check(
                            verification_goal,
                            observation,
                            tuple(approved_spoken_values) if spoken_value_was_entered else None,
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
                nonlocal spoken_value_was_entered, approved_spoken_search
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
                if action.action_type in {"type_text", "select_option"} and result.success:
                    spoken_value_was_entered = True
                    self._verify_spoken_fields = True
                    text = action.parameters.get(
                        "text" if action.action_type == "type_text" else "option"
                    )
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
    cancelled = Signal()

    def __init__(self, model_dir: Path, root: Path, parent=None, *, runtime_backend: str = "cpu") -> None:
        super().__init__(parent)
        self.model_dir = model_dir
        self.root = root
        self.runtime_backend = runtime_backend
        self._cancel_requested = threading.Event()

    def cancel(self) -> None:
        self._cancel_requested.set()

    def run(self) -> None:
        try:
            provision_local_assets(
                self.model_dir,
                root=self.root,
                progress=self.progress.emit,
                runtime_backend=self.runtime_backend,
                cancellation=self._cancel_requested,
            )
            self.succeeded.emit()
        except ProvisioningCancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.failure.emit(f"Local model setup failed: {exc}")
