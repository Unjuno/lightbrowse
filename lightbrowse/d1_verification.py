"""D1-assisted goal and spoken-value verification."""

from __future__ import annotations

import base64
from typing import Any, Callable, Mapping, Sequence

from .agent_loop import GoalCheck, Observation
from .live_goal_verifier import form_value_postconditions, normalized_target_terms
from .d1_client import D1SystemOneClient
from .d1_protocol import *  # noqa: F403


class D1GoalVerifier:
    """A distinct D1 typed yes/no pass; never trusts the planner's `finish` choice."""

    def __init__(
        self,
        client: D1SystemOneClient,
        threshold: float = 0.90,
        *,
        translate_goal: Callable[[str], str] | None = None,
        input_audio_wav: bytes | None = None,
        input_language: str | None = None,
    ) -> None:
        if not 0.5 < threshold <= 1.0:
            raise ValueError("goal verification threshold must be above 0.5 and at most 1")
        self.client = client
        self.threshold = threshold
        self.translate_goal = translate_goal
        self.input_audio_wav = input_audio_wav
        self.input_language = input_language

    def check(self, goal: str, observation: Observation) -> GoalCheck:
        model_goal = self.translate_goal(goal).strip() if self.translate_goal else goal
        visible_text = observation.dom_summary
        marker = "Page text (untrusted content):"
        if marker in visible_text:
            visible_text = visible_text.split(marker, 1)[1]
        visible_text = visible_text.split("Visible actionable elements (", 1)[0].strip()[:1200]
        audio_guidance = (
            "元の日本語音声と文字起こしの両方を確認し、音声を正としてください。"
            if self.input_audio_wav is not None and self.input_language == "ja"
            else "Compare the current page against the original spoken audio as well as its transcript; the audio is authoritative. "
        )
        request: dict[str, Any] = {
            "state": {
                "goal": goal,
                "original_user_goal": goal,
                "current_url": _safe_model_url(observation.url),
                "current_title": observation.title,
                "current_visible_page_text": visible_text,
            },
            "questions": {
                "goal_reached": {
                    "type": "noul",
                    "instructions": (
                        "Judge only the current browser state, not the previous action or its intended effect. "
                        "First determine whether the user's request specifies a browser outcome at all. "
                        "The original request is authoritative; any machine translation is auxiliary and may be inaccurate. "
                        + (audio_guidance if self.input_audio_wav is not None else "")
                        + "Greetings, acknowledgments, factual statements, comments, incomplete fragments, and unclear speech are not completed browser goals. "
                        + "A short transcript or a page containing a related word is not evidence that a goal is complete. "
                        + "For an unclear or non-actionable utterance, return false so the planner can ask the user what they want. "
                        + "Compare the requested end result with the current URL, page title, visible page text, and screenshot. "
                        + "Return true only when the user explicitly requested an outcome and current page evidence directly confirms that same outcome. "
                        + "For example, opening a requested page requires seeing that destination in the current page state; "
                        + "merely clicking a link is not enough."
                    ),
                    "criteria": {
                        "true": "Current page evidence directly confirms the user's requested end result.",
                        "false": "The requested end result is not yet clearly confirmed by current page evidence.",
                    },
                }
            },
        }
        if model_goal and model_goal != goal:
            request["state"]["translated_goal_for_reference"] = model_goal
        if observation.screenshot is not None:
            encoded = base64.b64encode(observation.screenshot).decode("ascii")
            request["images"] = [f"data:{observation.screenshot_mime};base64,{encoded}"]
        if self.input_audio_wav is not None:
            request = _attach_input_audio(request, self.input_audio_wav)
        response = self.client.request(request)
        probability = parse_systemone_noul(response, "goal_reached")
        achieved = probability >= self.threshold
        return GoalCheck(
            achieved=achieved,
            evidence=f"separate D1 goal check p(true)={probability:.4f}; threshold={self.threshold:.2f}",
        )


class D1AudioFieldVerifier:
    """Check live dictated field values against D1-approved input evidence."""

    def __init__(
        self, client: D1SystemOneClient, audio_wav: bytes, *, input_language: str | None = None
    ) -> None:
        self.client = client
        self.audio_wav = audio_wav
        self.input_language = input_language

    def check(
        self,
        goal: str,
        observation: Observation,
        approved_values: Sequence[Mapping[str, Any]] | None = None,
    ) -> GoalCheck:
        if approved_values is not None:
            return self._check_d1_approved_page_values(goal, observation, approved_values)
        conditions = form_value_postconditions(goal)
        if not conditions:
            return GoalCheck(False, "no exact spoken field value could be checked", verifiable=False, requires_user=True)
        comparisons: list[dict[str, str]] = []
        used_fields: set[str] = set()
        for target, transcript_value in conditions:
            terms = normalized_target_terms(target.removesuffix("欄"))
            generic_field_targets = {"ボックス", "フィールド", "エディター", "エリア", "入力欄", "テキスト欄"}
            if target in generic_field_targets:
                editable_roles = {"searchbox", "textbox", "textarea", "contenteditable", "combobox"}
                matches = [
                    candidate_id
                    for candidate_id, role in observation.candidate_roles.items()
                    if candidate_id in observation.form_values
                    and candidate_id not in used_fields
                    and role.casefold() in editable_roles
                ]
            else:
                matches = [
                candidate_id
                for candidate_id, description in observation.candidate_descriptions.items()
                if candidate_id in observation.form_values
                and candidate_id not in used_fields
                and terms
                and all(term in description.casefold() for term in terms)
                ]
            if len(matches) != 1:
                return GoalCheck(
                    False,
                    f"could not uniquely identify the observed {target!r} field for audio verification",
                    verifiable=False,
                    requires_user=True,
                )
            candidate_id = matches[0]
            used_fields.add(candidate_id)
            comparisons.append({
                "field": observation.candidate_descriptions[candidate_id][:180],
                "observed_value": observation.form_values[candidate_id],
            })
        if self.input_language == "ja":
            task = "日本語音声の入力指示から、ブラウザーへ入力する値を観測値と照合する。"
            instructions = (
                "元の日本語音声を聞き、ブラウザーへの操作指示と、入力欄へ入れるよう指定された値を区別してください。"
                "例えば「検索欄に[値]と入力して」では、「検索欄に」「と入力して」は操作指示で、[値]だけが入力対象です。"
                "具体例では「検索欄に和風パスタの作り方と入力して」の入力対象は「和風パスタの作り方」です。"
                "「検索欄へ、函館の天気予報を入力して」では「函館の天気予報」が入力値で、「検索欄へ」は入力先、読点は話す間の区切りです。"
                "値の直後の「と」「を」は入力動作につなぐ助詞です。「と入れてください」も同じ境界を示すため、入力値の一部として扱わないでください。"
                "observed_fieldsの各値を、音声に含まれる対応する入力対象の値と比較してください。"
                "ASRの文字起こしは使わず、観測値が音声で指定された値全体と一致する場合だけmatchesです。"
                "同じ語のかな・漢字の表記差は許容します。語の追加、欠落、別の値はmismatch、"
                "音声から値を聞き取れない場合はuncertainです。"
            )
            choices = {
                "matches": "観測した各入力欄の値が、音声で指定された入力値と一致する。",
                "mismatch": "観測した入力欄の値が、音声で指定された入力値と異なるか一部が欠けている。",
                "uncertain": "音声から入力値を明確に特定できない。",
            }
        else:
            task = "Compare original English speech with the observed browser field values."
            instructions = (
                "Listen to the original spoken audio and distinguish the browser instruction from the value to enter. "
                "For example, in 'type [value] in the search box', 'type' and 'in the search box' are instructions; "
                "only [value] belongs in the field. Compare each observed_fields value with the corresponding complete "
                "dictated value, not with the whole command. Ignore any ASR transcript. Choose matches only when each "
                "field contains the complete spoken value with no changed, added, or omitted content words. "
                "Choose mismatch for a different or incomplete value, and uncertain when the audio is unclear."
            )
            choices = {
                "matches": "Every observed field value matches its complete dictated value.",
                "mismatch": "One or more observed field values differ from or omit spoken content.",
                "uncertain": "The audio does not make every intended value clear.",
            }
        request = _attach_input_audio({
            "state": {
                # Do not repeat the possibly mistranscribed value to D1 here.
                # Doing so anchors the audio comparison to ASR and can turn a
                # confidently entered recognition error into a false success.
                "task": task,
                "observed_fields": comparisons,
            },
            "questions": {
                "spoken_field_values": {
                    "type": "choice",
                    "instructions": instructions,
                    "criteria": choices,
                }
            },
        }, self.audio_wav)
        response = self.client.request(request)
        choice = parse_systemone_choice(response, choices, "spoken_field_values")
        answer = choice.raw_response.get("answers", {}).get("spoken_field_values", {})
        probabilities = answer.get("probabilities", {}) if isinstance(answer, Mapping) else {}
        match_probability = probabilities.get("matches", 0.0) if isinstance(probabilities, Mapping) else 0.0
        mismatch_probability = probabilities.get("mismatch", 0.0) if isinstance(probabilities, Mapping) else 0.0
        uncertain_probability = probabilities.get("uncertain", 0.0) if isinstance(probabilities, Mapping) else 0.0
        margin = match_probability - max(mismatch_probability, uncertain_probability)
        if (
            choice.choice_id != "matches"
            or match_probability < MIN_AUDIO_TRANSCRIPT_MATCH_PROBABILITY
            or margin < MIN_AUDIO_TRANSCRIPT_MATCH_MARGIN
        ):
            return GoalCheck(
                False,
                f"D1 could not verify the observed field value against original speech (choice={choice.choice_id}, confidence={match_probability:.3f}); review the transcript",
                requires_user=True,
            )
        return GoalCheck(
            True,
            f"D1 compared the observed field value with original speech (match probability={match_probability:.3f})",
        )

    @staticmethod
    def _check_d1_approved_page_values(
        goal: str,
        observation: Observation,
        approved_values: Sequence[Mapping[str, Any]],
    ) -> GoalCheck:
        """Verify the live field still matches the D1-approved value and target."""
        conditions = form_value_postconditions(goal)
        if not approved_values:
            return GoalCheck(
                False,
                "no D1-approved spoken value is available for an independent field check",
                verifiable=False,
                requires_user=True,
            )
        editable_roles = {"searchbox", "textbox", "textarea", "contenteditable", "combobox"}
        editable_ids = {
            candidate_id
            for candidate_id, role in observation.candidate_roles.items()
            if candidate_id in observation.form_values and role.casefold() in editable_roles
        }
        if not conditions:
            # ASR can damage the field grammar itself (for example, inserting a
            # stray digit between a Japanese field name and its dictated value).
            # In that case the fallback is still independently constrained:
            # every typed value must already have passed D1's original-audio
            # preflight, and the current editable DOM field must still match the
            # same description/role and contain that exact approved value.
            used_fields: set[str] = set()
            for approval in approved_values:
                role = str(approval.get("role", "")).casefold()
                description = str(approval.get("field", "")).casefold()
                target_id = str(approval.get("target_id", ""))
                value = approval.get("value")
                if role not in editable_roles or not isinstance(value, str) or not value:
                    return GoalCheck(
                        False,
                        "D1-approved spoken field evidence is incomplete",
                        verifiable=False,
                        requires_user=True,
                    )
                matches = {
                    candidate_id
                    for candidate_id in editable_ids - used_fields
                    if observation.candidate_roles.get(candidate_id, "").casefold() == role
                    and (
                        candidate_id == target_id
                        or (
                            bool(description)
                            and observation.candidate_descriptions.get(candidate_id, "").casefold() == description
                        )
                    )
                }
                if len(matches) != 1:
                    return GoalCheck(
                        False,
                        "could not uniquely identify the current field that received a D1-approved spoken value",
                        verifiable=False,
                        requires_user=True,
                    )
                candidate_id = next(iter(matches))
                if observation.form_values[candidate_id] != value:
                    return GoalCheck(
                        False,
                        "observed field does not match its D1-approved spoken value",
                        requires_user=True,
                    )
                used_fields.add(candidate_id)
            return GoalCheck(
                False,
                "the ASR goal could not identify the dictated value; ask the user to review it",
                verifiable=False,
                requires_user=True,
            )
        used_fields: set[str] = set()
        used_approvals: set[int] = set()
        for target, expected_value in conditions:
            terms = normalized_target_terms(target.removesuffix("欄"))
            candidate_ids = {
                candidate_id
                for candidate_id in editable_ids
                if candidate_id not in used_fields
                and terms
                and all(term in observation.candidate_descriptions.get(candidate_id, "").casefold() for term in terms)
            }
            matching_approvals = [
                (index, item)
                for index, item in enumerate(approved_values)
                if index not in used_approvals
                and (
                    item.get("value") == expected_value
                    or item.get("target_id") in editable_ids
                    or str(item.get("field", "")).casefold() in {
                        observation.candidate_descriptions.get(candidate_id, "").casefold()
                        for candidate_id in editable_ids
                    }
                )
            ]
            if len(candidate_ids) != 1 and len(matching_approvals) == 1:
                saved_target_id = str(matching_approvals[0][1].get("target_id", ""))
                saved_role = str(matching_approvals[0][1].get("role", "")).casefold()
                if (
                    saved_target_id in editable_ids
                    and observation.candidate_roles.get(saved_target_id, "").casefold() == saved_role
                ):
                    candidate_ids = {saved_target_id}
                saved_field = str(matching_approvals[0][1].get("field", "")).casefold()
                if len(candidate_ids) != 1 and saved_field:
                    described_matches = {
                        candidate_id
                        for candidate_id in editable_ids
                        if candidate_id not in used_fields
                        and observation.candidate_descriptions.get(candidate_id, "").casefold() == saved_field
                    }
                    candidate_ids = described_matches
            if len(candidate_ids) != 1 and len(conditions) == 1 and len(matching_approvals) == 1 and len(editable_ids) == 1:
                candidate_ids = editable_ids - used_fields
            if len(candidate_ids) != 1 or len(matching_approvals) != 1:
                return GoalCheck(
                    False,
                    f"could not uniquely match the current {target!r} field to a D1-approved value",
                    verifiable=False,
                    requires_user=True,
                )
            candidate_id = next(iter(candidate_ids))
            approval_index, approval = matching_approvals[0]
            observed_value = observation.form_values[candidate_id]
            if observed_value != approval.get("value"):
                return GoalCheck(
                    False,
                    f"observed {target!r} field does not match the D1-approved spoken value",
                    requires_user=True,
                )
            used_fields.add(candidate_id)
            used_approvals.add(approval_index)
        if len(used_approvals) != len(approved_values):
            return GoalCheck(
                False,
                "the observed goal omits one or more D1-approved spoken field values",
                requires_user=True,
            )
        primary_values = sorted(
            " ".join(value.split()).casefold() for _target, value in conditions
        )
        for alternative in observation.voice_text_alternatives:
            alternative_conditions = form_value_postconditions(alternative)
            alternative_values = sorted(
                " ".join(value.split()).casefold()
                for _target, value in alternative_conditions
            )
            if not alternative_values or alternative_values != primary_values:
                return GoalCheck(
                    False,
                    "English ASR models disagree on the dictated field value; review the text",
                    requires_user=True,
                )
        return GoalCheck(
            True,
            "current page fields match the D1-approved values and targets",
        )
