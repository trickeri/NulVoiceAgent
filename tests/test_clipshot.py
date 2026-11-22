import unittest
from unittest.mock import patch

from nulvoiceagent import clipshot, dispatch


class ClipshotTests(unittest.TestCase):
    def test_trigger_anywhere_is_stripped(self):
        for said, want in [
            ("add screenshot, the bar is the wrong color", "the bar is the wrong color"),
            ("the bar is the wrong color. Add screenshot.", "the bar is the wrong color"),
            ("fix what I circled and attach the screenshot then rebuild", "fix what I circled then rebuild"),
            ("check the layout with my last screen shot", "check the layout"),
        ]:
            self.assertEqual(clipshot.extract(said), (want, True), said)

    def test_ordinary_mentions_do_not_trigger(self):
        for said in ["take a screenshot of the scene", "make the bar lerp green to red"]:
            self.assertEqual(clipshot.extract(said), (said, False))

    def test_do_send_attaches_latest_image(self):
        targets = {"Krita Claude": {"pane": "%9"}}
        with patch.object(dispatch, "pane_alive", return_value=True), \
             patch.object(dispatch, "_stash_payload"), patch.object(dispatch, "_mark_voice"), \
             patch.object(clipshot, "latest", return_value="/x/shot.png"), \
             patch.object(dispatch, "send", return_value=True) as send:
            res = dispatch._do_send("Krita Claude", "add screenshot, fix the icon", targets)
        self.assertTrue(res.ok)
        send.assert_called_once_with("%9", "fix the icon", image="/x/shot.png")

    def test_missing_screenshot_still_sends_and_says_so(self):
        targets = {"Krita Claude": {"pane": "%9"}}
        with patch.object(dispatch, "pane_alive", return_value=True), \
             patch.object(dispatch, "_stash_payload"), patch.object(dispatch, "_mark_voice"), \
             patch.object(clipshot, "latest", return_value=None), \
             patch.object(dispatch, "send", return_value=True) as send:
            res = dispatch._do_send("Krita Claude", "fix the icon", targets, attach=True)
        send.assert_called_once_with("%9", "fix the icon", image=None)
        self.assertIn("couldn't find a screenshot", res.say)


if __name__ == "__main__":
    unittest.main()
