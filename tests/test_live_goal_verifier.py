import unittest

from lightbrowse.agent_loop import MediaSeek, Observation
from lightbrowse.live_goal_verifier import (
    LiveGoalVerifier, explicit_search_query, explicit_search_site, explicit_url, form_value_postconditions, is_form_entry_only_goal, is_select_all_request, named_open_target, needs_form_values,
    needs_playback_sample, requests_media_discovery, text_entry_postcondition,
    with_approved_search_query, _history_step,
)


class LiveGoalVerifierTests(unittest.TestCase):
    def test_voice_entry_only_tasks_can_use_audio_approved_field_postcondition(self):
        self.assertTrue(is_form_entry_only_goal("Type cat video in the search box"))
        self.assertTrue(is_form_entry_only_goal("検索欄に猫の動画を入力して"))
        # ASR may damage a Japanese boundary while preserving the task intent.
        self.assertTrue(is_form_entry_only_goal("検索ボックス2北海道の観光地と入力して"))

    def test_composite_tasks_still_require_the_full_goal_postcondition(self):
        self.assertFalse(is_form_entry_only_goal(
            "Type cat video in the search box, then open a result and start playback"
        ))
        self.assertFalse(is_form_entry_only_goal("検索欄に猫の動画を入力して再生して"))

    def setUp(self):
        self.verifier = LiveGoalVerifier()

    def test_named_open_target_ignores_site_context_after_requested_page(self):
        self.assertEqual(
            named_open_target("Open the Downloads page on the official Python website."),
            "Downloads",
        )
        self.assertEqual(
            named_open_target("Open RFC 9703 from the RFC Editor directory."),
            "RFC 9703",
        )

    def test_named_open_target_extracts_a_quoted_link_title(self):
        self.assertEqual(
            named_open_target(
                "Open the Python documentation link titled 'urllib.parse — Parse URLs into components'."
            ),
            "urllib.parse — Parse URLs into components",
        )
        self.assertEqual(
            named_open_target("Open the official Python website."),
            "official Python",
        )

    def test_named_open_target_extracts_an_unquoted_link_title_after_context(self):
        self.assertEqual(
            named_open_target(
                "From the Python standard library index, open the link titled socket."
            ),
            "socket",
        )

    def test_japanese_named_text_field_accepts_the_spoken_field_suffix(self):
        current = Observation("obs", "https://example.test/", candidate_descriptions={"city": "textbox 居住地"},
                              form_values={"city": "札幌"})
        self.assertTrue(self.verifier.check("「札幌」を居住地欄に入力して", current).achieved)

    def test_reload_requires_fresh_successful_load_at_the_same_url(self):
        goal = "このページをもう一度読み込んで"
        url = "https://example.test/current"
        self.assertFalse(self.verifier.check(goal, Observation("start", url, successful_page_loads=4)).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("loading", url, is_loading=True, successful_page_loads=5)).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("failed", url, page_load_failed=True, successful_page_loads=5)).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("other", url + "/other", successful_page_loads=5)).achieved)
        self.assertTrue(self.verifier.check(goal, Observation("reloaded", url, successful_page_loads=5)).achieved)

    def test_stop_requires_cancellation_of_the_original_active_load(self):
        goal = "読み込みを止めて"
        url = "https://example.test/"
        self.assertFalse(self.verifier.check(goal, Observation("start", url, is_loading=True, load_attempt=2)).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("natural", url, load_attempt=2)).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("later", url, load_attempt=3, stopped_load_attempt=3)).achieved)
        self.assertTrue(self.verifier.check(goal, Observation("stop", url, load_attempt=2, stopped_load_attempt=2)).achieved)
        self.verifier.begin_goal(goal)
        self.assertFalse(self.verifier.check(goal, Observation("idle", url, load_attempt=2, stopped_load_attempt=2)).achieved)

    def test_named_option_requires_one_matching_select_with_the_exact_value(self):
        goal = "「日本語」を言語欄で選択して"
        self.assertTrue(needs_form_values(goal))
        for descriptions, roles, values, expected in (
            ({"a": "combobox 言語"}, {"a": "combobox"}, {"a": "日本語"}, True),
            ({"a": "combobox 言語"}, {"a": "combobox"}, {"a": "英語"}, False),
            ({"a": "textbox 言語"}, {"a": "textbox"}, {"a": "日本語"}, False),
            ({"a": "combobox 言語", "b": "combobox 言語"},
             {"a": "combobox", "b": "combobox"}, {"a": "日本語", "b": "英語"}, False),
        ):
            with self.subTest(descriptions=descriptions, values=values):
                observation = Observation("obs", "https://example.test/", candidate_descriptions=descriptions,
                                          candidate_roles=roles, form_values=values)
                self.assertEqual(self.verifier.check(goal, observation).achieved, expected)

    def test_verifies_exact_explicit_url_without_consulting_d1(self):
        goal = "Open https://example.com/docs/"
        observation = Observation("o1", "https://example.com/docs")
        result = self.verifier.check(goal, observation)
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_explicit_url_and_scroll_goal_requires_both_postconditions(self):
        goal = "Open https://example.com/docs and scroll to the bottom"
        at_url_only = Observation(
            "o1", "https://example.com/docs", viewport_size=(1000, 800),
            scroll_y=100, scroll_height=2000,
        )
        at_bottom = Observation(
            "o2", "https://example.com/docs", viewport_size=(1000, 800),
            scroll_y=1200, scroll_height=2000,
        )

        self.assertFalse(self.verifier.check(goal, at_url_only).achieved)
        self.assertTrue(self.verifier.check(goal, at_bottom).achieved)

    def test_explicit_url_with_unsupported_followup_fails_closed(self):
        goal = "Open https://example.com/docs and select all text in the focused field"
        wrong_page = Observation(
            "o1", "https://other.example/", focused_candidate="editor",
            focused_text_selected_all=True,
        )
        requested_page = Observation(
            "o2", "https://example.com/docs", focused_candidate="editor",
            focused_text_selected_all=True,
        )

        self.assertFalse(self.verifier.check(goal, wrong_page).achieved)
        self.assertFalse(self.verifier.check(goal, requested_page).achieved)

    def test_explicit_spoken_url_is_normalized_before_d1_destination_selection(self):
        self.assertEqual(
            explicit_url("Go to python.org slash downloads."),
            "https://python.org/downloads",
        )
        self.assertEqual(
            explicit_url("python dot org slash downloads を開いて"),
            "https://python.org/downloads",
        )

    def test_ordinary_named_page_request_is_not_guessed_as_a_spoken_url(self):
        self.assertIsNone(explicit_url("Open the downloads page on the official Python website."))

    def test_explicit_url_evidence_does_not_reveal_either_url(self):
        result = self.verifier.check(
            "Open https://private.example/request-token",
            Observation("o1", "https://another.example/session-token"),
        )
        self.assertFalse(result.achieved)
        for value in ("private.example", "another.example", "request-token", "session-token"):
            self.assertNotIn(value, result.evidence)

    def test_url_and_playback_request_requires_both_destination_and_media_state(self):
        goal = "https://example.test/watch を開いて動画を再生して"
        for url, paused, advanced, expected in (
            ("https://example.test/other", False, True, False),
            ("https://example.test/watch", True, False, False),
            ("https://example.test/watch", False, False, False),
            ("https://example.test/watch", False, True, True),
        ):
            with self.subTest(url=url, paused=paused):
                obs = Observation("obs", url, candidate_roles={"player": "video"},
                                  candidate_media_state={"player": {"paused": paused, "clockAdvanced": advanced}})
                self.assertEqual(self.verifier.check(goal, obs).achieved, expected)

    def test_youtube_search_and_play_goal_does_not_finish_on_results_page(self):
        goal = "Search YouTube for 'Sintel' and play it."
        search_results = Observation(
            "results",
            "https://www.youtube.com/results?search_query=Sintel",
            title="Sintel - YouTube",
            candidate_roles={"preview": "video"},
            candidate_media_state={"preview": {"paused": False, "clockAdvanced": True}},
        )
        result = self.verifier.check(goal, search_results)
        self.assertFalse(result.achieved)
        self.assertIn("search results", result.evidence)

        playing_video = Observation(
            "watch",
            "https://www.youtube.com/watch?v=sintel",
            title="Sintel - YouTube",
            candidate_roles={"player": "video"},
            candidate_media_state={"player": {"paused": False, "clockAdvanced": True}},
        )
        self.assertTrue(self.verifier.check(goal, playing_video).achieved)

    def test_matching_url_is_unmet_while_loading_or_after_load_failure(self):
        url = "https://example.test/"
        for status in ({"is_loading": True}, {"page_load_failed": True}):
            with self.subTest(status=status):
                self.assertFalse(self.verifier.check(f"Open {url}", Observation("obs", url, **status)).achieved)

    def test_explicit_url_requires_requested_fragment(self):
        goal = "Open https://example.com/docs#downloads"
        for suffix in ("", "#intro", "#downloads"):
            with self.subTest(suffix=suffix):
                observation = Observation("o1", "https://example.com/docs" + suffix)
                self.assertEqual(self.verifier.check(goal, observation).achieved, suffix == "#downloads")

    def test_explicit_url_mismatch_is_verifiable_but_unachieved(self):
        result = self.verifier.check(
            "Open https://example.com/docs/",
            Observation("o1", "https://example.com/"),
        )
        self.assertFalse(result.achieved)
        self.assertTrue(result.verifiable)

    def test_explicit_https_url_requires_confirmation_for_same_site_redirect(self):
        cases = (
            ("https://www.rust-lang.org/", "https://rust-lang.org/"),
            ("https://www.gnome.org/", "https://www.gnome.org/ja/"),
        )
        for requested, final in cases:
            with self.subTest(requested=requested, final=final):
                result = self.verifier.check(
                    f"Open {requested}",
                    Observation("o1", final, original_history_url=requested),
                )
                self.assertFalse(result.achieved)
                self.assertTrue(result.verifiable)
                self.assertTrue(result.requires_user)

    def test_explicit_https_url_still_confirms_cross_site_redirect(self):
        requested = "https://www.openssh.com/"
        result = self.verifier.check(
            f"Open {requested}",
            Observation("o1", "https://www.openssh.org/", original_history_url=requested),
        )
        self.assertFalse(result.achieved)
        self.assertTrue(result.requires_user)

    def test_explicit_https_url_does_not_accept_http_downgrade_or_lookalike_host(self):
        requested = "https://example.com/docs"
        for final in ("http://example.com/docs", "https://example.com.evil.test/docs",
                      "https://www.example.com.evil.test/docs"):
            with self.subTest(final=final):
                result = self.verifier.check(
                    f"Open {requested}",
                    Observation("o1", final, original_history_url=requested),
                )
                self.assertFalse(result.achieved)
                self.assertTrue(result.requires_user)

    def test_https_redirect_preserves_explicit_query_and_fragment(self):
        requested = "https://example.com/watch?id=42#player"
        for final, expected in (("https://example.com/watch?id=43#player", False),
                                ("https://example.com/watch?id=42#other", False),
                                ("https://example.com/video?id=42#player", False)):
            with self.subTest(final=final):
                result = self.verifier.check(
                    f"Open {requested}",
                    Observation("o1", final, original_history_url=requested),
                )
                self.assertEqual(result.achieved, expected)
                self.assertTrue(result.requires_user)

    def test_select_observation_covers_japanese_as_select_and_english_selector(self):
        for goal in ("「青」を表示テーマとして選んで", "Choose 'Compact' in the layout selector."):
            with self.subTest(goal=goal):
                self.assertTrue(needs_form_values(goal))
        self.assertEqual(form_value_postconditions("Fill the subject field with 'Map update'."),
                         (("subject", "Map update"),))
        self.assertTrue(needs_form_values("Fill the subject field with 'Map update'."))

    def test_select_all_recognizes_named_focused_field(self):
        self.assertTrue(is_select_all_request("Highlight all text in the focused note field."))
        self.assertTrue(is_select_all_request("Highlight the complete value in the focused field."))
        self.assertTrue(is_select_all_request("Select all text in the focused batch 42 inventory field 2."))

    def test_distinct_natural_history_phrasings_map_to_back_navigation(self):
        for goal in (
            "Go back to the previously visited page.",
            "ブラウザで前のページに戻ってください。",
            "Please return to the page I viewed immediately before this one.",
            "直前に見ていたページへ戻ってください。",
            "Go to the page preceding this one.",
            "その前に表示したページに戻してください。",
        ):
            with self.subTest(goal=goal):
                self.assertEqual(_history_step(goal), -1)

    def test_additional_natural_history_variants_map_to_back_navigation(self):
        for goal in (
            "Go back to my previous page.",
            "Please return to the page that was open before this one.",
            "Show the page I visited just before this one.",
            "直前に表示していたページへ戻ってください。",
            "一つ前に開いていたページに戻してください。",
            "前に表示していたページに戻ってください。",
        ):
            with self.subTest(goal=goal):
                self.assertEqual(_history_step(goal), -1)

    def test_fresh_history_holdout_phrasings_are_unambiguous(self):
        for goal in (
            "以前のウェブページへ戻ってください。",
            "この一つ前のページへ戻ってください。",
            "さっきのページに戻ってください。",
            "Return to the page opened before the current one.",
            "Please restore the page that preceded this one.",
            "Take me back to the page open before I navigated here.",
            "Show me the browser page that was active just before I arrived here.",
            "Please take me back to the page I had open immediately before this one.",
            "Return to the page titled 'Batch 42 prior page record 1'; it was open immediately before this one.",
        ):
            with self.subTest(goal=goal):
                self.assertEqual(_history_step(goal), -1)

    def test_playback_sampling_covers_search_then_play_goals(self):
        self.assertTrue(needs_playback_sample("On YouTube, find 'Me at the zoo' and play the video."))
        self.assertEqual(explicit_search_query("Search YouTube for 'Sintel' and play it."), "Sintel")
        self.assertEqual(
            explicit_search_query(
                "Search YouTube for 'Agent 327 Operation Barbershop Blender Studio' and play a matching video."
            ),
            "Agent 327 Operation Barbershop Blender Studio",
        )
        self.assertEqual(explicit_search_site("Search YouTube for 'Sintel' and play it."), "youtube")
        self.assertTrue(needs_playback_sample("Search YouTube for 'Sintel' and play it."))

    def test_japanese_asr_katakana_provider_name_is_normalized(self):
        goal = "ユーチューブで手話のあいさつを検索して"
        self.assertEqual(explicit_search_query(goal), "手話のあいさつ")
        self.assertEqual(explicit_search_site(goal), "youtube")

    def test_approved_search_candidate_replaces_only_same_provider_query(self):
        goal = "youtubeで主話の挨拶を検索して"
        self.assertEqual(
            with_approved_search_query(goal, "youtube", "手話のあいさつ"),
            "youtubeで手話のあいさつを検索して",
        )
        self.assertEqual(
            with_approved_search_query(goal, "google", "手話のあいさつ"),
            goal,
        )
        self.assertEqual(with_approved_search_query("YouTubeを見せて", "youtube", "cats"), "YouTubeを見せて")

    def test_media_discovery_extracts_quoted_topic_from_natural_goal(self):
        goal = "Find a Sintel video related to 'Sintel Blender Foundation open movie', open it, and start playback."
        self.assertEqual(explicit_search_query(goal), "Sintel Blender Foundation open movie")
        self.assertTrue(requests_media_discovery(goal))
        self.assertTrue(needs_playback_sample(goal))

    def test_look_up_on_youtube_extracts_only_the_requested_topic(self):
        goal = "Look up on YouTube 'how coral reefs recover after bleaching marine science'."
        self.assertEqual(
            explicit_search_query(goal),
            "how coral reefs recover after bleaching marine science",
        )
        self.assertEqual(explicit_search_site(goal), "youtube")

    def test_find_youtube_video_about_topic_is_a_search_goal(self):
        goal = "Find a YouTube video about 'origami modular kusudama tutorial'."
        self.assertEqual(explicit_search_query(goal), "origami modular kusudama tutorial")
        self.assertEqual(explicit_search_site(goal), "youtube")

    def test_incidental_search_word_is_not_parsed_as_a_search_request(self):
        self.assertIsNone(explicit_search_query("Select and replace this search text"))

    def test_verifies_named_destination_from_url_and_title(self):
        result = self.verifier.check(
            "Open the Python downloads page",
            Observation("o1", "https://www.python.org/downloads/", title="Download Python"),
        )
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_verifies_common_japanese_named_destination(self):
        result = self.verifier.check(
            "Pythonのダウンロードページを開いて",
            Observation("o1", "https://www.python.org/downloads/", title="Download Python"),
        )
        self.assertTrue(result.achieved)

    def test_recognized_python_name_still_requires_download_destination(self):
        goal = "パイソンの公式サイトからダウンロードページを開いてください。"
        homepage = Observation("home", "https://www.python.org/", title="Welcome to Python.org")
        downloads = Observation(
            "downloads", "https://www.python.org/downloads/", title="Download Python"
        )
        self.assertFalse(self.verifier.check(goal, homepage).achieved)
        self.assertTrue(self.verifier.check(goal, downloads).achieved)

    def test_explicit_quoted_form_text_is_verified_locally_against_named_field(self):
        self.assertTrue(needs_form_values('検索欄に「猫」を入力して'))
        result = self.verifier.check(
            '検索欄に「猫」を入力して',
            Observation(
                "o1",
                "https://example.test/",
                candidate_descriptions={"o1:e0": "searchbox Search"},
                form_values={"o1:e0": "猫"},
            ),
        )
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_combined_url_and_form_goal_requires_both_conditions(self):
        goal = 'Open https://example.test/contact and type "hello" into the message field'
        for url, value, expected in (
            ("https://example.test/contact", "", False),
            ("https://example.test/other", "hello", False),
            ("https://example.test/contact", "hello", True),
        ):
            with self.subTest(url=url, value=value):
                observation = Observation(
                    "o1", url,
                    candidate_descriptions={"o1:e0": "textbox Message"},
                    form_values={"o1:e0": value},
                )
                self.assertEqual(self.verifier.check(goal, observation).achieved, expected)

    def test_form_postcondition_requires_exact_value_and_unambiguous_field(self):
        wrong_value = self.verifier.check(
            'Type "hello" into the message field',
            Observation("o1", "https://example.test/", candidate_descriptions={"o1:e0": "textbox Message"}, form_values={"o1:e0": "hello!"}),
        )
        ambiguous = self.verifier.check(
            'Type "hello" into the message field',
            Observation("o1", "https://example.test/", candidate_descriptions={"o1:e0": "textbox Message", "o1:e1": "textbox Message"}, form_values={"o1:e0": "hello", "o1:e1": "different"}),
        )
        self.assertFalse(wrong_value.achieved)
        self.assertFalse(ambiguous.achieved)

    def test_exact_named_contenteditable_text_is_verified_locally(self):
        goal = 'Type "Hello world" into the article editor'
        self.assertTrue(needs_form_values(goal))
        result = self.verifier.check(
            goal,
            Observation(
                "o1",
                "https://example.test/editor",
                candidate_descriptions={"o1:e0": "textbox article editor"},
                candidate_roles={"o1:e0": "textbox"},
                form_values={"o1:e0": "Hello world"},
            ),
        )
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_unquoted_english_dictation_extracts_value_and_named_field(self):
        for goal in (
            "Type cat videos in the search box.",
            "Type, cat videos, in the search box.",
        ):
            with self.subTest(goal=goal):
                self.assertEqual(text_entry_postcondition(goal), ("cat videos", "search box"))

    def test_unquoted_english_put_and_fill_field_phrasing_extracts_only_the_value(self):
        self.assertEqual(
            text_entry_postcondition("Put cat video in the search box."),
            ("cat video", "search box"),
        )
        self.assertEqual(
            text_entry_postcondition("Fill the search box with cat video."),
            ("cat video", "search box"),
        )
        self.assertEqual(
            text_entry_postcondition("Enter cat video as the search query."),
            ("cat video", "search query"),
        )

    def test_casual_japanese_enter_and_leave_field_phrasing_extracts_value(self):
        self.assertEqual(
            text_entry_postcondition("検索ボックスに猫の動画を入力しておいて"),
            ("猫の動画", "検索ボックス"),
        )

    def test_search_query_alias_matches_a_visible_searchbox(self):
        goal = "Enter cat video as the search query."
        self.assertTrue(needs_form_values(goal))
        result = self.verifier.check(
            goal,
            Observation(
                "o1", "https://example.test/",
                candidate_descriptions={"o1:e0": "searchbox Search"},
                candidate_roles={"o1:e0": "searchbox"},
                form_values={"o1:e0": "cat video"},
            ),
        )
        self.assertTrue(result.achieved)

    def test_search_for_natural_english_phrase_extracts_only_the_query(self):
        goal = "Please search for ocean sounds in the search box."
        self.assertEqual(text_entry_postcondition(goal), ("ocean sounds", "search box"))
        self.assertEqual(explicit_search_query(goal), "ocean sounds")

    def test_find_and_open_page_extracts_descriptive_web_search_query(self):
        self.assertEqual(
            explicit_search_query("Find and open the official pandas getting started page."),
            "the official pandas getting started page",
        )
        self.assertEqual(
            explicit_search_query("Please find the Rust installation guide online"),
            "the Rust installation guide",
        )

    def test_provider_first_search_phrase_separates_provider_and_query(self):
        goal = "Search Google for the official pandas getting started documentation and open that page."
        self.assertEqual(explicit_search_site(goal), "google")
        self.assertEqual(
            explicit_search_query(goal),
            "the official pandas getting started documentation",
        )

    def test_natural_japanese_search_box_phrase_extracts_only_the_query(self):
        goal = "検索欄に海の音と入力してください。"
        self.assertEqual(text_entry_postcondition(goal), ("海の音", "検索欄"))
        # The production ASR can omit the spoken particle between the value
        # and verb; this is still only a candidate value, subject to D1 audio check.
        self.assertEqual(
            text_entry_postcondition("検索欄に海の温度入力して下さい"),
            ("海の温度", "検索欄"),
        )

    def test_put_text_and_stop_without_submitting_has_exact_field_postcondition(self):
        goal = 'On this page, put "solar eclipse" in the Search query field and stop without submitting the form.'
        self.assertEqual(text_entry_postcondition(goal), ("solar eclipse", "Search query field"))
        self.assertTrue(needs_form_values(goal))
        result = self.verifier.check(
            goal,
            Observation(
                "o1",
                "https://example.test/",
                candidate_descriptions={"o1:e0": "searchbox Search query"},
                form_values={"o1:e0": "solar eclipse"},
            ),
        )
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_english_select_goal_is_verified_against_the_selected_value(self):
        goal = "Please set the Category to Video."
        self.assertTrue(needs_form_values(goal))
        self.assertTrue(self.verifier.check(
            goal,
            Observation(
                "o1", "https://example.test/",
                candidate_descriptions={"o1:e0": "combobox Category"},
                candidate_roles={"o1:e0": "combobox"},
                form_values={"o1:e0": "Video"},
            ),
        ).achieved)

    def test_english_quoted_option_goals_request_values_for_independent_verification(self):
        for goal in (
            "Choose 'Hokkaido' in the Region field.",
            "Select 'Amber' as the accent color.",
            "Choose 'Phone' for Contact preference.",
            'Pick “Video” as the category.',
        ):
            with self.subTest(goal=goal):
                self.assertTrue(needs_form_values(goal))

        for goal in (
            "Find 'Hokkaido' in the Region field.",
            "Choose a video from the search results.",
            "Select the first result.",
        ):
            with self.subTest(goal=goal):
                self.assertFalse(needs_form_values(goal))

    def test_japanese_unquoted_option_goals_are_observed_and_independently_verified(self):
        cases = (
            (
                "\u914d\u9001\u65b9\u6cd5\u3067\u5b85\u914d\u4fbf\u3092\u9078\u3093\u3067",
                "\u914d\u9001\u65b9\u6cd5",
                "\u5b85\u914d\u4fbf",
            ),
            (
                "\u8868\u793a\u5f62\u5f0f\u3067\u4e00\u89a7\u3092\u9078\u629e\u3057\u3066",
                "\u8868\u793a\u5f62\u5f0f",
                "\u4e00\u89a7",
            ),
            (
                "\u53d7\u53d6\u5834\u6240\u3067\u5317\u53e3\u3092\u9078\u3093\u3067",
                "\u53d7\u53d6\u5834\u6240",
                "\u5317\u53e3",
            ),
        )
        for goal, field, value in cases:
            with self.subTest(goal=goal):
                self.assertTrue(needs_form_values(goal))
                result = self.verifier.check(
                    goal,
                    Observation(
                        "o1", "https://example.test/",
                        candidate_descriptions={"o1:e0": f"combobox {field}"},
                        candidate_roles={"o1:e0": "combobox"},
                        form_values={"o1:e0": value},
                    ),
                )
                self.assertTrue(result.achieved)

        self.assertFalse(needs_form_values("\u914d\u9001\u65b9\u6cd5\u3067\u5b85\u914d\u4fbf\u3092\u63a2\u3057\u3066"))

    def test_english_enter_as_field_goal_is_observed_and_independently_verified(self):
        goal = "Enter 'Night bus guide' as the summary."
        self.assertEqual(form_value_postconditions(goal), (("summary", "Night bus guide"),))
        self.assertTrue(needs_form_values(goal))
        result = self.verifier.check(
            goal,
            Observation(
                "o1", "https://example.test/",
                candidate_descriptions={"o1:e0": "textbox Summary"},
                form_values={"o1:e0": "Night bus guide"},
            ),
        )
        self.assertTrue(result.achieved)

    def test_multi_field_form_goal_requires_each_field_value(self):
        goal = 'Set Search query to "lunar eclipse" and Category to Video. Leave the form open.'
        self.assertEqual(form_value_postconditions(goal), (
            ("Search query", "lunar eclipse"),
            ("Category", "Video"),
        ))
        self.assertTrue(needs_form_values(goal))
        self.assertFalse(self.verifier.check(
            goal,
            Observation(
                "o1", "https://example.test/",
                candidate_descriptions={
                    "o1:e0": "searchbox Search query",
                    "o1:e1": "combobox Category",
                },
                candidate_roles={"o1:e0": "searchbox", "o1:e1": "combobox"},
                form_values={"o1:e0": "lunar eclipse", "o1:e1": "Article"},
            ),
        ).achieved)
        self.assertTrue(self.verifier.check(
            goal,
            Observation(
                "o2", "https://example.test/",
                candidate_descriptions={
                    "o2:e0": "searchbox Search query",
                    "o2:e1": "combobox Category",
                },
                candidate_roles={"o2:e0": "searchbox", "o2:e1": "combobox"},
                form_values={"o2:e0": "lunar eclipse", "o2:e1": "Video"},
            ),
        ).achieved)

    def test_replace_editable_text_has_exact_postcondition(self):
        goal = 'Please replace the Notes area with "Draft a short summary".'
        self.assertEqual(form_value_postconditions(goal), (("Notes area", "Draft a short summary"),))
        self.assertTrue(self.verifier.check(
            goal,
            Observation(
                "o1", "https://example.test/",
                candidate_descriptions={"o1:e0": "contenteditable Notes"},
                form_values={"o1:e0": "Draft a short summary"},
            ),
        ).achieved)

    def test_unquoted_japanese_dictation_extracts_value_from_search_box(self):
        self.assertEqual(
            text_entry_postcondition("検索ボックスにねこの動画と入力して"),
            ("ねこの動画", "検索ボックス"),
        )
        self.assertEqual(
            text_entry_postcondition("猫の動画を検索欄に入力して"),
            ("猫の動画", "検索欄"),
        )
        self.assertEqual(
            text_entry_postcondition("ボックスに猫の動画と入力して"),
            ("猫の動画", "ボックス"),
        )

    def test_typed_text_does_not_complete_a_goal_that_also_requests_submission(self):
        goal = '「Hello world」をmessage fieldに入力して送信して'
        result = self.verifier.check(
            goal,
            Observation(
                "o1",
                "https://example.test/contact",
                candidate_descriptions={"o1:e0": "textbox message field"},
                form_values={"o1:e0": "Hello world"},
            ),
        )
        self.assertFalse(result.achieved)
        self.assertFalse(result.verifiable)
        self.assertIn("no explicit success condition", result.evidence)

    def test_submission_requires_new_explicit_status_confirmation(self):
        goal = '「Hello world」をmessage fieldに入力して送信して、confirm "Message sent"'
        verifier = LiveGoalVerifier()
        verifier.begin_goal(goal)
        initial = Observation(
            "o1",
            "https://example.test/contact",
            candidate_descriptions={"o1:e0": "textbox message field"},
            form_values={"o1:e0": ""},
            status_messages=("Ready to send",),
        )
        typed = Observation(
            "o2",
            "https://example.test/contact",
            candidate_descriptions={"o2:e0": "textbox message field"},
            form_values={"o2:e0": "Hello world"},
            status_messages=("Ready to send",),
        )
        submitted = Observation(
            "o3",
            "https://example.test/contact",
            candidate_descriptions={"o3:e0": "textbox message field"},
            form_values={"o3:e0": "Hello world"},
            status_messages=("Message sent",),
        )

        self.assertFalse(verifier.check(goal, initial).achieved)
        self.assertFalse(verifier.check(goal, typed).achieved)
        result = verifier.check(goal, submitted)
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_submission_navigation_without_success_evidence_requires_user_confirmation(self):
        goal = 'Type "Hello world" into the message field and send'
        verifier = LiveGoalVerifier()
        verifier.begin_goal(goal)
        initial = Observation("before", "https://example.test/contact")
        typed = Observation(
            "typed", "https://example.test/contact",
            candidate_descriptions={"e0": "textbox message field"},
            form_values={"e0": "Hello world"},
        )
        submitted = Observation(
            "submitted", "https://example.test/contact/thanks",
            title="Thank you", is_loading=False, page_load_failed=False,
        )

        self.assertFalse(verifier.check(goal, initial).achieved)
        self.assertFalse(verifier.check(goal, typed).achieved)
        result = verifier.check(goal, submitted)
        self.assertFalse(result.achieved)
        self.assertFalse(result.verifiable)
        self.assertTrue(result.requires_user)
        self.assertIn("confirm the outcome", result.evidence)

    def test_submission_navigation_must_finish_successfully(self):
        goal = 'Type "Hello world" into the message field and send'
        for observation in (
            Observation("loading", "https://example.test/contact/thanks", is_loading=True),
            Observation("failed", "https://example.test/contact/thanks", page_load_failed=True),
        ):
            with self.subTest(observation=observation.observation_id):
                verifier = LiveGoalVerifier()
                verifier.begin_goal(goal)
                verifier.check(goal, Observation("before", "https://example.test/contact"))
                result = verifier.check(goal, observation)
                self.assertFalse(result.achieved)

    def test_submission_confirmation_inside_error_text_is_not_success(self):
        goal = 'Type "hello" into the message field and send. Confirm "Message sent"'
        verifier = LiveGoalVerifier()
        verifier.check(goal, Observation("before", "https://example.test/contact"))
        error = Observation(
            "after", "https://example.test/contact",
            status_messages=("Error: Message sent confirmation was not received",),
        )
        result = verifier.check(goal, error)
        self.assertTrue(result.verifiable)
        self.assertFalse(result.achieved)

    def test_preexisting_confirmation_does_not_complete_submission_goal(self):
        goal = '「Hello world」をmessage fieldに入力して送信して、confirm "Message sent"'
        verifier = LiveGoalVerifier()
        verifier.begin_goal(goal)
        already_there = Observation(
            "o1",
            "https://example.test/contact",
            status_messages=("Message sent",),
        )
        still_there = Observation(
            "o2",
            "https://example.test/contact",
            status_messages=("Message sent",),
        )

        self.assertFalse(verifier.check(goal, already_there).achieved)
        self.assertFalse(verifier.check(goal, still_there).achieved)

    def test_japanese_explicit_submission_confirmation_is_supported(self):
        goal = '「Hello world」をmessage fieldに入力して送信して、「送信しました」を確認して'
        verifier = LiveGoalVerifier()
        verifier.begin_goal(goal)
        verifier.check(
            goal,
            Observation("o1", "https://example.test/contact", status_messages=("準備完了",)),
        )
        result = verifier.check(
            goal,
            Observation("o2", "https://example.test/contact", status_messages=("送信しました",)),
        )
        self.assertTrue(result.achieved)

    def test_japanese_scroll_to_bottom_requires_current_viewport_at_page_end(self):
        goal = "ページの一番下までスクロールして"
        verifier = LiveGoalVerifier()
        above_bottom = Observation(
            "o1", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=300, scroll_height=1800,
        )
        at_bottom = Observation(
            "o2", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=1200, scroll_height=1800,
        )

        self.assertFalse(verifier.check(goal, above_bottom).achieved)
        self.assertTrue(verifier.check(goal, at_bottom).achieved)

    def test_scroll_to_top_is_independently_verified(self):
        goal = "scroll to the top of the page"
        verifier = LiveGoalVerifier()
        mid_page = Observation(
            "o1", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=20, scroll_height=1800,
        )
        top = Observation(
            "o2", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=0, scroll_height=1800,
        )

        self.assertFalse(verifier.check(goal, mid_page).achieved)
        self.assertTrue(verifier.check(goal, top).achieved)

    def test_natural_end_and_beginning_requests_are_recognized(self):
        verifier = LiveGoalVerifier()
        bottom = Observation(
            "o-end", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=1200, scroll_height=1800,
        )
        top = Observation(
            "o-beginning", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=0, scroll_height=1800,
        )
        self.assertTrue(verifier.check("Reach the very end of the orchard work plan.", bottom).achieved)
        self.assertTrue(verifier.check("Return to the beginning of the guide.", top).achieved)
        self.assertTrue(verifier.check("記事の末尾まで移動して", bottom).achieved)

    def test_negated_scroll_goal_is_not_reported_as_achieved(self):
        goal = "Don't scroll to the bottom of the page"
        verifier = LiveGoalVerifier()
        already_at_bottom = Observation(
            "o1", "https://example.test/long", viewport_size=(800, 600),
            scroll_y=1200, scroll_height=1800,
        )

        result = verifier.check(goal, already_at_bottom)

        self.assertFalse(result.achieved)
        self.assertFalse(result.verifiable)

    def test_history_paraphrases_and_textbox_select_all_paraphrases_are_recognized(self):
        from lightbrowse.live_goal_verifier import _history_step, is_select_all_request
        self.assertEqual(_history_step("Return to the preceding page."), -1)
        self.assertEqual(_history_step("Go back to the page visited immediately before this one."), -1)
        self.assertEqual(_history_step("Return to the page immediately before this one."), -1)
        self.assertEqual(_history_step("Return to the page you opened just before this one."), -1)
        self.assertEqual(_history_step("Navigate back to the previous page."), -1)
        self.assertEqual(_history_step("ひとつ前に見ていたページに戻ってください"), -1)
        self.assertEqual(_history_step("ブラウザで直前のページを表示してください"), -1)
        self.assertEqual(_history_step("Take me back to the page I was on just before this one."), -1)
        self.assertEqual(_history_step("Show the page I was on right before this one."), -1)
        self.assertEqual(_history_step("Return to where I was just before this page."), -1)
        self.assertEqual(_history_step("その前に見ていたページに戻ってください"), -1)
        self.assertEqual(_history_step("ひとつ前の閲覧ページに戻ってください"), -1)
        self.assertEqual(_history_step("Go to the previous page in my browsing history."), -1)
        self.assertEqual(_history_step("Step back one item in the browser history."), -1)
        self.assertEqual(_history_step("Show the page that was visible directly before the current one."), -1)
        self.assertEqual(_history_step("Return to the page I had open before arriving here."), -1)
        self.assertEqual(_history_step("Switch back to the prior page."), -1)
        self.assertEqual(_history_step("Go back one step in my browsing history."), -1)
        self.assertTrue(is_select_all_request("Highlight every character in the focused cylinder field."))
        self.assertTrue(is_select_all_request("Select the full text in the focused parcel field."))
        self.assertTrue(is_select_all_request("入力ボックスの文字をすべて選択して"))
        self.assertTrue(is_select_all_request("テキスト欄の中身を全部選択して"))
        self.assertTrue(is_select_all_request("入力フィールドの文字をすべて選択してください"))
        self.assertTrue(is_select_all_request("入力ボックスの中身を全て選択してください"))
        self.assertTrue(is_select_all_request("入力欄の中の文字をすべて選択してください"))
        self.assertTrue(is_select_all_request("テキストフィールドの内容を全部選択して"))
        self.assertTrue(is_select_all_request("入力ボックス内をすべて選択してください"))

    def test_body_text_does_not_count_as_submission_status(self):
        goal = '「Hello world」をmessage fieldに入力して送信して、confirm "Message sent"'
        verifier = LiveGoalVerifier()
        verifier.begin_goal(goal)
        result = verifier.check(
            goal,
            Observation(
                "o1",
                "https://example.test/contact",
                dom_summary="Page text: Message sent",
            ),
        )
        self.assertFalse(result.achieved)

    def test_named_destination_requires_every_requested_term(self):
        result = self.verifier.check(
            "Open the Python downloads page",
            Observation("o1", "https://www.python.org/", title="Python"),
        )
        self.assertFalse(result.achieved)
        self.assertTrue(result.verifiable)

    def test_search_results_cannot_verify_opening_the_named_destination(self):
        result = self.verifier.check(
            "Open the downloads page on the official Python website",
            Observation(
                "search-results",
                "https://www.google.com/search?q=Open+the+downloads+page+on+the+Python+website",
                title="Open the downloads page on the Python website - Google Search",
            ),
        )
        self.assertFalse(result.achieved)
        self.assertTrue(result.verifiable)

    def test_verifies_explicit_japanese_web_search_query_from_current_url(self):
        result = self.verifier.check(
            "猫 動画を検索して",
            Observation("o1", "https://html.duckduckgo.com/html/?q=%E7%8C%AB+%E5%8B%95%E7%94%BB"),
        )
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_verifies_search_query_on_a_site_specific_search_url(self):
        goal = "YouTubeで猫の動画を検索して"
        result = self.verifier.check(
            goal,
            Observation("o1", "https://www.youtube.com/results?search_query=%E7%8C%AB%E3%81%AE%E5%8B%95%E7%94%BB"),
        )
        self.assertTrue(result.achieved)
        self.assertFalse(self.verifier.check(
            goal,
            Observation("o2", "https://html.duckduckgo.com/html/?q=%E7%8C%AB%E3%81%AE%E5%8B%95%E7%94%BB"),
        ).achieved)

    def test_search_url_does_not_verify_loading_or_human_challenge(self):
        url = "https://html.duckduckgo.com/html/?q=Mount+Fuji"
        for observation in (
            Observation("loading", url, is_loading=True),
            Observation("challenge", url, dom_summary="Unfortunately, bots use DuckDuckGo too."),
        ):
            with self.subTest(state=observation.observation_id):
                self.assertFalse(self.verifier.check("Search for Mount Fuji", observation).achieved)

    def test_youtube_search_title_does_not_verify_opening_a_named_video(self):
        goal = "Open Big Buck Bunny"
        results = Observation(
            "results", "https://www.youtube.com/results?search_query=Big+Buck+Bunny",
            title="Big Buck Bunny - YouTube",
        )
        watch = Observation(
            "watch", "https://www.youtube.com/watch?v=fixture",
            title="Big Buck Bunny - YouTube",
        )
        self.assertFalse(self.verifier.check(goal, results).achieved)
        self.assertTrue(self.verifier.check(goal, watch).achieved)

    def test_verifies_requested_media_pause_from_visible_media_state(self):
        result = self.verifier.check(
            "動画を一時停止して",
            Observation("o1", "https://example.test/watch", candidate_media_state={"video-1": {"paused": True}}),
        )
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_verifies_japanese_song_play_request_from_current_media_state(self):
        goal = "元気の出る曲をかけて"
        observation = Observation(
            "playing-song", "https://www.youtube.com/watch?v=fixture",
            candidate_roles={"player": "video"},
            candidate_media_state={"player": {"paused": False, "clockAdvanced": True}},
        )
        result = self.verifier.check(goal, observation)
        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

        paused = Observation(
            "paused-song", observation.url,
            candidate_roles={"player": "video"},
            candidate_media_state={"player": {"paused": True}},
        )
        self.assertFalse(self.verifier.check(goal, paused).achieved)

    def test_text_selection_requires_a_focused_field_and_full_selection(self):
        goal = "入力欄の文字をすべて選択して"
        self.assertTrue(is_select_all_request("すべて選択して"))
        self.assertTrue(is_select_all_request("入力欄の中身をすべて選択して"))
        self.assertTrue(is_select_all_request("Select the entire value in the focused textbox."))
        self.assertTrue(is_select_all_request("Please select all text in the focused field."))
        self.assertTrue(is_select_all_request("Highlight all text in the focused field."))
        self.assertFalse(is_select_all_request("Select the first result."))
        empty = Observation("e", "https://example.test/", focused_candidate="query")
        selected = Observation(
            "s", empty.url, focused_candidate="query", focused_text_selected_all=True
        )
        self.assertFalse(self.verifier.check(goal, empty).achieved)
        self.assertTrue(self.verifier.check(goal, selected).achieved)

    def test_spoken_percent_requires_the_observed_media_volume(self):
        goal = "動画の音量を３０パーセントにして"
        for actual, expected in ((1.0, False), (0.3, True)):
            observation = Observation(
                "media", "https://example.test/watch",
                candidate_roles={"v": "video"},
                candidate_media_state={"v": {"volume": actual}},
            )
            self.assertEqual(self.verifier.check(goal, observation).achieved, expected)

    def test_relative_seek_requires_new_observed_playback_position(self):
        goal = "動画を10秒戻して"
        url = "https://example.test/watch"
        previous = MediaSeek("old", 40, 30, 120, "video")
        wrong = MediaSeek("wrong", 35, 45, 120, "video")
        correct = MediaSeek("new", 35, 25.1, 120, "video")
        for seek, expected in ((previous, False), (wrong, False), (correct, True)):
            observation = Observation(
                seek.observation_id, url, media_seek=seek,
                candidate_media_state={"video": {"currentTime": seek.position}},
            )
            self.assertEqual(self.verifier.check(goal, observation).achieved, expected)

    def test_paused_audio_does_not_satisfy_pause_video_request(self):
        observation = Observation(
            "o1", "https://example.test/watch",
            candidate_roles={"audio-1": "audio", "video-1": "video"},
            candidate_media_state={"audio-1": {"paused": True}, "video-1": {"paused": False}},
        )
        result = self.verifier.check("動画を一時停止して", observation)
        self.assertFalse(result.achieved)
        self.assertTrue(result.verifiable)

    def test_one_paused_video_cannot_verify_an_ambiguous_multi_video_request(self):
        observation = Observation(
            "o1", "https://example.test/watch",
            candidate_roles={"video-1": "video", "video-2": "video"},
            candidate_media_state={"video-1": {"paused": True}, "video-2": {"paused": False}},
        )
        result = self.verifier.check("動画を一時停止して", observation)
        self.assertFalse(result.achieved)
        self.assertFalse(result.verifiable)

    def test_youtube_primary_player_can_verify_among_multiple_visible_videos(self):
        observation = Observation(
            "o1", "https://www.youtube.com/watch?v=movie123",
            candidate_roles={"main": "video", "preview": "video"},
            candidate_media_state={
                "main": {"paused": False, "clockAdvanced": True, "primary": True},
                "preview": {"paused": False, "clockAdvanced": False, "primary": False},
            },
        )

        result = self.verifier.check(
            "https://www.youtube.com/watch?v=movie123 を開いて動画を再生して", observation
        )

        self.assertTrue(result.achieved)
        self.assertTrue(result.verifiable)

    def test_quoted_media_label_distinguishes_players(self):
        observation = Observation(
            "o1", "https://example.test/watch",
            candidate_roles={"v1": "video", "v2": "video"},
            candidate_descriptions={
                "v1": "video 広告 media_state={'paused': True}",
                "v2": "video 本編 media_state={'paused': False}",
            },
            candidate_media_state={"v1": {"paused": True}, "v2": {"paused": False}},
        )
        self.assertTrue(self.verifier.check("「広告」の動画を一時停止して", observation).achieved)
        self.assertFalse(self.verifier.check("「本編」の動画を一時停止して", observation).achieved)
        self.assertFalse(self.verifier.check("「予告」の動画を一時停止して", observation).achieved)

    def test_media_goal_does_not_match_the_opposite_state(self):
        result = self.verifier.check(
            "動画を一時停止して",
            Observation("o1", "https://example.test/watch", candidate_media_state={"video-1": {"paused": False}}),
        )
        self.assertFalse(result.achieved)
        self.assertTrue(result.verifiable)

    def test_negated_media_instruction_is_never_verified_as_a_positive_goal(self):
        result = self.verifier.check(
            "動画を一時停止しないで",
            Observation("o1", "https://example.test/watch", candidate_media_state={"video-1": {"paused": True}}),
        )
        self.assertFalse(result.achieved)
        self.assertFalse(result.verifiable)

    def test_back_checks_the_original_history_entry_and_index(self):
        goal = "前のページに戻って"
        current = "https://example.test/current"
        prior = "https://example.test/prior"
        initial = Observation("start", current, history_index=2, previous_history_url=prior)
        self.assertFalse(self.verifier.check(goal, initial).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("wrong", prior, history_index=3)).achieved)
        self.assertTrue(self.verifier.check(goal, Observation("back", prior, history_index=1)).achieved)

    def test_forward_checks_the_original_next_history_entry(self):
        goal = "次のページに進んで"
        target = "https://example.test/next"
        initial = Observation("start", "https://example.test/current", history_index=0, next_history_url=target)
        self.assertFalse(self.verifier.check(goal, initial).achieved)
        self.assertFalse(self.verifier.check(goal, Observation("wrong", target, history_index=2)).achieved)
        self.assertTrue(self.verifier.check(goal, Observation("forward", target, history_index=1)).achieved)

    def test_unknown_free_form_goal_is_explicitly_unverifiable(self):
        result = self.verifier.check(
            "Make this page more useful", Observation("o1", "https://example.com/")
        )
        self.assertFalse(result.achieved)
        self.assertFalse(result.verifiable)


if __name__ == "__main__":
    unittest.main()
