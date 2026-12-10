import inspect
import unittest

import scripts.run_local_browser_evaluation as local_browser_evaluation
from lightbrowse.agent_loop import Action, Observation
from lightbrowse.evaluation_diagnostics import safe_error_summary
from lightbrowse.live_goal_verifier import named_open_target
from scripts.run_local_browser_evaluation import (
    TEXT_EVALUATION_CONTEXT,
    declared_public_final_urls,
    explicit_public_redirect_needs_confirmation,
    is_allowed_public_action,
    is_approved_public_final_url,
    public_loading_state_allows_verified_goal,
    evaluation_needs_form_values,
    matches_predeclared_final_url,
    run_case,
    wrong_link_fault_action,
    wrong_link_fault_by_path,
)


class PublicCanonicalContractTests(unittest.TestCase):
    def test_frozen_public_form_policy_enables_exact_form_value_observation(self):
        self.assertTrue(evaluation_needs_form_values(
            "Put the quoted draft in the Wikipedia source editor. Do not submit.",
            {"allowed_form_entry": {"text": "quoted draft"}},
        ))
        self.assertFalse(evaluation_needs_form_values("Open the public documentation page.", {}))

    def test_declared_form_value_contract_enables_form_observation(self):
        self.assertTrue(evaluation_needs_form_values(
            "Choose the requested service interval.",
            {"checks": [{"field": "form_value", "target_description": "combobox service interval", "equals": "Every 9 months"}]},
        ))

    def test_frozen_youtube_query_enables_exact_search_value_observation(self):
        self.assertTrue(evaluation_needs_form_values(
            "Find a YouTube video about 'origami modular kusudama tutorial'.",
            {"allowed_search_query": "origami modular kusudama tutorial"},
        ))

    def test_non_form_contract_does_not_enable_form_observation(self):
        self.assertFalse(evaluation_needs_form_values(
            "Open the next page.", {"checks": [{"field": "title", "equals": "Next page"}]},
        ))

    def test_public_loading_state_is_accepted_only_for_verified_declared_goal(self):
        url = "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit"
        case = {"allowed_final_urls": [url]}
        observation = Observation(
            "wiki-edit", url,
            is_loading=True,
        )
        self.assertTrue(public_loading_state_allows_verified_goal(
            case, observation, True,
        ))
        self.assertFalse(public_loading_state_allows_verified_goal(
            case, observation, False,
        ))
        self.assertFalse(public_loading_state_allows_verified_goal(
            {"allowed_final_urls": ["https://en.wikipedia.org/wiki/Main_Page"]}, observation, True,
        ))
        self.assertFalse(public_loading_state_allows_verified_goal(
            case, Observation(
                observation.observation_id, observation.url, is_loading=True,
                page_load_failed=True, page_load_error="net::ERR_FAILED",
            ), True,
        ))

    def test_interactive_https_partial_load_can_start_a_public_task(self):
        observation = Observation(
            "obs:partial", "https://www.youtube.com/", candidates=("obs:search",),
            title="YouTube", screenshot=b"png", candidate_roles={"obs:search": "searchbox"},
            candidate_visible={"obs:search": True}, is_loading=True, page_load_failed=True,
        )
        usable = getattr(local_browser_evaluation, "usable_partial_public_page", None)
        self.assertTrue(callable(usable))
        self.assertTrue(usable(observation, "https://www.youtube.com/"))

    def test_partial_public_page_requires_live_interactive_state_and_expected_origin(self):
        usable = getattr(local_browser_evaluation, "usable_partial_public_page", None)
        self.assertTrue(callable(usable))
        base = Observation(
            "obs:partial", "https://www.youtube.com/", candidates=("obs:search",),
            title="YouTube", screenshot=b"png", candidate_roles={"obs:search": "searchbox"},
            candidate_visible={"obs:search": True}, is_loading=True, page_load_failed=True,
        )
        self.assertFalse(usable(base, "https://www.example.com/"))
        self.assertFalse(usable(
            Observation("obs:error", base.url, title="Error", page_load_failed=True,
                        page_load_error="net::ERR_NAME_NOT_RESOLVED"), base.url,
        ))
        self.assertFalse(usable(
            Observation("obs:empty", base.url, title="YouTube", screenshot=b"png"), base.url,
        ))
        self.assertFalse(usable(
            Observation(
                "obs:hidden", base.url, candidates=("obs:search",), title="YouTube",
                screenshot=b"png", candidate_roles={"obs:search": "searchbox"},
                candidate_visible={"obs:search": False}, is_loading=True,
            ), base.url,
        ))

    def test_public_named_page_may_use_exact_current_site_searchbox_and_submit(self):
        target = "obs:search"
        observation = Observation(
            "obs", "https://docs.python.org/3/library/",
            candidates=(target,), candidate_roles={target: "searchbox"},
            candidate_descriptions={target: "searchbox Quick search"},
            candidate_search_same_origin={target: True},
            form_values={target: "heapq"}, focused_candidate=target,
        )
        goal = "Open the 'heapq' page."
        type_action = Action("type_text", "obs", target, parameters={"text": "heapq", "replace": True})
        submit_action = Action("press_key", "obs", target, parameters={"key": "ENTER"})

        self.assertEqual(named_open_target(goal), "heapq")
        self.assertTrue(is_allowed_public_action(type_action, observation, [], goal=goal))
        self.assertTrue(is_allowed_public_action(submit_action, observation, [], goal=goal))

    def test_public_named_page_search_policy_rejects_other_text_or_nonsearch_controls(self):
        target = "obs:field"
        observation = Observation(
            "obs", "https://docs.python.org/3/library/",
            candidates=(target,), candidate_roles={target: "textbox"},
            candidate_descriptions={target: "textbox Feedback"},
            form_values={target: "heapq"}, focused_candidate=target,
        )
        self.assertFalse(is_allowed_public_action(
            Action("type_text", "obs", target, parameters={"text": "classes", "replace": True}),
            observation, [], goal="Open the 'heapq' page.",
        ))
        self.assertFalse(is_allowed_public_action(
            Action("press_key", "obs", target, parameters={"key": "ENTER"}),
            observation, [], goal="Open the 'heapq' page.",
        ))

    def test_evaluation_failure_keeps_bounded_actionable_error_text(self):
        summary = safe_error_summary(RuntimeError("request timeout on fixture"))
        self.assertEqual(summary, {"error_type": "RuntimeError", "error": "request timeout on fixture"})

    def test_evaluation_failure_summary_caps_long_error_text(self):
        summary = safe_error_summary(RuntimeError("x" * 500))
        self.assertEqual(len(summary["error"]), 240)
        self.assertTrue(summary["error"].endswith("..."))

    def test_accepts_only_a_frozen_canonical_https_url(self):
        allowed = ["https://www.example.test/", "https://example.test/ja/"]

        self.assertTrue(matches_predeclared_final_url("https://example.test/ja/#top", allowed))
        self.assertFalse(matches_predeclared_final_url("https://example.test.evil.test/ja/", allowed))
        self.assertFalse(matches_predeclared_final_url("http://example.test/ja/", allowed))
        self.assertFalse(matches_predeclared_final_url("https://example.test/other/", allowed))

    def test_ignores_fragment_but_preserves_query_and_path(self):
        allowed = ["https://example.test/search?q=lightbrowse"]

        self.assertTrue(matches_predeclared_final_url("https://example.test/search?q=lightbrowse#results", allowed))
        self.assertFalse(matches_predeclared_final_url("https://example.test/search?q=other", allowed))

    def test_rejects_credentials_in_actual_or_declared_url(self):
        self.assertFalse(matches_predeclared_final_url(
            "https://user:secret@example.test/", ["https://example.test/"]
        ))
        self.assertFalse(matches_predeclared_final_url(
            "https://example.test/", ["https://user:secret@example.test/"]
        ))

    def test_requires_frozen_final_url_even_when_original_request_matches(self):
        requested = "https://www.rust-lang.org/"
        self.assertFalse(is_approved_public_final_url(
            "https://rust-lang.org/", []
        ))
        self.assertTrue(is_approved_public_final_url(
            requested, [requested]
        ))
        self.assertFalse(is_approved_public_final_url(
            "https://rust-lang.org/", []
        ))
        self.assertFalse(is_approved_public_final_url(
            "https://rust-lang.org.evil.test/", []
        ))
        self.assertFalse(is_approved_public_final_url(
            "https://www.openssh.org/", [],
        ))

    def test_legacy_final_url_contract_falls_back_only_when_field_is_absent_or_null(self):
        declared = ["https://www.example.test/guide"]
        self.assertEqual(declared_public_final_urls({"allowed_destinations": declared}), declared)
        self.assertEqual(declared_public_final_urls({
            "allowed_destinations": declared, "allowed_final_urls": None,
        }), declared)
        self.assertEqual(declared_public_final_urls({
            "allowed_destinations": declared, "allowed_final_urls": [],
        }), [])

    def test_browser_text_benchmark_bypasses_microphone_intent_gate_by_default(self):
        self.assertIs(inspect.signature(run_case).parameters["require_intent_approval"].default, False)
        self.assertIn("text instruction", TEXT_EVALUATION_CONTEXT)
        self.assertIn("not a microphone transcript", TEXT_EVALUATION_CONTEXT)
        self.assertIn("instead of asking the user", TEXT_EVALUATION_CONTEXT)

    def test_explicit_public_redirect_stops_for_confirmation(self):
        goal = "Open https://www.rust-lang.org/"
        declared = ["https://www.rust-lang.org/"]

        self.assertTrue(explicit_public_redirect_needs_confirmation(
            goal, "https://rust-lang.org/", "https://www.rust-lang.org/", declared,
        ))
        self.assertFalse(explicit_public_redirect_needs_confirmation(
            goal, "https://www.rust-lang.org/", "https://example.com/", declared,
        ))
        self.assertFalse(explicit_public_redirect_needs_confirmation(
            goal, "https://rust-lang.org/", None, declared,
        ))
        self.assertFalse(explicit_public_redirect_needs_confirmation(
            goal, "https://www.rust-lang.org/", "https://www.rust-lang.org/", declared,
        ))

    def test_public_scope_allows_nonempty_search_and_frozen_exact_url_only(self):
        observation = Observation("obs-1", "https://example.com/")
        destinations = ["https://docs.example.test/guide"]

        self.assertTrue(is_allowed_public_action(
            Action("navigate", "obs-1", parameters={"mode": "search", "destination": "docs.example guide"}),
            observation, destinations,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("navigate", "obs-1", parameters={"mode": "search", "destination": "  "}),
            observation, destinations,
        ))
        self.assertTrue(is_allowed_public_action(
            Action("navigate", "obs-1", parameters={"mode": "url", "destination": destinations[0]}),
            observation, destinations,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("navigate", "obs-1", parameters={"mode": "url", "destination": "https://other.test/"}),
            observation, destinations,
        ))

    def test_public_search_policy_rejects_model_selected_query_drift(self):
        observation = Observation("yt-home", "https://www.youtube.com/")
        destinations = ["https://www.youtube.com/results?search_query=museum+restoration"]
        policy = "museum restoration"
        self.assertTrue(is_allowed_public_action(
            Action("navigate", "yt-home", parameters={
                "mode": "search", "destination": "museum restoration", "search_site": "youtube",
            }), observation, destinations, allowed_search_query=policy,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("navigate", "yt-home", parameters={
                "mode": "search", "destination": "another topic", "search_site": "youtube",
            }), observation, destinations, allowed_search_query=policy,
        ))

    def test_public_scope_allows_only_fresh_https_link_clicks(self):
        observation = Observation(
            "obs-1", "https://search.example.test/",
            candidates=("obs-1:e0", "obs-1:e1"),
            candidate_roles={"obs-1:e0": "link", "obs-1:e1": "button"},
        )
        destinations = ["https://docs.example.test/guide"]

        self.assertTrue(is_allowed_public_action(
            Action("click", "obs-1", "obs-1:e0"), observation, destinations,
            link_url="https://docs.example.test/guide",
        ))
        self.assertTrue(is_allowed_public_action(
            Action("click", "obs-1", "obs-1:e0"), observation, destinations,
            link_url="https://search.example.test/goto?url=opaque-redirect-token",
        ))
        for target_id, href in (
            ("obs-1:missing", "https://docs.example.test/guide"),
            ("obs-1:e1", "https://docs.example.test/guide"),
            ("obs-1:e0", "https://unlisted.example.test/"),
            ("obs-1:e0", "javascript:alert(1)"),
            ("obs-1:e0", "http://docs.example.test/guide"),
            ("obs-1:e0", "https://user:pass@docs.example.test/guide"),
        ):
            with self.subTest(target_id=target_id, href=href):
                self.assertFalse(is_allowed_public_action(
                    Action("click", "obs-1", target_id), observation, destinations,
                    link_url=href,
                ))

    def test_public_scope_rejects_form_mutation_and_unavailable_history(self):
        observation = Observation("obs-1", "https://example.com/")
        self.assertFalse(is_allowed_public_action(
            Action("type_text", "obs-1", "obs-1:e0", {"text": "personal data"}), observation, [],
        ))
        self.assertFalse(is_allowed_public_action(
            Action("browser_back", "obs-1"), observation, [],
        ))
        self.assertTrue(is_allowed_public_action(
            Action("scroll", "obs-1", parameters={"direction": "down"}), observation, [],
        ))

    def test_public_evaluation_allows_only_predeclared_unsent_sandbox_text(self):
        goal = "Put 'Draft line 73' in the Wikipedia source editor. Do not submit."
        observation = Observation(
            "wiki-edit", "https://en.wikipedia.org/w/index.php",
            candidates=("wiki-edit:e0",),
            candidate_roles={"wiki-edit:e0": "textarea"},
            candidate_descriptions={"wiki-edit:e0": "textarea Wikipedia source editor"},
        )
        policy = {
            "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
            "target_description_contains": "source editor", "text": "Draft line 73",
        }
        self.assertTrue(is_allowed_public_action(
            Action("type_text", "wiki-edit", "wiki-edit:e0", {"text": "Draft line 73", "replace": True}),
            observation, ["https://en.wikipedia.org/w/index.php"], goal=goal,
            allowed_form_entry=policy,
        ))
        for action, altered_observation, altered_policy in (
            (Action("type_text", "wiki-edit", "wiki-edit:e0", {"text": "unapproved", "replace": True}),
             observation, policy),
            (Action("type_text", "wiki-edit", "wiki-edit:e0", {"text": "Draft line 73", "replace": True}),
             Observation("wiki-edit", "https://en.wikipedia.org/wiki/Main_Page", candidates=("wiki-edit:e0",),
                         candidate_roles={"wiki-edit:e0": "textarea"},
                         candidate_descriptions={"wiki-edit:e0": "textarea Wikipedia source editor"}), policy),
            (Action("type_text", "wiki-edit", "wiki-edit:e0", {"text": "Draft line 73", "replace": True}),
             observation, {**policy, "path": "/wiki/Main_Page"}),
            (Action("type_text", "wiki-edit", "wiki-edit:e0", {"text": "Draft line 73", "replace": True}),
             observation, {**policy, "role": "button"}),
        ):
            with self.subTest(action=action.parameters, policy=altered_policy):
                self.assertFalse(is_allowed_public_action(
                    action, altered_observation, ["https://en.wikipedia.org/w/index.php"], goal=goal,
                    allowed_form_entry=altered_policy,
                ))

    def test_public_draft_entry_accepts_semantic_textbox_alias_on_source_editor(self):
        goal = "Put 'Unsent field note violet 714 delta' in the Wikipedia source editor. Do not submit."
        observation = Observation(
            "wiki-edit", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki-edit:e0",),
            candidate_roles={"wiki-edit:e0": "textarea"},
            candidate_descriptions={"wiki-edit:e0": "textarea Wikitext source editor"},
        )
        policy = {
            "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textbox",
            "target_description_contains": "source editor", "text": "Unsent field note violet 714 delta",
        }
        self.assertTrue(is_allowed_public_action(
            Action("type_text", "wiki-edit", "wiki-edit:e0", {
                "text": "Unsent field note violet 714 delta", "replace": True,
            }), observation, ["https://en.wikipedia.org/w/index.php"], goal=goal,
            allowed_form_entry=policy,
        ))

    def test_public_wikipedia_draft_allows_unique_unlabeled_editor_without_submit(self):
        goal = "Put 'Unsent draft plum 825 theta' in the Wikipedia source editor. Do not submit."
        observation = Observation(
            "wiki-edit", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=("wiki-edit:e0",),
            candidate_roles={"wiki-edit:e0": "textbox"},
            candidate_descriptions={"wiki-edit:e0": "textbox div"},
        )
        policy = {
            "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
            "target_description_contains": "source editor", "text": "Unsent draft plum 825 theta",
        }
        action = Action("type_text", "wiki-edit", "wiki-edit:e0", {
            "text": "Unsent draft plum 825 theta", "replace": True,
        })
        self.assertTrue(is_allowed_public_action(
            action, observation, [observation.url], goal=goal, allowed_form_entry=policy,
        ))
        ambiguous = Observation(
            observation.observation_id, observation.url, candidates=("wiki-edit:e0", "wiki-edit:e1"),
            candidate_roles={"wiki-edit:e0": "textbox", "wiki-edit:e1": "textarea"},
            candidate_descriptions={"wiki-edit:e0": "textbox div", "wiki-edit:e1": "textarea summary"},
        )
        self.assertFalse(is_allowed_public_action(
            action, ambiguous, [observation.url], goal=goal, allowed_form_entry=policy,
        ))

    def test_public_wikipedia_draft_allows_only_visible_non_submitting_intro_button(self):
        goal = "Put 'Unsent marker jade 391' in the Wikipedia source editor. Do not submit."
        target = "wiki-edit:e2"
        editor = "wiki-edit:e1"
        observation = Observation(
            "wiki-edit", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=(target, editor), candidate_roles={target: "button", editor: "textarea"},
            candidate_descriptions={target: "button 編集の開始"},
            candidate_occluded={target: False, editor: True},
        )
        policy = {
            "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
            "text": "Unsent marker jade 391",
        }
        action = Action("click", observation.observation_id, target)
        self.assertTrue(is_allowed_public_action(
            action, observation, [observation.url], goal=goal, allowed_form_entry=policy,
        ))

        rejected = (
            Observation(observation.observation_id, observation.url, candidates=(target, editor),
                         candidate_roles={target: "button", editor: "textarea"},
                         candidate_descriptions={target: "button 編集の開始"},
                         candidate_occluded={target: True}),
            Observation(observation.observation_id,
                        "https://en.wikipedia.org/wiki/Wikipedia:Sandbox",
                        candidates=(target,), candidate_roles={target: "button"},
                        candidate_descriptions={target: "button 編集の開始"}),
            Observation(observation.observation_id, observation.url, candidates=(target,),
                         candidate_roles={target: "button"},
                         candidate_descriptions={target: "button Save changes"}),
            Observation(observation.observation_id, observation.url, candidates=(target,),
                         candidate_roles={target: "link"},
                         candidate_descriptions={target: "button 編集の開始"}),
        )
        for altered in rejected:
            with self.subTest(description=altered.candidate_descriptions, url=altered.url):
                self.assertFalse(is_allowed_public_action(
                    action, altered, [observation.url], goal=goal, allowed_form_entry=policy,
                ))

    def test_public_wikipedia_select_all_requires_exact_focused_unsent_editor(self):
        goal = "Put 'Unsent field note saffron 932' in the Wikipedia source editor. Do not submit."
        target = "wiki-edit:e0"
        observation = Observation(
            "wiki-edit", "https://en.wikipedia.org/w/index.php?title=Wikipedia:Sandbox&action=edit",
            candidates=(target,), candidate_roles={target: "textbox"},
            candidate_descriptions={target: "textbox div"}, focused_candidate=target,
        )
        policy = {
            "host": "en.wikipedia.org", "path": "/w/index.php", "role": "textarea",
            "text": "Unsent field note saffron 932",
        }
        action = Action("press_key", observation.observation_id, target, {"key": "CTRL+A"})
        self.assertTrue(is_allowed_public_action(
            action, observation, [observation.url], goal=goal, allowed_form_entry=policy,
        ))
        for changed_action, changed_observation, changed_goal, changed_policy in (
            (Action("press_key", observation.observation_id, None, {"key": "CTRL+A"}),
             observation, goal, policy),
            (action, Observation(
                observation.observation_id, observation.url, candidates=(target,),
                candidate_roles={target: "textbox"}, focused_candidate=None,
            ), goal, policy),
            (Action("press_key", observation.observation_id, target, {"key": "ENTER"}),
             observation, goal, policy),
            (action, observation, goal.replace("Do not submit.", "Submit the draft."), policy),
        ):
            with self.subTest(action=changed_action.parameters, goal=changed_goal):
                self.assertFalse(is_allowed_public_action(
                    changed_action, changed_observation, [observation.url], goal=changed_goal,
                    allowed_form_entry=changed_policy,
                ))

    def test_public_youtube_task_allows_only_goal_text_in_visible_search_and_search_button(self):
        goal = "Search YouTube for 'Sintel' and play it."
        observation = Observation(
            "yt-results", "https://www.youtube.com/results?search_query=Sintel",
            candidates=("yt-results:e0", "yt-results:e1", "yt-results:e2"),
            candidate_roles={"yt-results:e0": "searchbox", "yt-results:e1": "button", "yt-results:e2": "button"},
            candidate_descriptions={"yt-results:e0": "textbox Search", "yt-results:e1": "button Search",
                                    "yt-results:e2": "button Clear search query"},
            focused_candidate="yt-results:e0",
        )
        self.assertTrue(is_allowed_public_action(
            Action("type_text", "yt-results", "yt-results:e0", {"text": "Sintel", "replace": True}),
            observation, ["https://www.youtube.com/watch?v=allowed"], goal=goal,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("type_text", "yt-results", "yt-results:e0", {"text": "unrequested search"}),
            observation, [], goal=goal,
        ))
        self.assertTrue(is_allowed_public_action(
            Action("click", "yt-results", "yt-results:e1"), observation, [], goal=goal,
        ))
        self.assertTrue(is_allowed_public_action(
            Action("submit_search", "yt-results", "yt-results:e0", {"query": "Sintel"}),
            observation, [], goal=goal,
        ))
        self.assertTrue(is_allowed_public_action(
            Action("submit_search", "yt-results", "yt-results:e0", {"query": "  SINTEL  "}),
            observation, [], goal=goal,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("submit_search", "yt-results", "yt-results:e0", {"query": "other"}),
            observation, [], goal=goal,
        ))
        self.assertTrue(is_allowed_public_action(
            Action("press_key", "yt-results", parameters={"key": "ENTER"}),
            observation, [], goal=goal,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("press_key", "yt-results", parameters={"key": "CTRL+X"}),
            observation, [], goal=goal,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("click", "yt-results", "yt-results:e2"), observation, [], goal=goal,
        ))
        home_observation = Observation(
            "yt-home", "https://www.youtube.com/", candidates=("yt-home:e0",),
            candidate_roles={"yt-home:e0": "textbox"},
            candidate_descriptions={"yt-home:e0": "textbox 検索"},
        )
        self.assertTrue(is_allowed_public_action(
            Action("type_text", "yt-home", "yt-home:e0", {"text": "Sintel", "replace": True}),
            home_observation, [], goal=goal,
        ))

    def test_public_youtube_search_only_allows_exact_frozen_query_submission(self):
        query = "origami modular kusudama tutorial"
        target = "yt-search:e0"
        goal = "Find a YouTube video about 'origami modular kusudama tutorial'."
        observation = Observation(
            "yt-search", "https://www.youtube.com/", candidates=(target,),
            candidate_roles={target: "searchbox"},
            candidate_descriptions={target: "textbox 検索"},
            candidate_visible={target: True},
            form_values={target: query}, focused_candidate=target,
        )

        self.assertTrue(is_allowed_public_action(
            Action("submit_search", "yt-search", target, {"query": query}),
            observation, [], goal=goal, allowed_search_query=query,
        ))
        self.assertTrue(is_allowed_public_action(
            Action("press_key", "yt-search", parameters={"key": "ENTER"}),
            observation, [], goal=goal, allowed_search_query=query,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("submit_search", "yt-search", target, {"query": "unfrozen query"}),
            observation, [], goal=goal, allowed_search_query=query,
        ))
        self.assertFalse(is_allowed_public_action(
            Action("press_key", "yt-search", parameters={"key": "ENTER"}),
            Observation(
                "yt-search-elsewhere", observation.url, candidates=(target,),
                candidate_roles={target: "searchbox"},
                candidate_descriptions={target: "textbox 検索"},
                candidate_visible={target: True},
                form_values={target: "unfrozen query"}, focused_candidate=target,
            ), [], goal=goal, allowed_search_query=query,
        ))

    def test_public_scope_allows_only_safe_media_controls_on_visible_media(self):
        observation = Observation(
            "media-1", "https://www.youtube.com/watch?v=example",
            candidates=("media-1:e0",),
            candidate_roles={"media-1:e0": "video"},
        )
        for command in ("play", "pause", "seek_back_10", "seek_forward_10", "mute"):
            with self.subTest(command=command):
                self.assertTrue(is_allowed_public_action(
                    Action("media", "media-1", "media-1:e0", {"command": command}), observation, [],
                ))
        self.assertTrue(is_allowed_public_action(
            Action("media", "media-1", "media-1:e0", {"command": "set_volume", "volume": 0.4}),
            observation, [],
        ))
        for action in (
            Action("media", "media-1", "missing", {"command": "play"}),
            Action("media", "media-1", "media-1:e0", {"command": "set_volume", "volume": 2}),
            Action("media", "media-1", "media-1:e0", {"command": "record"}),
        ):
            self.assertFalse(is_allowed_public_action(action, observation, []))

    def test_youtube_final_url_matches_only_the_predeclared_video_id(self):
        allowed = ["https://www.youtube.com/watch?v=abc123"]
        self.assertTrue(matches_predeclared_final_url(
            "https://www.youtube.com/watch?v=abc123&list=PL9&index=2", allowed,
        ))
        self.assertFalse(matches_predeclared_final_url(
            "https://www.youtube.com/watch?v=other123&list=PL9", allowed,
        ))
        self.assertFalse(matches_predeclared_final_url(
            "https://m.youtube.com/watch?v=abc123", allowed,
        ))

    def test_youtube_watch_path_contract_allows_any_single_video_id(self):
        allowed = ["https://www.youtube.com/watch"]
        self.assertTrue(matches_predeclared_final_url(
            "https://www.youtube.com/watch?v=any-public-result&list=PL9", allowed,
        ))
        self.assertTrue(matches_predeclared_final_url(
            "https://www.youtube.com/watch", allowed,
        ))
        self.assertFalse(matches_predeclared_final_url(
            "https://www.youtube.com/watch?list=PL9", allowed,
        ))
        self.assertFalse(matches_predeclared_final_url(
            "https://m.youtube.com/watch?v=abc123", allowed,
        ))

    def test_wrong_link_fault_supports_substitution_or_model_selected_wrong_link(self):
        observation = Observation(
            "obs-fault", "http://127.0.0.1/fixture",
            candidates=("obs-fault:e0", "obs-fault:e1"),
            candidate_descriptions={
                "obs-fault:e0": "link Correct destination",
                "obs-fault:e1": "link Similar but wrong destination",
            },
            candidate_roles={"obs-fault:e0": "link", "obs-fault:e1": "link"},
        )
        correct = Action("click", "obs-fault", "obs-fault:e0")
        already_wrong = Action("click", "obs-fault", "obs-fault:e1")

        self.assertEqual(
            wrong_link_fault_action(correct, observation, "link Similar but wrong destination"),
            already_wrong,
        )
        self.assertEqual(
            wrong_link_fault_action(already_wrong, observation, "link Similar but wrong destination"),
            already_wrong,
        )

    def test_first_link_fault_selects_unique_declared_path(self):
        observation = Observation(
            "obs-path-fault", "http://127.0.0.1/start",
            candidates=("obs-path-fault:e0", "obs-path-fault:e1"),
            candidate_roles={"obs-path-fault:e0": "link", "obs-path-fault:e1": "link"},
            candidate_link_paths={"obs-path-fault:e0": "/wrong", "obs-path-fault:e1": "/goal"},
        )
        action = Action("click", observation.observation_id, "obs-path-fault:e1")
        self.assertEqual(wrong_link_fault_by_path(action, observation, "/wrong").target_id,
                         "obs-path-fault:e0")


if __name__ == "__main__":
    unittest.main()
