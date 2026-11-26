import unittest
import threading

from lightbrowse.agent_loop import (
    Action,
    ActionResult,
    AgentLoop,
    GoalCheck,
    Observation,
    LoopStatus,
)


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


if __name__ == "__main__":
    unittest.main()
