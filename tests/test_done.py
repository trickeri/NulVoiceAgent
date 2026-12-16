import json
import os
import tempfile
import unittest
from unittest.mock import patch

from nulvoiceagent import done


def user(kind=None, source=None, **extra):
    row = {"type": "user", "message": {"content": "x"}, **extra}
    if kind:
        row["origin"] = {"kind": kind}
    if source:
        row["promptSource"] = source
    return row


def queued(kind):
    return {"type": "attachment", "attachment": {"type": "queued_command", "origin": {"kind": kind}}}


REPLY = {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}
HUMAN, TASK, PEER = user("human", "typed"), user("task-notification", "system"), user("peer", "system", isMeta=True)


class BackgroundWakeTests(unittest.TestCase):
    def woken(self, *rows):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write("\n".join(json.dumps(r) for r in rows) + "\n{partial")
        self.addCleanup(os.unlink, f.name)
        return done._woken_by_background(f.name)

    def test_background_wakeups_are_silent(self):
        for opener in (TASK, PEER, user(None, "system", isMeta=True)):
            self.assertTrue(self.woken(HUMAN, REPLY, opener, REPLY))

    def test_his_own_turns_are_announced(self):
        self.assertFalse(self.woken(TASK, REPLY, HUMAN, REPLY))
        self.assertFalse(self.woken(TASK, REPLY, HUMAN, user(isMeta=True), REPLY))       # skill body
        self.assertFalse(self.woken(HUMAN, queued("task-notification"), REPLY))          # news mid-turn
        self.assertFalse(self.woken(TASK, REPLY, queued("human"), REPLY))                # he typed mid-turn

    def test_unknown_transcripts_are_announced(self):
        self.assertFalse(self.woken(user(), REPLY))
        self.assertFalse(done._woken_by_background(None))
        self.assertFalse(done._woken_by_background("/nonexistent"))

    def test_codex_exec_is_headless_but_interactive_codex_is_not(self):
        for source, headless in [("exec", True), ({"subagent": "review"}, True), ("cli", False), ("vscode", False)]:
            with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
                f.write(json.dumps({"type": "session_meta", "payload": {"source": source}}) + "\n")
                f.flush()
                self.assertEqual(done._is_headless_run({"transcript_path": f.name}), headless)

    def test_background_wakeup_never_forks(self):
        with patch.object(done, "_woken_by_background", return_value=True), \
             patch.object(done, "_is_headless_run", return_value=False), \
             patch.object(done, "_log"), patch.object(done.os, "fork") as fork:
            done.run_detached({"hook_event_name": "Stop", "transcript_path": "x"})
        fork.assert_not_called()


if __name__ == "__main__":
    unittest.main()
