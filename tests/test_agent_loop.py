import unittest
import threading
from unittest.mock import patch

from lightbrowse.agent_loop import (
    Action,
    ActionResult,
    AgentLoop,
    GoalCheck,
    Observation,
    LoopStatus,
)
from lightbrowse.goal_state_verifier import LiveGoalVerifier


class FakeBrowser:
    def __init__(self):
        self.url = "https://example.test/"
        self.observation_number = 0
        self.actions = []

    def observe(self):
        self.observation_number += 1
        candidates = ("download-link",) if self.url.endswith("/") else ()
        return Observation(
            observation_id=f"obs-{self.observation_number}",
            url=self.url,
            candidates=candidates,
        )

    def execute(self, action, observation):
        self.actions.append((action, observation.observation_id))
        if action.action_type == "click" and action.target_id == "download-link":
            self.url = "https://example.test/downloads/"
            return ActionResult(success=True, state_changed=True, message="link opened")
        return ActionResult(success=True, state_changed=False, message="no page change")


class FakePlanner:
    def __init__(self, actions):
        self.actions = list(actions)
        self.calls = []

    def decide(self, goal, observation, history):
        self.calls.append((goal, observation.observation_id, tuple(history)))
        return self.actions.pop(0)


class FakeVerifier:
    def __init__(self):
        self.observations = []

    def check(self, goal, observation):
        self.observations.append(observation.observation_id)
        reached = observation.url.endswith("/downloads/")
        return GoalCheck(achieved=reached, evidence=observation.url)


def click(observation_id, target_id):
    return Action(
        action_type="click",
        observation_id=observation_id,
        target_id=target_id,
    )


class AgentLoopTests(unittest.TestCase):
    def test_ignore_action_ends_without_executing_or_claiming_goal_completion(self):
        browser = FakeBrowser()
        observation = browser.observe()
        planner = FakePlanner([Action("ignore", observation.observation_id)])
        loop = AgentLoop(
            browser.observe, planner, browser.execute, FakeVerifier().check,
        )

        result = loop.run("Hello, how are you?")

        self.assertEqual(result.status, LoopStatus.IGNORED)
        self.assertFalse(result.goal_check.achieved)
        self.assertEqual(browser.actions, [])
        self.assertEqual(len(result.steps), 1)

    def test_unsupported_key_is_rejected_before_browser_execution(self):
        browser = FakeBrowser()
        observation = browser.observe()
        action = Action(
            action_type="press_key", observation_id=observation.observation_id,
            parameters={"key": "ALT+F4"},
        )
        class InvalidKeyPlanner:
            def __init__(self):
                self.calls = 0

            def decide(self, _goal, current, _history):
                self.calls += 1
                if self.calls == 1:
                    return Action("press_key", current.observation_id, parameters={"key": "ALT+F4"})
                return Action("ask_user", current.observation_id, parameters={"question": "clarify"})

        planner = InvalidKeyPlanner()
        result = AgentLoop(browser.observe, planner, browser.execute,
                           lambda _goal, _observation: GoalCheck(False), max_actions=1).run("edit page")
        self.assertEqual(result.steps[0].validation_error, "unsupported_key")
        self.assertEqual(browser.actions, [])

    def test_repeated_page_cycle_stops_after_one_d1_recovery_attempt(self):
        page_index = 0
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            page = "alpha" if page_index == 0 else "beta"
            target = f"obs-{observation_number}:e0"
            return Observation(
                f"obs-{observation_number}",
                f"https://example.test/{page}",
                title=page.title(),
                candidates=(target,),
                candidate_roles={target: "link"},
                candidate_descriptions={target: f"link {page} next"},
                dom_summary=(
                    f"Page text (untrusted content):\n{page}\n"
                    "Visible actionable elements (1; omitted=0):\n"
                    f"e0 link {page} next rect=0,0,20,20"
                ),
            )

        class CyclePlanner:
            def __init__(self):
                self.seen = []

            def decide(self, _goal, observation, _history):
                self.seen.append(observation)
                return click(observation.observation_id, observation.candidates[0])

        def execute(_action, _observation):
            nonlocal page_index
            page_index = 1 - page_index
            return ActionResult(True, True, "navigated")

        planner = CyclePlanner()
        result = AgentLoop(
            observe,
            planner,
            execute,
            lambda _goal, _observation: GoalCheck(False),
            max_actions=10,
        ).run("Find the requested page")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 4)
        self.assertTrue(any(state.recovery_context for state in planner.seen))
        self.assertIn("recovery context", result.reason)

    def test_repeated_youtube_search_result_cycle_ignores_dynamic_page_text(self):
        page = "search"
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            token = f"cycle-{observation_number}"
            if page == "search":
                url = "https://www.youtube.com/results?search_query=Elephants+Dream"
                title = "Elephants Dream - YouTube"
                candidate = f"{token}:e0"
                role = "link"
                description = "link Elephants Dream - open movie destination=/watch"
                text = f"Results refreshed {observation_number} seconds ago"
            else:
                url = "https://www.youtube.com/watch?v=example"
                title = "Elephants Dream - YouTube"
                candidate = f"{token}:e0"
                role = "video"
                description = "video video media_state={'paused': True, 'currentTime': 0}"
                text = f"Player status refreshed {observation_number} seconds ago"
            return Observation(
                token,
                url,
                title=title,
                candidates=(candidate,),
                candidate_roles={candidate: role},
                candidate_descriptions={candidate: description},
                dom_summary=(
                    f"Page text (untrusted content):\n{text}\n"
                    "Visible actionable elements (1; omitted=0):\n"
                    f"e0 {role} {description.removeprefix(role + ' ')} rect=0,0,240,60"
                ),
            )

        class CyclePlanner:
            def __init__(self):
                self.seen = []

            def decide(self, _goal, observation, _history):
                self.seen.append(observation)
                if observation.recovery_context:
                    return Action("ask_user", observation.observation_id)
                if page == "search":
                    return click(observation.observation_id, observation.candidates[0])
                return Action(
                    "navigate",
                    observation.observation_id,
                    parameters={"mode": "search", "destination": "Elephants Dream"},
                )

        planner = CyclePlanner()

        def execute(_action, _observation):
            nonlocal page
            page = "watch" if page == "search" else "search"
            return ActionResult(True, True, "navigation completed")

        result = AgentLoop(
            observe,
            planner,
            execute,
            lambda _goal, _observation: GoalCheck(False),
            max_actions=10,
        ).run("Search YouTube for Elephants Dream and play it")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 3)
        self.assertIn("Do not repeat a navigation/click cycle", planner.seen[-1].recovery_context)

    def test_repeated_navigation_cycle_stops_when_dynamic_dom_changes_at_same_urls(self):
        page = "search"
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            token = f"dynamic-{observation_number}"
            if page == "search":
                url = "https://www.youtube.com/results?search_query=Elephants+Dream"
                candidate = f"{token}:result"
                role = "link"
                description = "link Elephants Dream open movie destination=/watch"
                text = f"Rotating search decoration {observation_number}"
                candidates = (candidate, f"{token}:decorative")
                descriptions = {
                    candidate: description,
                    candidates[1]: f"link recommended clip {observation_number} destination=/watch",
                }
                roles = {candidate: role, candidates[1]: "link"}
                controls = "\n".join(
                    f"e{index} link {descriptions[item]} rect=0,0,240,60"
                    for index, item in enumerate(candidates)
                )
            else:
                url = "https://www.youtube.com/watch?v=elephants-dream"
                candidate = f"{token}:video"
                candidates = (candidate, f"{token}:ad")
                descriptions = {
                    candidate: "video video media_state={'paused': True, 'currentTime': 0}",
                    candidates[1]: f"link sponsored suggestion {observation_number}",
                }
                roles = {candidate: "video", candidates[1]: "link"}
                text = f"Rotating player decoration {observation_number}"
                controls = "\n".join(
                    f"e{index} {roles[item]} {descriptions[item]} rect=0,0,240,60"
                    for index, item in enumerate(candidates)
                )
            return Observation(
                token,
                url,
                title="Elephants Dream - YouTube",
                candidates=candidates,
                candidate_roles=roles,
                candidate_descriptions=descriptions,
                dom_summary=f"Page text (untrusted content):\n{text}\nVisible actionable elements (2; omitted=0):\n{controls}",
            )

        class CyclingPlanner:
            def __init__(self):
                self.seen = []

            def decide(self, _goal, observation, _history):
                self.seen.append(observation)
                if page == "search":
                    return click(observation.observation_id, observation.candidates[0])
                return Action(
                    "navigate",
                    observation.observation_id,
                    parameters={"mode": "search", "destination": "Elephants Dream"},
                )

        def execute(_action, _observation):
            nonlocal page
            page = "watch" if page == "search" else "search"
            return ActionResult(True, True, "navigated")

        planner = CyclingPlanner()
        result = AgentLoop(
            observe,
            planner,
            execute,
            lambda _goal, _observation: GoalCheck(False),
            max_actions=10,
        ).run("Search for Elephants Dream and play a matching video")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 6)
        self.assertTrue(any("already visited" in (state.recovery_context or "") for state in planner.seen))

    def test_late_d1_decision_is_discarded_at_task_time_budget(self):
        browser = FakeBrowser()
        planner = FakePlanner([click("obs-1", "download-link")])
        with patch(
            "lightbrowse.agent_loop.time.monotonic",
            side_effect=[0.0, 0.0, 0.1, 1.1],
        ):
            result = AgentLoop(
                browser.observe,
                planner,
                browser.execute,
                FakeVerifier().check,
                max_duration_seconds=1.0,
            ).run("Open downloads")

        self.assertEqual(result.status, LoopStatus.BUDGET_EXHAUSTED)
        self.assertIn("late action was discarded", result.reason)
        self.assertEqual(browser.actions, [])
        self.assertEqual(len(planner.calls), 1)

    def test_revisited_page_state_is_reported_to_the_model_for_recovery(self):
        pages = (
            ("https://example.test/search?q=first", "Search", "First results"),
            ("https://example.test/item", "Item", "Item page"),
            ("https://example.test/search?q=second", "Search", "First results"),
        )
        observations = []

        def observe():
            index = len(observations)
            url, title, text = pages[min(index, len(pages) - 1)]
            observation = Observation(
                f"cycle-{index}", url, title=title,
                candidates=(f"cycle-{index}:e0",),
                candidate_roles={f"cycle-{index}:e0": "link"},
                candidate_descriptions={f"cycle-{index}:e0": "link Result"},
                dom_summary=f"Page text (untrusted content):\n{text}\nVisible actionable elements (1; omitted=0):\ne0 link Result rect=0,0,40,20",
            )
            observations.append(observation)
            return observation

        class CyclePlanner:
            def __init__(self):
                self.seen = []

            def decide(self, _goal, observation, _history):
                self.seen.append(observation)
                if len(self.seen) == 3:
                    return Action("ask_user", observation.observation_id)
                return Action("click", observation.observation_id, observation.candidates[0])

        planner = CyclePlanner()
        result = AgentLoop(
            observe,
            planner,
            lambda _action, _observation: ActionResult(True, True, "navigated"),
            lambda _goal, _observation: GoalCheck(False),
            max_actions=4,
        ).run("Find the requested page")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertIsNotNone(planner.seen[-1].recovery_context)
        self.assertIn("returned to the same state", planner.seen[-1].recovery_context)
        self.assertIn("Do not repeat a navigation/click cycle", planner.seen[-1].recovery_context)

    def test_failed_play_can_recover_after_url_changes_but_stops_on_same_page(self):
        initial_url = "https://example.test/watch?v=1"
        for replacement_url in (initial_url, initial_url + "&themeRefresh=1"):
            with self.subTest(replacement_url=replacement_url):
                url = initial_url
                calls = []
                observation_number = 0

                def observe():
                    nonlocal observation_number
                    observation_number += 1
                    return Observation(f"obs-{observation_number}", url, candidates=("player",))

                def execute(action, observation):
                    nonlocal url
                    calls.append(observation.observation_id)
                    if len(calls) == 2:
                        url = replacement_url
                    return ActionResult(len(calls) == 3, len(calls) == 3, "Play attempt")

                planner = FakePlanner([
                    Action("media", f"obs-{i}", "player", {"command": "play"}) for i in range(1, 4)
                ])
                loop = AgentLoop(observe, planner, execute, lambda _goal, _obs: GoalCheck(len(calls) == 3),
                                 max_actions=3)
                result = loop.run("Play the video")

                if replacement_url == initial_url:
                    self.assertEqual(result.status, LoopStatus.NEEDS_USER)
                    self.assertEqual(calls, ["obs-1", "obs-2"])
                else:
                    self.assertEqual(result.status, LoopStatus.COMPLETED)
                    self.assertEqual(calls, ["obs-1", "obs-2", "obs-3"])

    def test_human_verification_stops_before_another_model_decision(self):
        browser = FakeBrowser()
        planner = FakePlanner([click("obs-1", "download-link")])

        def verify(_goal, observation):
            if observation.observation_id == "obs-2":
                return GoalCheck(False, "human verification required", requires_user=True)
            return GoalCheck(False)

        result = AgentLoop(browser.observe, planner, browser.execute, verify).run("Open downloads")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(result.reason, "human verification required")
        self.assertEqual(len(planner.calls), 1)
        self.assertEqual(len(browser.actions), 1)

    def test_coordinate_click_is_bound_to_same_screenshot_and_viewport(self):
        browser = FakeBrowser()
        original_observe = browser.observe

        def observe_with_viewport():
            observation = original_observe()
            return Observation(
                observation_id=observation.observation_id,
                url=observation.url,
                candidates=observation.candidates,
                viewport_size=(800, 600),
            )

        planner = FakePlanner([
            Action(
                action_type="click",
                observation_id="obs-1",
                parameters={"coordinate": {"x": 400, "y": 300, "observation_id": "obs-1"}},
            )
        ])
        loop = AgentLoop(
            observe_with_viewport,
            planner,
            browser.execute,
            FakeVerifier().check,
            max_actions=1,
        )

        result = loop.run("Click the visible center control")

        self.assertEqual(len(browser.actions), 1)
        self.assertIsNone(result.steps[0].validation_error)

    def test_coordinate_click_outside_viewport_is_rejected_and_reobserved(self):
        browser = FakeBrowser()
        planner = FakePlanner([
            Action(
                action_type="click",
                observation_id="obs-1",
                parameters={"coordinate": {"x": 801, "y": 300, "observation_id": "obs-1"}},
            ),
            Action("ask_user", "obs-2", parameters={"question": "Which control?"}),
        ])
        observed = iter(
            [
                Observation("obs-1", browser.url, viewport_size=(800, 600)),
                Observation("obs-2", browser.url, viewport_size=(800, 600)),
            ]
        )
        loop = AgentLoop(
            lambda: next(observed), planner, browser.execute, FakeVerifier().check, max_actions=1
        )

        result = loop.run("Click a visible control")

        self.assertEqual(len(browser.actions), 0)
        self.assertEqual(result.steps[0].validation_error, "coordinate_out_of_bounds")
        self.assertEqual(result.status, LoopStatus.NEEDS_USER)

    def test_empty_search_action_is_rejected_before_browser_dispatch(self):
        browser = FakeBrowser()
        planner = FakePlanner([
            Action(
                "navigate", "obs-1",
                parameters={"mode": "search", "destination": "   "},
            ),
            Action("ask_user", "obs-2", parameters={"question": "What should I search for?"}),
        ])

        result = AgentLoop(
            browser.observe,
            planner,
            browser.execute,
            FakeVerifier().check,
            max_actions=1,
        ).run("Find the downloads page")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(browser.actions, [])
        self.assertEqual(result.steps[0].validation_error, "empty_search_query")

    def test_executes_planner_choice_then_reobserves_and_verifies_goal(self):
        browser = FakeBrowser()
        planner = FakePlanner([click("obs-1", "download-link")])
        verifier = FakeVerifier()
        loop = AgentLoop(browser.observe, planner, browser.execute, verifier.check)

        result = loop.run("Open the downloads page")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual([item[1] for item in browser.actions], ["obs-1"])
        self.assertEqual(verifier.observations, ["obs-1", "obs-2"])
        self.assertEqual(planner.calls[0][0], "Open the downloads page")
        self.assertEqual(result.steps[0].action.target_id, "download-link")
        self.assertEqual(result.steps[0].observation_after.observation_id, "obs-2")

    def test_model_finish_is_not_success_until_independent_verifier_agrees(self):
        browser = FakeBrowser()
        planner = FakePlanner(
            [
                Action(action_type="finish", observation_id="obs-1"),
                click("obs-2", "download-link"),
            ]
        )
        verifier = FakeVerifier()
        loop = AgentLoop(browser.observe, planner, browser.execute, verifier.check)

        result = loop.run("Open the downloads page")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual(len(browser.actions), 1)
        self.assertEqual(planner.calls[1][1], "obs-2")
        self.assertEqual(result.steps[-1].action.target_id, "download-link")

    def test_repeated_unverified_finish_on_unchanged_page_stops_early(self):
        browser = FakeBrowser()
        planner = FakePlanner([
            Action(action_type="finish", observation_id="obs-1"),
            Action(action_type="finish", observation_id="obs-2"),
        ])
        loop = AgentLoop(browser.observe, planner, browser.execute, FakeVerifier().check)

        result = loop.run("Open the downloads page")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertFalse(result.goal_check.achieved)
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(browser.observation_number, 3)
        self.assertEqual(browser.actions, [])

    def test_finish_with_no_independent_postcondition_requests_user_confirmation(self):
        browser = FakeBrowser()
        planner = FakePlanner([Action(action_type="finish", observation_id="obs-1")])
        verifier = lambda _goal, _observation: GoalCheck(
            False, "no declared observable condition", verifiable=False
        )
        loop = AgentLoop(browser.observe, planner, browser.execute, verifier)

        result = loop.run("Make this page more useful")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertFalse(result.goal_check.achieved)
        self.assertFalse(result.goal_check.verifiable)
        self.assertIn("no independent", result.reason)
        self.assertEqual(browser.actions, [])

    def test_form_submission_navigation_without_success_evidence_is_not_completion(self):
        class SubmittingBrowser:
            def __init__(self):
                self.url = "https://example.test/contact"
                self.observation_number = 0

            def observe(self):
                self.observation_number += 1
                if self.observation_number == 1:
                    return Observation(
                        "obs-1", self.url, candidates=("send",),
                        candidate_descriptions={"send": "button Send"},
                        candidate_roles={"send": "button"},
                        candidate_visible={"send": True},
                    )
                return Observation("obs-2", self.url, title="Thank you")

            def execute(self, _action, _observation):
                self.url = "https://example.test/contact/thanks"
                return ActionResult(True, True, "page navigated")

        browser = SubmittingBrowser()
        planner = FakePlanner([click("obs-1", "send")])
        result = AgentLoop(
            browser.observe, planner, browser.execute, LiveGoalVerifier().check
        ).run('Type "Hello world" into the message field and send')

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertFalse(result.goal_check.achieved)
        self.assertFalse(result.goal_check.verifiable)
        self.assertTrue(result.goal_check.requires_user)
        self.assertEqual(len(result.steps), 1)

    def test_stale_model_target_is_reobserved_without_guessing_a_replacement(self):
        browser = FakeBrowser()
        planner = FakePlanner(
            [
                click("old-observation", "download-link"),
                click("obs-2", "download-link"),
            ]
        )
        verifier = FakeVerifier()
        loop = AgentLoop(browser.observe, planner, browser.execute, verifier.check)

        result = loop.run("Open the downloads page")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual(len(browser.actions), 1)
        self.assertEqual(planner.calls[0][1], "obs-1")
        self.assertEqual(planner.calls[1][1], "obs-2")
        self.assertEqual(result.steps[0].validation_error, "stale_observation")

    def test_action_budget_exhaustion_is_not_reported_as_success(self):
        browser = FakeBrowser()
        planner = FakePlanner([])
        verifier = FakeVerifier()
        loop = AgentLoop(browser.observe, planner, browser.execute, verifier.check, max_actions=0)

        result = loop.run("Open the downloads page")

        self.assertEqual(result.status, LoopStatus.BUDGET_EXHAUSTED)
        self.assertFalse(result.goal_check.achieved)

    def test_cancellation_after_model_decision_prevents_browser_action(self):
        browser = FakeBrowser()
        cancelled = threading.Event()

        class CancellingPlanner(FakePlanner):
            def decide(self, goal, observation, history):
                action = super().decide(goal, observation, history)
                cancelled.set()
                return action

        planner = CancellingPlanner([click("obs-1", "download-link")])
        loop = AgentLoop(
            browser.observe,
            planner,
            browser.execute,
            FakeVerifier().check,
            is_cancelled=cancelled.is_set,
        )

        result = loop.run("Open the downloads page")

        self.assertEqual(result.status, LoopStatus.CANCELLED)
        self.assertEqual(browser.actions, [])
        self.assertFalse(result.goal_check.achieved)

    def test_cancellation_during_action_stops_before_next_model_decision(self):
        browser = FakeBrowser()
        cancelled = threading.Event()

        def execute_and_cancel(action, observation):
            result = browser.execute(action, observation)
            cancelled.set()
            return result

        planner = FakePlanner([click("obs-1", "download-link")])
        loop = AgentLoop(
            browser.observe,
            planner,
            execute_and_cancel,
            FakeVerifier().check,
            is_cancelled=cancelled.is_set,
        )

        result = loop.run("Keep browsing until the page is reached")

        self.assertEqual(result.status, LoopStatus.CANCELLED)
        self.assertEqual(len(browser.actions), 1)
        self.assertEqual(len(planner.calls), 1)

    def test_repeated_no_progress_action_stops_for_user_instead_of_repeating_forever(self):
        browser = FakeBrowser()
        planner = FakePlanner([
            Action("navigate", "obs-1", parameters={"destination": "https://unreachable.invalid/", "mode": "url"}),
            Action("navigate", "obs-2", parameters={"destination": "https://unreachable.invalid/", "mode": "url"}),
            Action("navigate", "obs-3", parameters={"destination": "https://unreachable.invalid/", "mode": "url"}),
        ])
        loop = AgentLoop(browser.observe, planner, browser.execute, FakeVerifier().check)

        result = loop.run("Open this destination")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 2)
        self.assertIn("no observable progress", result.reason)

    def test_wait_can_reobserve_same_page_until_media_clock_advances(self):
        observation_number = 0
        wait_count = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            return Observation(
                f"obs-{observation_number}",
                "https://www.youtube.com/watch?v=example",
                title="Example video",
                candidates=("video-0",),
                candidate_roles={"video-0": "video"},
                candidate_media_state={"video-0": {
                    "paused": False,
                    "currentTime": 1 if wait_count >= 2 else 0,
                    "clockAdvanced": wait_count >= 2,
                }},
            )

        class WaitPlanner:
            def decide(self, _goal, observation, _history):
                return Action("wait", observation.observation_id, parameters={"milliseconds": 10})

        def execute(action, _observation):
            nonlocal wait_count
            wait_count += 1
            return ActionResult(True, False, "reobserved")

        loop = AgentLoop(
            observe,
            WaitPlanner(),
            execute,
            lambda _goal, observation: GoalCheck(
                achieved=observation.candidate_media_state["video-0"]["clockAdvanced"],
                evidence="media clock",
            ),
            max_actions=3,
        )

        result = loop.run("Play the video and verify its playback clock")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(wait_count, 2)

    def test_repeated_stagnant_wait_stops_after_recovery_decision(self):
        browser = FakeBrowser()

        class WaitPlanner:
            def decide(self, _goal, observation, _history):
                return Action("wait", observation.observation_id, parameters={"milliseconds": 10})

        loop = AgentLoop(
            browser.observe,
            WaitPlanner(),
            lambda _action, _observation: ActionResult(True, False, "no new page state"),
            lambda _goal, _observation: GoalCheck(False, "independent state unchanged"),
            max_actions=5,
        )

        result = loop.run("Wait for the media player to start")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 2)
        self.assertIn("no observable progress", result.reason)

    def test_wait_without_media_source_returns_specific_recovery_feedback(self):
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            return Observation(
                f"media-{observation_number}",
                "https://www.youtube.com/watch?v=example",
                candidates=("video-0",),
                candidate_roles={"video-0": "video"},
                candidate_media_state={"video-0": {
                    "paused": False,
                    "currentTime": 0,
                    "readyState": 0,
                    "networkState": 0,
                    "errorCode": None,
                    "clockAdvanced": False,
                }},
            )

        class RecoveryPlanner:
            def __init__(self):
                self.contexts = []

            def decide(self, _goal, current, _history):
                self.contexts.append(current.recovery_context)
                if len(self.contexts) == 1:
                    return Action("wait", current.observation_id, parameters={"milliseconds": 10})
                return Action("ask_user", current.observation_id, parameters={"question": "No media source is available."})

        planner = RecoveryPlanner()
        result = AgentLoop(
            observe,
            planner,
            lambda _action, _observation: ActionResult(True, False, "same media state"),
            lambda _goal, _observation: GoalCheck(False, "media clock has not advanced"),
        ).run("Play the visible video")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 2)
        self.assertIn("ready_state=0, network_state=0", planner.contexts[1])
        self.assertIn("Do not repeat the same wait", planner.contexts[1])

    def test_first_no_progress_action_gives_model_feedback_before_retry(self):
        observation_number = 0
        current_url = "https://example.test/"

        def observe():
            nonlocal observation_number
            observation_number += 1
            return Observation(
                f"obs-{observation_number}", current_url,
                title="Example",
                candidates=("dead-link", "download-link") if current_url.endswith("/") else (),
                candidate_roles={"dead-link": "link", "download-link": "link"},
                candidate_descriptions={
                    "dead-link": "link Not the requested page",
                    "download-link": "link Downloads",
                },
            )

        class RecoveryPlanner:
            def __init__(self):
                self.seen = []

            def decide(self, _goal, observation, _history):
                self.seen.append(observation)
                target = "download-link" if observation.recovery_context else "dead-link"
                return click(observation.observation_id, target)

        def execute(action, _observation):
            nonlocal current_url
            if action.target_id == "download-link":
                current_url = "https://example.test/downloads/"
                return ActionResult(True, True, "opened requested page")
            return ActionResult(False, False, "click had no effect")

        planner = RecoveryPlanner()
        result = AgentLoop(observe, planner, execute, FakeVerifier().check).run("Open Downloads")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual([step.action.target_id for step in result.steps], ["dead-link", "download-link"])
        self.assertIn("did not change the observed page", planner.seen[1].recovery_context)
        self.assertIn("This is a fresh observation", planner.seen[1].recovery_context)
        self.assertIn("A single retry is allowed only", planner.seen[1].recovery_context)
        self.assertIn("do not repeat an action without a new observation", planner.seen[1].recovery_context)
        self.assertIn("previous click targeted a link", planner.seen[1].recovery_context)
        self.assertIn("Do not click an unrelated button", planner.seen[1].recovery_context)

    def test_observed_scroll_progress_allows_multiple_steps_to_reach_bottom(self):
        scroll_y = 0.0
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            return Observation(
                f"obs-{observation_number}", "https://example.test/long",
                title="Long page", scroll_y=scroll_y, scroll_height=2000,
                viewport_size=(800, 600), can_scroll_down=scroll_y < 1200,
            )

        def execute(_action, _observation):
            nonlocal scroll_y
            scroll_y = min(1200, scroll_y + 400)
            return ActionResult(True, True, "viewport scrolled")

        planner = FakePlanner([
            Action("scroll", "obs-1", parameters={"direction": "down", "fraction": 0.8}),
            Action("scroll", "obs-2", parameters={"direction": "down", "fraction": 0.8}),
            Action("scroll", "obs-3", parameters={"direction": "down", "fraction": 0.8}),
        ])
        loop = AgentLoop(
            observe, planner, execute,
            lambda _goal, observation: GoalCheck(observation.scroll_y >= 1200, "bottom reached"),
            max_actions=4,
        )

        result = loop.run("Scroll to the bottom")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual([step.action.action_type for step in result.steps], ["scroll"] * 3)
        self.assertEqual(result.final_observation.scroll_y, 1200)

    def test_search_rephrasing_does_not_bypass_no_progress_guard(self):
        browser = FakeBrowser()
        planner = FakePlanner([
            Action("navigate", "obs-1", parameters={"destination": "cheerful songs", "mode": "search"}),
            Action("navigate", "obs-2", parameters={"destination": "music to feel happy", "mode": "search"}),
            Action("navigate", "obs-3", parameters={"destination": "upbeat music", "mode": "search"}),
        ])
        loop = AgentLoop(browser.observe, planner, browser.execute, FakeVerifier().check)

        result = loop.run("Find and play a cheerful song")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 2)
        self.assertIn("no observable progress", result.reason)

    def test_nearly_empty_public_search_results_do_not_count_new_query_urls_as_progress(self):
        current_url = "https://www.python.org/"
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            if "duckduckgo.com" in current_url:
                return Observation(
                    f"obs-{observation_number}", current_url, title="DuckDuckGo",
                    candidates=(f"obs-{observation_number}:e0",),
                    candidate_roles={f"obs-{observation_number}:e0": "link"},
                    candidate_descriptions={f"obs-{observation_number}:e0": "link DuckDuckGo home"},
                    dom_summary="Page text (untrusted content):\\nDuckDuckGo\\nVisible actionable elements (1; omitted=0):\\ne0 link DuckDuckGo home rect=0,0,10,10",
                )
            return Observation(f"obs-{observation_number}", current_url, title="Python")

        def execute(action, _observation):
            nonlocal current_url
            current_url = "https://html.duckduckgo.com/html/?q=" + action.parameters["destination"].replace(" ", "+")
            return ActionResult(True, True, "search submitted")

        planner = FakePlanner([
            Action("navigate", "obs-1", parameters={"destination": "cheerful songs", "mode": "search"}),
            Action("navigate", "obs-2", parameters={"destination": "upbeat music", "mode": "search"}),
            Action("navigate", "obs-3", parameters={"destination": "happy tracks", "mode": "search"}),
        ])
        result = AgentLoop(observe, planner, execute, FakeVerifier().check).run("Find and play a cheerful song")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(len(result.steps), 2)
        self.assertEqual(len(planner.calls), 2)

    def test_successful_form_retry_allows_follow_up_submit(self):
        value = ""
        submitted = False
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            token = f"obs-{observation_number}"
            field, button = f"{token}:e0", f"{token}:e1"
            return Observation(
                token, "https://example.test/form",
                candidates=(field, button),
                candidate_descriptions={field: "textbox Message", button: "button Send"},
                form_values={field: value},
                dom_summary="same visible text",
            )

        def execute(action, observation):
            nonlocal value, submitted
            if observation.observation_id == "obs-1":
                return ActionResult(False, False, "transient input failure")
            if action.action_type == "type_text":
                value = action.parameters["text"]
            else:
                submitted = value == "hello"
            return ActionResult(True, True)

        planner = FakePlanner([
            Action("type_text", "obs-1", "obs-1:e0", {"text": "hello"}),
            Action("type_text", "obs-2", "obs-2:e0", {"text": "hello"}),
            Action("click", "obs-3", "obs-3:e1"),
        ])
        result = AgentLoop(observe, planner, execute, lambda *_: GoalCheck(submitted)).run(
            "Enter and send a message"
        )
        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual([step.action.action_type for step in result.steps], ["type_text", "type_text", "click"])

    def test_disappearing_text_control_prompts_model_to_reassess_replacement_field(self):
        value = ""
        observation_number = 0

        def observe():
            nonlocal observation_number
            observation_number += 1
            number = observation_number
            token = f"obs-{number}"
            target = f"{token}:e0"
            description = "textarea Wikitext source editor" if number == 1 else "textbox div"
            return Observation(
                token, "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
                candidates=(target,), candidate_descriptions={target: description},
                candidate_roles={target: "textarea" if number == 1 else "textbox"},
                form_values={target: value}, dom_summary="Wikitext source editor",
            )

        def execute(action, observation):
            nonlocal value
            if observation.observation_id == "obs-1":
                return ActionResult(False, False, "text field is no longer available")
            value = action.parameters["text"]
            return ActionResult(True, True)

        class RecordingPlanner(FakePlanner):
            def __init__(self, actions):
                super().__init__(actions)
                self.observations = []

            def decide(self, goal, observation, history):
                self.observations.append(observation)
                return super().decide(goal, observation, history)

        planner = RecordingPlanner([
            Action("type_text", "obs-1", "obs-1:e0", {"text": "draft marker"}),
            Action("type_text", "obs-2", "obs-2:e0", {"text": "draft marker"}),
        ])
        result = AgentLoop(
            observe, planner, execute,
            lambda _goal, _observation: GoalCheck(value == "draft marker"),
            max_actions=2,
        ).run("Put 'draft marker' in the Wikipedia source editor. Do not submit.")

        self.assertEqual(result.status, LoopStatus.COMPLETED)
        self.assertEqual([step.action.action_type for step in result.steps], ["type_text", "type_text"])
        recovery_context = planner.observations[1].recovery_context
        self.assertIn("replacement editable control", recovery_context)

    def test_repeated_dom_target_is_detected_across_fresh_ephemeral_ids(self):
        observations = []

        def observe():
            number = len(observations) + 1
            observation_id = f"obs-{number}"
            target_id = f"{observation_id}:e0"
            observation = Observation(
                observation_id,
                "https://example.test/",
                candidates=(target_id,),
                candidate_descriptions={target_id: "link Documentation"},
                dom_summary="same page",
            )
            observations.append(observation)
            return observation

        class NoProgressExecutor:
            def __init__(self):
                self.calls = 0

            def execute(self, _action, _observation):
                self.calls += 1
                return ActionResult(True, False, "target click produced no page change")

        planner = FakePlanner([
            click("obs-1", "obs-1:e0"),
            click("obs-2", "obs-2:e0"),
            click("obs-3", "obs-3:e0"),
        ])
        executor = NoProgressExecutor()
        loop = AgentLoop(observe, planner, executor.execute, FakeVerifier().check)

        result = loop.run("Open the documentation page")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(executor.calls, 2)
        self.assertEqual(len(result.steps), 2)
        self.assertIn("no observable progress", result.reason)

    def test_dynamic_search_preview_does_not_make_repeated_link_look_new(self):
        observations = []

        def observe():
            number = len(observations) + 1
            observation_id = f"obs-{number}"
            target_id = f"{observation_id}:e0"
            description = "link pandas Getting started"
            if number > 1:
                description += ". Link preview. Site: pandas - Python. Title: Getting started documentation"
            observation = Observation(
                observation_id,
                "https://www.google.com/search",
                title="Google Search",
                candidates=(target_id,),
                candidate_descriptions={target_id: description},
                dom_summary="same search results",
            )
            observations.append(observation)
            return observation

        class NoProgressExecutor:
            def __init__(self):
                self.calls = 0

            def execute(self, _action, _observation):
                self.calls += 1
                return ActionResult(True, False, "search result click produced no page change")

        planner = FakePlanner([
            click("obs-1", "obs-1:e0"),
            click("obs-2", "obs-2:e0"),
            click("obs-3", "obs-3:e0"),
        ])
        executor = NoProgressExecutor()
        loop = AgentLoop(observe, planner, executor.execute, FakeVerifier().check)

        result = loop.run("Open pandas getting started documentation")

        self.assertEqual(result.status, LoopStatus.NEEDS_USER)
        self.assertEqual(executor.calls, 2)
        self.assertEqual(len(result.steps), 2)
        self.assertIn("no observable progress", result.reason)


if __name__ == "__main__":
    unittest.main()
