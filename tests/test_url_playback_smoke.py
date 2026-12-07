import unittest

from lightbrowse.agent_loop import Action, Observation
from scripts.smoke_scopes import is_playback_action


class PlaybackSmokeScopeTests(unittest.TestCase):
    def setUp(self):
        self.destination = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
        self.observation = Observation(
            observation_id="current",
            url=self.destination,
            candidates=("play", "comment"),
            candidate_descriptions={
                "play": "button 再生（k）",
                "comment": "button コメントを追加",
            },
            candidate_roles={"play": "button", "comment": "button"},
        )

    def test_allows_media_play_and_current_visible_play_button(self):
        self.assertTrue(is_playback_action(
            Action("media", "current", parameters={"command": "play"}),
            self.observation, self.destination,
        ))
        self.assertTrue(is_playback_action(
            Action("click", "current", target_id="play"),
            self.observation, self.destination,
        ))

    def test_rejects_pause_other_buttons_stale_targets_and_other_pages(self):
        self.assertFalse(is_playback_action(
            Action("media", "current", parameters={"command": "pause"}),
            self.observation, self.destination,
        ))
        self.assertFalse(is_playback_action(
            Action("click", "current", target_id="comment"),
            self.observation, self.destination,
        ))
        self.assertFalse(is_playback_action(
            Action("click", "old", target_id="play"),
            self.observation, self.destination,
        ))
        elsewhere = Observation(
            observation_id="elsewhere", url="https://www.youtube.com/",
            candidates=("play",), candidate_descriptions={"play": "button Play"},
            candidate_roles={"play": "button"},
        )
        self.assertFalse(is_playback_action(
            Action("click", "elsewhere", target_id="play"), elsewhere, self.destination,
        ))


if __name__ == "__main__":
    unittest.main()
