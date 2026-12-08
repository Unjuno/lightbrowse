import unittest

from lightbrowse.agent_loop import Action, Observation
from lightbrowse.d1_visual_confirmation import needs_visual_click_confirmation


class VisualConfirmationRoutingTests(unittest.TestCase):
    def test_visual_reference_with_screenshot_requires_confirmation_when_enabled(self):
        observation = Observation("visual", "https://example.test/", screenshot=b"image")
        action = Action("click", "visual", "target")
        self.assertTrue(needs_visual_click_confirmation(
            goal="Click the yellow square on the right",
            observation=observation,
            action=action,
            enabled=True,
        ))

    def test_visual_reference_without_screenshot_does_not_require_confirmation(self):
        observation = Observation("no-image", "https://example.test/")
        action = Action("click", "no-image", "target")
        self.assertFalse(needs_visual_click_confirmation(
            goal="Click the yellow square on the right",
            observation=observation,
            action=action,
            enabled=True,
        ))

    def test_nonvisual_goal_does_not_require_confirmation(self):
        observation = Observation("text-link", "https://example.test/", screenshot=b"image")
        action = Action("click", "text-link", "target")
        self.assertFalse(needs_visual_click_confirmation(
            goal="Open the Documentation link",
            observation=observation,
            action=action,
            enabled=True,
        ))

    def test_confirmation_setting_can_disable_the_visual_check(self):
        observation = Observation("disabled", "https://example.test/", screenshot=b"image")
        action = Action("click", "disabled", "target")
        self.assertFalse(needs_visual_click_confirmation(
            goal="Click the yellow square on the right",
            observation=observation,
            action=action,
            enabled=False,
        ))


if __name__ == "__main__":
    unittest.main()
