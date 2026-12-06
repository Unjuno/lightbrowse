import unittest
from dataclasses import replace

from lightbrowse.agent_loop import Observation
from lightbrowse.browser_actions import offer_browser_actions


class BrowserActionTests(unittest.TestCase):
    def test_audio_approved_asr_alternative_is_an_explicit_search_choice(self):
        observation = Observation(
            "voice", "https://example.test/", input_origin="continuous microphone",
            voice_text_approved=True,
            voice_text_alternatives=("ユーチューブで手話のあいさつを検索して",),
        )

        offered = offer_browser_actions(
            observation, "youtubeで主話の挨拶を検索して",
        )

        alternative = offered["navigate-search-asr-alternative-0"][1]
        self.assertEqual(alternative.action_type, "navigate")
        self.assertEqual(alternative.parameters["search_site"], "youtube")
        self.assertEqual(alternative.parameters["destination"], "手話のあいさつ")

    def test_audio_approved_information_question_alternative_is_searchable(self):
        observation = Observation(
            "voice-question", "about:blank", input_origin="continuous microphone",
            voice_text_approved=True,
            voice_text_alternatives=("When were finishing schools first established?",),
        )

        offered = offer_browser_actions(
            observation, "When did finishing schools originate?",
        )

        alternative = offered["navigate-search-asr-alternative-0"][1]
        self.assertEqual(alternative.action_type, "navigate")
        self.assertEqual(alternative.parameters["mode"], "search")
        self.assertEqual(alternative.parameters["destination"], "When were finishing schools first established?")

    def test_asr_alternative_command_is_not_searched_as_raw_instruction(self):
        observation = Observation(
            "voice-question-command-alternative", "about:blank",
            input_origin="continuous microphone", voice_text_approved=True,
            voice_text_alternatives=("Open that page.",),
        )

        offered = offer_browser_actions(
            observation, "When did finishing schools originate?",
        )

        self.assertNotIn("navigate-search-asr-alternative-0", offered)

    def test_named_page_search_does_not_use_a_cross_origin_search_form(self):
        observation = Observation(
            "docs", "https://docs.python.org/3/library/", title="Python Standard Library",
            candidates=("docs:e9",), candidate_roles={"docs:e9": "searchbox"},
            candidate_descriptions={"docs:e9": "searchbox Quick search"},
            candidate_search_same_origin={"docs:e9": False},
        )

        offered = offer_browser_actions(observation, "Open the 'heapq' page.")

        self.assertNotIn("type:e9:quoted-0", offered)
        self.assertNotIn("type:e9:named-destination", offered)

    def test_finish_is_not_offered_before_independent_goal_verification(self):
        observation = Observation("unverified", "https://example.test/", can_go_back=True)

        offered = offer_browser_actions(observation, "Go back to the previous page.", allow_finish=False)

        self.assertNotIn("finish", offered)
        self.assertIn("browser-back", offered)
        self.assertIn("finish", offer_browser_actions(observation, "Go back to the previous page.", allow_finish=True))

    def test_navigation_uses_only_the_url_from_a_compound_request(self):
        observation = Observation("obs", "https://example.test/")
        destination = "https://example.test/watch?v=42"
        for goal in (f"{destination} を開いて動画を再生して", f"Open {destination} and play the video"):
            with self.subTest(goal=goal):
                _, action = offer_browser_actions(observation, goal)["navigate-url"]
                self.assertEqual(action.parameters["destination"], destination)
                self.assertNotIn("navigate-url", offer_browser_actions(Observation("arrived", destination), goal))
                normalized = "https://EXAMPLE.TEST/watch/?v=42"
                self.assertNotIn("navigate-url", offer_browser_actions(Observation("normalized", normalized), goal))
                self.assertIn("navigate-url", offer_browser_actions(Observation("other", destination.replace("42", "43")), goal))
        self.assertNotIn("navigate-url", offer_browser_actions(observation, f"Open {destination} or https://example.test/other"))

    def test_youtube_theme_refresh_keeps_the_video_identity(self):
        destination = "https://www.youtube.com/watch?v=original"
        for url, needs_navigation in (
            (destination + "&themeRefresh=1", False),
            (destination + "&v=other&themeRefresh=1", True),
            (destination.replace("original", "other") + "&themeRefresh=1", True),
        ):
            with self.subTest(url=url):
                offered = offer_browser_actions(Observation("obs", url), f"Open {destination} and play")
                self.assertEqual("navigate-url" in offered, needs_navigation)

    def test_playback_wait_is_offered_only_at_the_requested_page_without_a_player(self):
        destination = "https://example.test/watch"
        goal = f"Open {destination} and play the video"
        self.assertIn("wait-player", offer_browser_actions(Observation("obs", destination), goal))
        self.assertNotIn("wait-player", offer_browser_actions(Observation("obs", "https://elsewhere.test/"), goal))
        player = Observation("obs", destination, candidate_media_state={"video": {"paused": True}})
        self.assertNotIn("wait-player", offer_browser_actions(player, goal))

    def test_youtube_watch_page_waits_for_the_player_before_restarting_search(self):
        goal = "Search YouTube for 'Cosmos Laundromat' and play a matching video."
        watch = Observation("obs", "https://www.youtube.com/watch?v=movie123")
        results = Observation("obs-results", "https://www.youtube.com/results?search_query=Cosmos")
        starting_player = Observation(
            "obs-player", "https://www.youtube.com/watch?v=movie123",
            candidates=("video",), candidate_roles={"video": "video"},
            candidate_media_state={"video": {"paused": False, "currentTime": 0.4, "clockAdvanced": False}},
        )

        self.assertIn("wait-player", offer_browser_actions(watch, goal))
        self.assertIn("wait-player", offer_browser_actions(starting_player, goal))
        self.assertNotIn("wait-player", offer_browser_actions(results, goal))

    def test_youtube_playback_candidates_prioritize_visible_results_matching_query(self):
        goal = "Search YouTube for 'Kitbull Pixar SparkShorts film' and play a matching video."
        observation = Observation(
            "results", "https://www.youtube.com/results?search_query=Kitbull+Pixar+SparkShorts+film",
            candidates=("search-filter", "all-tab", "sponsored", "sponsored-title", "kitbull-duration", "kitbull-title", "pixar-title"),
            candidate_descriptions={
                "sponsored": "link 5:04",
                "search-filter": "button Search filters",
                "all-tab": "tab All",
                "sponsored-title": "link Sporty Snoopy snowboarding compilation Apple TV",
                "kitbull-duration": "link 7:36",
                "kitbull-title": "link Kitbull - Animation short film (2019) - Pixar",
                "pixar-title": "link Pixar - Kitbull official short",
            },
            candidate_roles={item: "link" for item in (
                "sponsored", "sponsored-title", "kitbull-duration", "kitbull-title", "pixar-title"
            )} | {"search-filter": "button", "all-tab": "tab"},
        )

        offered = offer_browser_actions(observation, goal)

        self.assertIn("click:kitbull-title", offered)
        self.assertIn("click:pixar-title", offered)
        self.assertNotIn("click:sponsored", offered)
        self.assertNotIn("click:sponsored-title", offered)
        self.assertNotIn("click:kitbull-duration", offered)
        self.assertNotIn("click:search-filter", offered)
        self.assertNotIn("click:all-tab", offered)

    def test_youtube_matching_watch_title_remains_clickable_when_link_is_compact(self):
        goal = "Search YouTube for 'Charge Blender Studio open movie animation' and play a matching video."
        observation = Observation(
            "compact-result", "https://www.youtube.com/results?search_query=Charge+Blender+Studio+open+movie+animation",
            candidates=("charge-title", "channel-link"),
            candidate_descriptions={
                "charge-title": "link CHARGE - Blender Open Movie",
                "channel-link": "link Blender Studio",
            },
            candidate_roles={"charge-title": "link", "channel-link": "link"},
            candidate_bounds={
                "charge-title": (340, 260, 420, 24),
                "channel-link": (340, 290, 90, 24),
            },
            candidate_link_paths={"charge-title": "/watch?v=charge123", "channel-link": "/@BlenderStudio"},
        )

        offered = offer_browser_actions(observation, goal)

        self.assertIn("click:charge-title", offered)
        self.assertNotIn("click:channel-link", offered)

    def test_full_video_request_filters_youtube_shorts_when_a_matching_watch_result_exists(self):
        goal = "Search YouTube for 'Spring Blender movie' and play it."
        observation = Observation(
            "results", "https://www.youtube.com/results?search_query=Spring+Blender+movie",
            candidates=("short-result", "watch-result"),
            candidate_descriptions={
                "short-result": "link Spring by Blender Studio #shorts",
                "watch-result": "link Spring - Blender Studio Open Movie",
            },
            candidate_roles={"short-result": "link", "watch-result": "link"},
            candidate_link_paths={"short-result": "/shorts/abc", "watch-result": "/watch?v=def"},
        )

        offered = offer_browser_actions(observation, goal)

        self.assertNotIn("click:short-result", offered)
        self.assertIn("click:watch-result", offered)

    def test_youtube_playback_keeps_candidates_when_query_has_no_visible_text_match(self):
        goal = "Search YouTube for 'unusual astronomical event' and play a matching video."
        observation = Observation(
            "results", "https://www.youtube.com/results?search_query=unusual+astronomical+event",
            candidates=("video-a", "video-b"),
            candidate_descriptions={"video-a": "link Aurora time lapse", "video-b": "link Night sky tour"},
            candidate_roles={"video-a": "link", "video-b": "link"},
        )

        offered = offer_browser_actions(observation, goal)

        self.assertIn("click:video-a", offered)
        self.assertIn("click:video-b", offered)

    def test_wait_is_offered_while_the_current_page_is_loading(self):
        observation = Observation("loading", "https://example.test/", is_loading=True)

        offered = offer_browser_actions(observation, "Open https://www.gnu.org/")

        self.assertIn("wait-load", offered)
        self.assertEqual(offered["wait-load"][1].action_type, "wait")
        self.assertGreaterEqual(offered["wait-load"][1].parameters["milliseconds"], 100)
        self.assertIn("stop-loading", offered)
        self.assertNotIn("wait-load", offer_browser_actions(
            Observation("idle", "https://example.test/", is_loading=False), "Open https://www.gnu.org/"
        ))

    def test_model_gets_generic_navigation_click_text_and_page_controls(self):
        observation = Observation(
            observation_id="obs-8",
            url="https://example.test/",
            candidates=("search-field", "downloads-link"),
            candidate_descriptions={
                "search-field": "textbox Search site",
                "downloads-link": "link Downloads",
            },
            candidate_roles={"search-field": "textbox", "downloads-link": "link"},
            screenshot=b"synthetic screenshot",
            viewport_size=(800, 600),
            can_go_back=True,
            can_go_forward=False,
            can_scroll_down=True,
            focused_candidate="downloads-link",
        )

        offered = offer_browser_actions(observation, "Search for \"blue whales\"")

        self.assertEqual(offered["navigate-search"][1].parameters["destination"], "blue whales")
        self.assertIn("Search DuckDuckGo", offered["navigate-search"][0])
        self.assertIn("when the requested content is not already available", offered["navigate-search"][0])
        self.assertIn("click:downloads-link", offered)
        self.assertIn("type:search-field:quoted-0", offered)
        self.assertNotIn("type:search-field:request", offered)
        self.assertEqual(offered["type:search-field:quoted-0"][1].parameters["text"], "blue whales")
        self.assertIn("browser-back", offered)
        self.assertNotIn("browser-forward", offered)
        self.assertIn("scroll-down", offered)
        self.assertFalse(any(key.startswith("screen:") for key in offered))
        self.assertFalse(any(key.startswith("key:") for key in offered))
        self.assertIn("ask-user", offered)
        self.assertIn("finish", offered)

    def test_explicit_page_edge_scroll_prunes_conflicting_and_stepwise_choices(self):
        observation = Observation(
            "long-page", "https://example.test/report",
            can_scroll_up=True, can_scroll_down=True,
        )

        bottom = offer_browser_actions(observation, "Go to the end of the rainfall measurements.")
        self.assertIn("scroll-bottom", bottom)
        self.assertNotIn("scroll-top", bottom)
        self.assertNotIn("scroll-up", bottom)
        self.assertNotIn("scroll-down", bottom)

        all_the_way_down = offer_browser_actions(
            observation, "Scroll all the way down the instrument calibration sheet."
        )
        self.assertIn("scroll-bottom", all_the_way_down)
        self.assertNotIn("scroll-down", all_the_way_down)
        self.assertNotIn("scroll-top", all_the_way_down)
        self.assertNotIn("scroll-up", all_the_way_down)

        top = offer_browser_actions(observation, "Return to the beginning of the visitor parking guide.")
        self.assertIn("scroll-top", top)
        self.assertNotIn("scroll-bottom", top)
        self.assertNotIn("scroll-up", top)
        self.assertNotIn("scroll-down", top)

    def test_reach_bottom_and_return_to_beginning_are_explicit_edge_scrolls(self):
        observation = Observation(
            "long-page", "https://example.test/report",
            can_scroll_up=True, can_scroll_down=True,
        )

        bottom = offer_browser_actions(observation, "Reach the bottom of the electrical inspection record.")
        self.assertIn("scroll-bottom", bottom)
        self.assertNotIn("scroll-down", bottom)
        self.assertNotIn("scroll-top", bottom)

        top = offer_browser_actions(observation, "Return to the beginning of the 倉庫入出庫台帳.")
        self.assertIn("scroll-top", top)
        self.assertNotIn("scroll-up", top)
        self.assertNotIn("scroll-bottom", top)

    def test_explicit_page_edge_scroll_is_offered_even_when_scroll_state_is_unavailable(self):
        observation = Observation("scroll-state-unavailable", "https://example.test/report")

        self.assertIn("scroll-bottom", offer_browser_actions(observation, "Go to the very bottom of this page."))
        self.assertIn("scroll-top", offer_browser_actions(observation, "Return to the beginning of this page."))

    def test_explicit_bottom_scroll_with_page_context_uses_one_direct_action(self):
        observation = Observation(
            "long-page", "https://example.test/report",
            can_scroll_up=True, can_scroll_down=True,
        )

        offered = offer_browser_actions(
            observation,
            "Go all the way down to the bottom of the west-wing light test log.",
        )

        self.assertIn("scroll-bottom", offered)
        self.assertNotIn("scroll-down", offered)

    def test_move_all_the_way_down_to_bottom_maps_to_direct_bottom_action(self):
        observation = Observation(
            "long-page", "https://example.test/report",
            can_scroll_up=True, can_scroll_down=True,
        )

        offered = offer_browser_actions(
            observation,
            "Move all the way down to the bottom of the harbor tide record.",
        )

        self.assertIn("scroll-bottom", offered)
        self.assertNotIn("scroll-down", offered)
        self.assertNotIn("scroll-up", offered)

    def test_ambiguous_scroll_request_keeps_incremental_choices(self):
        observation = Observation(
            "long-page", "https://example.test/report",
            can_scroll_up=True, can_scroll_down=True,
        )
        offered = offer_browser_actions(observation, "Scroll around the rainfall measurements.")
        self.assertIn("scroll-up", offered)
        self.assertIn("scroll-down", offered)

        all_the_way_down_negated = offer_browser_actions(
            observation, "Do not scroll all the way down the rainfall measurements."
        )
        self.assertIn("scroll-bottom", all_the_way_down_negated)
        self.assertIn("scroll-down", all_the_way_down_negated)

    def test_negated_page_edge_scroll_does_not_prune_choices(self):
        observation = Observation(
            "long-page", "https://example.test/report",
            can_scroll_up=True, can_scroll_down=True,
        )
        offered = offer_browser_actions(observation, "Do not scroll to the bottom of the report.")
        self.assertIn("scroll-top", offered)
        self.assertIn("scroll-bottom", offered)
        self.assertIn("scroll-up", offered)
        self.assertIn("scroll-down", offered)

    def test_search_request_does_not_offer_unrelated_reload_unless_page_failed(self):
        goal = "Search Google for the official pandas getting started documentation and open that page."
        observation = Observation("search", "https://example.com/")
        offered = offer_browser_actions(observation, goal)
        self.assertIn("navigate-search", offered)
        self.assertEqual(
            offered["navigate-search"][1].parameters["destination"],
            "the official pandas getting started documentation",
        )
        self.assertEqual(offered["navigate-search"][1].parameters["search_site"], "google")
        self.assertNotIn("reload", offered)
        self.assertFalse(any(key.startswith("screen:") for key in offered))
        self.assertIn("reload", offer_browser_actions(
            Observation("failed", "https://example.com/", page_load_failed=True), goal
        ))

    def test_named_destination_search_uses_page_name_and_site_context(self):
        offered = offer_browser_actions(
            Observation("python-home", "https://www.python.org/"),
            "Open the 'Downloads' page on the official Python website.",
        )
        self.assertEqual(offered["navigate-search"][1].parameters["destination"], "Downloads Python")

    def test_search_provider_host_is_not_added_to_named_destination_query(self):
        observation = Observation(
            "google-captcha", "https://www.google.com/sorry/index?continue=search",
        )

        offered = offer_browser_actions(observation, "Open the 'closest' page.")

        self.assertEqual(offered["navigate-search"][1].parameters["destination"], "closest")

        generic_page = offer_browser_actions(
            Observation("docs-index", "https://docs.python.org/3/library/index.html"),
            "Open the 'asyncio' page.",
        )
        self.assertEqual(generic_page["navigate-search"][1].parameters["destination"], "asyncio python org")

    def test_anaphoric_that_page_does_not_request_a_screenshot_coordinate(self):
        observation = Observation(
            "search", "https://example.com/", screenshot=b"synthetic", viewport_size=(900, 600),
        )
        offered = offer_browser_actions(
            observation, "Find and open the official pandas getting started page."
        )
        self.assertFalse(any(key.startswith("screen:") for key in offered))

    def test_search_term_with_visual_word_does_not_request_coordinate_actions(self):
        observation = Observation(
            "search", "https://example.com/", screenshot=b"synthetic", viewport_size=(900, 600),
        )
        offered = offer_browser_actions(observation, 'Search for "blue whales".')
        self.assertFalse(any(key.startswith("screen:") for key in offered))

    def test_japanese_search_uses_the_query_without_the_command(self):
        observation = Observation("search", "https://example.test/")
        offered = offer_browser_actions(observation, "「富士山の登山ルート」を検索してください。")
        self.assertEqual(offered["navigate-search"][1].parameters["destination"], "富士山の登山ルート")

    def test_natural_search_phrase_offers_only_the_query_as_typed_text(self):
        observation = Observation(
            "natural-search", "https://example.test/",
            candidates=("search-box",),
            candidate_descriptions={"search-box": "searchbox Search"},
            candidate_roles={"search-box": "searchbox"},
        )
        offered = offer_browser_actions(
            observation, "Please search for ocean sounds in the search box."
        )
        self.assertEqual(
            offered["navigate-search"][1].parameters["destination"], "ocean sounds"
        )
        self.assertIn("type:search-box:dictated", offered)
        self.assertEqual(
            offered["type:search-box:dictated"][1].parameters["text"], "ocean sounds"
        )
        self.assertNotIn("type:search-box:request", offered)

    def test_unparsed_japanese_instruction_is_never_offered_as_field_data(self):
        observation = Observation(
            "unparsed-command", "https://example.test/",
            candidates=("search-box",),
            candidate_descriptions={"search-box": "searchbox Search"},
            candidate_roles={"search-box": "searchbox"},
        )
        offered = offer_browser_actions(observation, "検索欄の海の音を調べてください")
        self.assertFalse(any(key.startswith("type:") for key in offered))

    def test_explicit_youtube_search_preserves_the_site_and_exact_query(self):
        observation = Observation("search", "https://example.test/")
        for goal in ("YouTubeで「猫の動画」を検索して", 'Search for "猫の動画" on YouTube.'):
            with self.subTest(goal=goal):
                action = offer_browser_actions(observation, goal)["navigate-search"][1]
                self.assertEqual(action.parameters["destination"], "猫の動画")
                self.assertEqual(action.parameters["search_site"], "youtube")

    def test_focused_searchbox_offers_model_selected_exact_query_submit(self):
        observation = Observation(
            "youtube-results", "https://www.youtube.com/results?search_query=Other",
            candidates=("youtube-results:e0",),
            candidate_descriptions={"youtube-results:e0": "searchbox Search"},
            candidate_roles={"youtube-results:e0": "textbox"},
            focused_candidate="youtube-results:e0",
        )
        offered = offer_browser_actions(observation, "Search YouTube for 'Sintel' and play it.")
        action = offered["submit-search:e0"][1]
        self.assertEqual(action.action_type, "submit_search")
        self.assertEqual(action.target_id, "youtube-results:e0")
        self.assertEqual(action.parameters["query"], "Sintel")

    def test_youtube_search_result_preview_is_not_offered_as_requested_video_playback(self):
        observation = Observation(
            "youtube-preview", "https://www.youtube.com/results?search_query=Elephants+Dream+Blender+Open+Movie",
            candidates=("result-link", "channel-link", "preview-player"),
            candidate_descriptions={
                "result-link": "link Elephants Dream Blender Open Movie",
                "channel-link": "link Blender",
                "preview-player": "video Search results preview",
            },
            candidate_roles={"result-link": "link", "channel-link": "link", "preview-player": "video"},
            candidate_bounds={
                "result-link": (300, 300, 500, 60),
                "channel-link": (300, 370, 90, 24),
            },
            candidate_media_state={"preview-player": {"paused": True}},
        )
        offered = offer_browser_actions(
            observation, "Search YouTube for 'Elephants Dream Blender Open Movie' and play it."
        )
        self.assertIn("click:result-link", offered)
        self.assertNotIn("click:channel-link", offered)
        self.assertFalse(any(action.action_type == "media" for _, action in offered.values()))

        channel_page = Observation(
            "youtube-channel", "https://www.youtube.com/@blender/videos",
            candidates=("channel-player", "video-link"),
            candidate_descriptions={
                "channel-player": "video channel trailer",
                "video-link": "link Elephants Dream full film",
            },
            candidate_roles={"channel-player": "video", "video-link": "link"},
            candidate_media_state={"channel-player": {"paused": True}},
        )
        channel_actions = offer_browser_actions(
            channel_page, "Search YouTube for 'Elephants Dream Blender Open Movie' and play it."
        )
        self.assertFalse(any(action.action_type == "media" for _, action in channel_actions.values()))
        self.assertIn("click:video-link", channel_actions)

        watch_page = Observation(
            "youtube-watch", "https://www.youtube.com/watch?v=TLkA0RELQ1g",
            candidates=("watch-player",),
            candidate_descriptions={"watch-player": "video Elephants Dream"},
            candidate_roles={"watch-player": "video"},
            candidate_media_state={"watch-player": {"paused": True}},
        )
        watch_actions = offer_browser_actions(
            watch_page, "Search YouTube for 'Elephants Dream Blender Open Movie' and play it."
        )
        self.assertIn("media:watch-player:play", watch_actions)

    def test_unsupported_youtube_player_routes_back_to_results_or_user(self):
        observation = Observation(
            "youtube-watch", "https://www.youtube.com/watch?v=unsupported",
            candidate_media_state={"watch-player": {"primary": True, "playbackUnsupported": True}},
            can_go_back=True,
        )
        offered = offer_browser_actions(
            observation, "Search YouTube for 'Cosmos Laundromat' and play a matching video."
        )

        self.assertIn("browser-back", offered)
        self.assertIn("ask-user", offered)
        self.assertNotIn("navigate-search", offered)
        self.assertFalse(any(action.action_type == "media" for _, action in offered.values()))
        self.assertIn("different", offered["browser-back"][0].casefold())

    def test_youtube_watch_page_does_not_restart_search_before_player_is_checked(self):
        observation = Observation(
            "youtube-watch", "https://www.youtube.com/watch?v=still-loading",
            candidates=("watch-player",),
            candidate_descriptions={"watch-player": "video Requested result"},
            candidate_roles={"watch-player": "video"},
            candidate_media_state={"watch-player": {"paused": True, "currentTime": 0}},
            can_go_back=True,
        )

        offered = offer_browser_actions(
            observation, "Search YouTube for 'Requested result' and play a matching video."
        )

        self.assertIn("media:watch-player:play", offered)
        self.assertNotIn("navigate-search", offered)
        self.assertIn("browser-back", offered)

    def test_youtube_watch_page_without_media_waits_instead_of_researching(self):
        observation = Observation(
            "youtube-watch", "https://www.youtube.com/watch?v=still-loading",
            candidate_media_state={},
        )

        offered = offer_browser_actions(
            observation, "Search YouTube for 'Requested result' and play a matching video."
        )

        self.assertIn("wait-player", offered)
        self.assertNotIn("navigate-search", offered)

    def test_matching_youtube_media_results_do_not_offer_stale_search_buttons(self):
        observation = Observation(
            "youtube-results", "https://www.youtube.com/results?search_query=Sintel+Trailer",
            candidates=("video-link", "search-field", "search-button", "filter-button"),
            candidate_descriptions={
                "video-link": "link Sintel trailer",
                "search-field": "searchbox Search",
                "search-button": "button Search",
                "filter-button": "button Filters",
            },
            candidate_roles={"video-link": "link", "search-field": "searchbox",
                             "search-button": "button", "filter-button": "button"},
            focused_candidate="search-field",
        )
        offered = offer_browser_actions(observation, "Search YouTube for 'Sintel Trailer' and play it.")
        self.assertIn("click:video-link", offered)
        self.assertNotIn("navigate-search", offered)
        self.assertNotIn("submit-search:search-field", offered)
        self.assertFalse(any(key.startswith("type:search-field:") for key in offered))
        self.assertNotIn("click:search-button", offered)
        self.assertNotIn("click:filter-button", offered)

    def test_youtube_playback_excludes_video_ids_that_failed_in_this_task(self):
        observation = Observation(
            "youtube-results", "https://www.youtube.com/results?search_query=music",
            candidates=("failed", "playable"),
            candidate_descriptions={
                "failed": "link Music video official trailer destination=/watch",
                "playable": "link Music video full short destination=/watch",
            },
            candidate_roles={"failed": "link", "playable": "link"},
            candidate_link_paths={"failed": "/watch", "playable": "/watch"},
            candidate_video_ids={"failed": "failed123", "playable": "playable456"},
            unplayable_video_ids=frozenset({"failed123"}),
        )

        offered = offer_browser_actions(observation, "Search YouTube for 'music' and play a matching video.")

        self.assertNotIn("click:failed", offered)
        self.assertIn("click:playable", offered)

    def test_unquoted_text_remains_available_as_exact_user_data(self):
        observation = Observation(
            "obs-text", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "textbox Search"},
            candidate_roles={"search-field": "textbox"},
        )

        offered = offer_browser_actions(observation, "blue whales")

        self.assertIn("type:search-field:request", offered)
        self.assertEqual(
            offered["type:search-field:request"][1].parameters["text"], "blue whales"
        )

    def test_dictated_japanese_field_value_is_offered_without_the_command(self):
        observation = Observation(
            "dictated", "https://example.test/",
            candidates=("search-field",),
            candidate_roles={"search-field": "searchbox"},
        )
        offered = offer_browser_actions(observation, "検索欄に猫の動画と入力して")
        self.assertEqual(offered["type:search-field:dictated"][1].parameters["text"], "猫の動画")
        self.assertNotIn("type:search-field:request", offered)

    def test_asr_text_is_not_offered_until_microphone_audio_is_approved(self):
        observation = Observation(
            "voice-unverified", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
            input_origin="continuous microphone",
        )

        unverified = offer_browser_actions(observation, "Type cat video in the search box.")
        approved = offer_browser_actions(
            replace(observation, voice_text_approved=True),
            "Type cat video in the search box.",
        )

        self.assertFalse(any(key.startswith("type:") for key in unverified))
        self.assertEqual(
            approved["type:search-field:dictated"][1].parameters["text"],
            "cat video",
        )

    def test_audio_approved_microphone_offers_alternative_asr_value_to_d1(self):
        observation = Observation(
            "voice-alternative", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
            input_origin="continuous microphone",
            voice_text_approved=True,
            voice_text_alternatives=("Type red fox videos in the search box.",),
        )

        offered = offer_browser_actions(
            observation,
            "Type red fox video in the search box.",
        )

        alternatives = [
            action for choice, (_description, action) in offered.items()
            if choice.startswith("type:search-field:alternative-")
        ]
        self.assertEqual(len(alternatives), 1)
        self.assertEqual(alternatives[0].parameters["text"], "red fox videos")

    def test_unquoted_english_dictation_offers_exact_value_to_d1(self):
        observation = Observation(
            "unquoted-en", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
        )
        offered = offer_browser_actions(observation, "Type cat videos in the search box.")
        action = offered["type:search-field:dictated"][1]
        self.assertEqual(action.parameters["text"], "cat videos")

    def test_unquoted_japanese_search_box_dictation_offers_exact_value_to_d1(self):
        observation = Observation(
            "unquoted-ja", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
        )
        offered = offer_browser_actions(observation, "検索ボックスにねこの動画と入力して")
        action = offered["type:search-field:dictated"][1]
        self.assertEqual(action.parameters["text"], "ねこの動画")

    def test_japanese_ireru_dictation_offers_the_exact_value_to_d1(self):
        observation = Observation(
            "unquoted-ja-ireru", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
        )
        offered = offer_browser_actions(observation, "検索欄に梅の花の写真と入れてください。")
        action = offered["type:search-field:dictated"][1]
        self.assertEqual(action.parameters["text"], "梅の花の写真")

    def test_japanese_value_before_search_field_offers_exact_value_to_d1(self):
        observation = Observation(
            "unquoted-ja-reversed", "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
        )
        offered = offer_browser_actions(observation, "猫の動画を検索欄に入力して")
        action = offered["type:search-field:dictated"][1]
        self.assertEqual(action.parameters["text"], "猫の動画")

    def test_browser_action_choices_are_bound_to_the_observed_page(self):
        observation = Observation("obs-42", "https://example.test/")

        offered = offer_browser_actions(observation, "Open this URL")

        for _description, action in offered.values():
            self.assertEqual(action.observation_id, "obs-42")
        self.assertFalse(any(key.startswith("screen:") for key in offered))

    def test_visual_coordinate_choices_are_offered_when_dom_has_no_targets(self):
        observation = Observation(
            "visual-1", "https://canvas.test", screenshot=b"image", viewport_size=(900, 600)
        )

        offered = offer_browser_actions(observation, "Click the visible control")

        self.assertEqual(sum(key.startswith("screen:") for key in offered), 9)
        action = offered["screen:r1:c1"][1]
        self.assertEqual(action.parameters["coordinate"], {"x": 450, "y": 300, "observation_id": "visual-1"})
        top_left = offered["screen:r0:c0"][1]
        self.assertEqual(top_left.parameters["coordinate"], {"x": 150, "y": 100, "observation_id": "visual-1"})

    def test_visual_coordinate_choices_are_also_offered_with_dom_targets(self):
        observation = Observation(
            "visual-and-dom", "https://canvas.test",
            candidates=("dom-link",),
            candidate_descriptions={"dom-link": "link Documentation"},
            candidate_roles={"dom-link": "link"},
            candidate_bounds={"dom-link": (12, 34, 120, 26)},
            screenshot=b"image",
            viewport_size=(900, 600),
        )

        offered = offer_browser_actions(observation, "Click the yellow canvas button")

        self.assertIn("click:dom-link", offered)
        self.assertIn("viewport rectangle (12, 34, 120, 26)", offered["click:dom-link"][0])
        self.assertIn("center (72, 47)", offered["click:dom-link"][0])
        self.assertIn("screen:r1:c1", offered)
        self.assertEqual(
            offered["screen:r1:c1"][1].parameters["coordinate"]["observation_id"],
            "visual-and-dom",
        )

    def test_spatial_choices_are_not_added_to_ordinary_dom_tasks(self):
        observation = Observation(
            "ordinary-form", "https://form.test/",
            candidates=("search",),
            candidate_descriptions={"search": "searchbox Search"},
            candidate_roles={"search": "searchbox"},
            screenshot=b"image",
            viewport_size=(900, 600),
        )

        offered = offer_browser_actions(observation, 'Type "solar eclipse" into Search.')

        self.assertIn("type:search:quoted-0", offered)
        self.assertFalse(any(choice_id.startswith("screen:") for choice_id in offered))

    def test_focused_text_control_offers_common_editing_shortcuts(self):
        observation = Observation(
            "keyboard-1",
            "https://example.test/",
            candidates=("search-field",),
            candidate_descriptions={"search-field": "searchbox Search"},
            candidate_roles={"search-field": "searchbox"},
            focused_candidate="search-field",
        )

        offered = offer_browser_actions(observation, "Select and replace this search text")

        self.assertIn("key:ctrl-a", offered)
        self.assertIn("key:shift-tab", offered)
        self.assertIn("key:backspace", offered)
        self.assertEqual(offered["key:ctrl-a"][1].parameters["key"], "CTRL+A")
        from lightbrowse.browser_actions import SUPPORTED_KEYS
        self.assertEqual(
            {entry[1].parameters["key"] for key, entry in offered.items() if key.startswith("key:")},
            set(SUPPORTED_KEYS),
        )


if __name__ == "__main__":
    unittest.main()
