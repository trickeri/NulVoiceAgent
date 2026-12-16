import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from nulvoiceagent import chattranslate as ct
from nulvoiceagent import intents


class PhraseTests(unittest.TestCase):
    def test_phrases(self):
        with patch.object(ct, "handle", return_value="ok"), \
             patch("nulvoiceagent.state.thinking"):
            for text in ("Translate stream chat.", "translate the stream chat", "Translate chat",
                         "Hey Hermes, can you translate my YouTube chat please?",
                         "translate the last chat message", "translate livestream chat"):
                got = intents.match(text)
                self.assertIsNotNone(got, text)
                self.assertEqual((got.say, got.argv), ("ok", []), text)

    def test_others_left_alone(self):
        with patch.object(ct, "handle", side_effect=AssertionError):
            for text in ("translate", "translate mandarin", "I want to translate stream chat later",
                         "translate this chat app into French", "stream chat is fun"):
                self.assertIsNone(intents.try_translate_chat(text), text)


class AutoPhraseTests(unittest.TestCase):
    def test_on_off(self):
        with patch.object(ct, "set_auto", side_effect=lambda on, platform="": (on, platform)), \
             patch.object(ct, "handle", side_effect=AssertionError):
            for text, want in {"Stream chat translate on.": True, "stream chat translate off": False,
                               "turn on stream chat translation": True, "turn chat auto translate off": False,
                               "Hey Hermes, can you stop translating my stream chat?": False}.items():
                self.assertEqual(intents.match(text).say, (want, ""), text)
            for text, want in {"YouTube chat translate off": (False, "youtube"),
                               "turn off you tube translate": (False, "youtube"),
                               "Twitch translate on": (True, "twitch")}.items():
                self.assertEqual(intents.match(text).say, want, text)

    def test_others_left_alone(self):
        with patch.object(ct, "set_auto", side_effect=AssertionError):
            for text in ("translate stream chat", "translation off", "turn on the stream chat",
                         "is the chat translation turned on", "translate chat on my phone"):
                self.assertIsNone(intents.try_translate_auto(text), text)


class BacklogTests(unittest.TestCase):
    def test_own_messages_bots_and_commands_are_skipped(self):
        def chat(login, text, platform="twitch", **who):
            return {"kind": "chat", "platform": platform, "ts": 1000,
                    "identity": {"login": login, "display": login, **who},
                    "segments": [{"type": "text", "text": text}]}
        events = [{"kind": "config", "channel": "trikeri_omni"},
                  chat("trikeri_omni", "mine"), chat("nightbot", "bot"), chat("a", "!cmd"),
                  chat("UC1", "mine too", "youtube", isMod=True, badges=[]),
                  chat("UC2", "real mod", "youtube", isMod=True, badges=[{"set": "moderator"}]),
                  chat("b", "hola")]

        ws = MagicMock()
        ws.__enter__.return_value = ws
        ws._recv_message.side_effect = [json.dumps(e) for e in events] + [TimeoutError()]
        with patch.object(ct.cdp, "_WS", return_value=ws):
            self.assertEqual([m["text"] for m in ct.recent_messages()], ["real mod", "hola"])


class HandleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = patch.object(ct, "STATE", Path(self.tmp.name) / "s.json")
        p.start()
        self.addCleanup(p.stop)
        self.msgs = [{"user": "bob", "text": "hi", "ts": time.time() - 9},
                     {"user": "@someviewer-p1t", "text": "中文可以吗", "ts": time.time() - 5}]

    def run_it(self, rows):
        with patch.object(ct, "recent_messages", return_value=self.msgs), \
             patch.object(ct, "_translate", return_value=rows) as tr:
            return ct.handle(), tr.call_count

    def test_reads_then_repeats_without_a_second_call(self):
        rows = [{"i": 1, "lang": "Chinese", "en": "Is Chinese okay?"}]
        want = "someviewer said in Chinese: Is Chinese okay?"
        self.assertEqual(self.run_it(rows), (want, 1))
        self.assertEqual(self.run_it(rows), (f"Nothing new. Last time, {want}", 0))

    def test_nothing_foreign(self):
        self.assertEqual(self.run_it([])[0], "No foreign messages in chat.")

    def test_blocklisted_translation_is_not_spoken(self):
        with patch.object(ct.viewertts, "_load_blocklist", return_value=["badword"]):
            self.assertEqual(self.run_it([{"i": 1, "lang": "Chinese", "en": "a BadWord"}])[0],
                             "No foreign messages in chat.")

    def test_failure_does_not_mark_messages_read(self):
        with patch.object(ct, "recent_messages", return_value=self.msgs), \
             patch.object(ct, "_translate", side_effect=ValueError):
            self.assertIn("couldn't", ct.handle())
        self.assertFalse(ct.STATE.exists())


if __name__ == "__main__":
    unittest.main()
