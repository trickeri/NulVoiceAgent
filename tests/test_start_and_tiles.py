import unittest
from unittest.mock import patch

from nulvoiceagent import brain, dispatch, intents, sessions


def _win(name, panes, empty):
    return {"window": "w1:1", "name": name, "focused": True, "pane_count": len(panes),
            "empty_panes": empty,
            "panes": [{"pane": p, "state": "empty" if p in empty else "claude:busy",
                       "position": "row 1 col 1"} for p in panes]}


class StartTests(unittest.TestCase):
    def _chat(self, raw):
        with patch.object(brain.dispatch, "load", return_value={}), \
             patch.object(brain, "_style_hint", return_value=""), \
             patch.object(brain, "_start_hint", return_value=""), \
             patch.object(brain, "_chat_dispatch", return_value=raw):
            return brain.chat_act("copy my tiling", [])

    def test_start_directive_is_parsed_and_not_spoken(self):
        reply, action, ask, start = self._chat(
            "On it. [[start: Tiling Claude | ~/programming/ricescripts | Copy layer -3's grid]]")
        self.assertEqual(reply, "On it.")
        self.assertEqual((action, ask), (None, None))
        self.assertEqual(start, ("Tiling Claude", "~/programming/ricescripts", "Copy layer -3's grid"))

    def test_open_pane_wins_over_start(self):
        _, _, ask, start = self._chat("Ok. [[ask: Rice Claude | x]] [[start: A Claude | ~ | x]]")
        self.assertEqual(ask, ("Rice Claude", "x"))
        self.assertIsNone(start)

    def test_hint_reflects_master_window(self):
        for wins, expect in ([], "not open"), ([_win(sessions.MASTER_WINDOW, ["%1"], [])], "no empty pane"), \
                ([_win(sessions.MASTER_WINDOW, ["%1", "%2"], ["%2"])], "[[start:"):
            with patch.object(sessions, "windows", return_value={"windows": wins}):
                self.assertIn(expect, brain._start_hint())

    def test_master_session_phrase_never_uses_the_focused_pane(self):
        wins = [_win(sessions.MASTER_WINDOW, ["%1", "%2"], ["%2"])]
        with patch.object(sessions, "windows", return_value={"windows": wins}), \
             patch.object(dispatch, "active_pane", return_value="%9"):
            self.assertEqual(dispatch._session_target("start a claude session in the master pane", {})[0], "%2")
            self.assertEqual(dispatch._session_target("start a claude session in this pane", {})[0], "%9")

    def test_start_quotes_prompt_and_confines_directory(self):
        wins = [_win(sessions.MASTER_WINDOW, ["%1", "%2"], ["%2"])]
        with patch.object(sessions, "windows", return_value={"windows": wins}), \
             patch.object(dispatch, "load", return_value={}), \
             patch.object(dispatch, "register"), \
             patch.object(dispatch, "run_in_pane") as run:
            out = sessions.start_in_master("Tiling Claude", "/etc", "don't $(touch x)\n`y`")
        self.assertTrue(out["ok"])
        pane, cmd = run.call_args.args
        self.assertEqual(pane, "%2")
        self.assertTrue(out["cwd"].endswith("/programming"))
        import shlex
        self.assertEqual(shlex.split(cmd)[-1], "don't $(touch x) `y`")


class CopyTilesTests(unittest.TestCase):
    def test_phrases(self):
        for text, want in {
            "Hey, can you copy the tiling layout from the negative three layer? Can you copy it "
            "down to minus four and minus five?": ["-3", "-4", "-5"],
            "Copy the tiling from layer -3 to -4 and -5.": ["-3", "-4", "-5"],
            "copy the layout from minus three to minus four and five": ["-3", "-4", "-5"],
            "copy the tile grid from layer one to layers two, three": ["1", "2", "3"],
        }.items():
            got = intents.match(text)
            self.assertIsNotNone(got, text)
            self.assertEqual(got.argv, ["sf-copy-tiles", *want], text)

    def test_chat_is_left_alone(self):
        for text in ("copy the layout from the website", "I like the tiling on layer three",
                     "can you copy that to Krita Claude"):
            self.assertIsNone(intents.try_sf_copy_tiles(text), text)


if __name__ == "__main__":
    unittest.main()
