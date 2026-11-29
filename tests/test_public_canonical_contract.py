import inspect
import unittest

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.evaluation_diagnostics import safe_error_summary
from scripts.run_local_browser_evaluation import (
    declared_public_final_urls,
    explicit_public_redirect_needs_confirmation,
    is_allowed_public_action,
    is_approved_public_final_url,
    matches_predeclared_final_url,
    run_case,
    wrong_link_fault_action,
)


class PublicCanonicalContractTests(unittest.TestCase):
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

    def test_browser_evaluation_uses_the_production_intent_gate_by_default(self):
        self.assertIs(inspect.signature(run_case).parameters["require_intent_approval"].default, True)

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


if __name__ == "__main__":
    unittest.main()
