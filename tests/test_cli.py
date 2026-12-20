import json
import subprocess
import sys
import tempfile
from pathlib import Path

from agent_commons.store import Conflict, board

from .test_board import Project


class TestCLI(Project):
    def call(self, *args, code=0):
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "agent_commons",
                "--project",
                str(self.root),
                "--json",
                *args,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, code, proc.stderr)
        return json.loads(proc.stderr if code == 2 else proc.stdout)

    def test_end_to_end(self):
        new = self.call("task", "add", "CSV export", "--gate", "smoke", "--skill", "csv")
        self.assertEqual(new["state"], "open")
        self.call("task", "claim", "1", "--by", "red")
        self.call("task", "claim", "1", "--by", "blue", code=2)
        self.call(
            "handover",
            "1",
            "--by",
            "red",
            "--to",
            "blue",
            "--summary",
            "Done",
            "--next",
            "Check",
            "--risk",
            "Encoding",
        )
        self.assertEqual(self.call("context", "blue")["handovers"][0]["risk"], "Encoding")
        self.call(
            "gate",
            "run",
            "1",
            "smoke",
            "--by",
            "blue",
            "--",
            sys.executable,
            "-c",
            "raise SystemExit(3)",
            code=1,
        )
        self.call("task", "done", "1", "--by", "blue", code=2)
        self.call("gate", "run", "1", "smoke", "--by", "blue", "--", sys.executable, "-V")
        self.assertEqual(self.call("gate", "verify", "1")["passed"], ["smoke"])
        self.assertEqual(
            self.call("task", "done", "1", "--by", "blue")["completed_at"],
            self.git("rev-parse", "HEAD"),
        )
        self.commit()
        self.call("gate", "verify", "1", code=2)

    def test_council_inbox(self):
        self.call("council", "open", "A question", "--reviewer", "red", "--reviewer", "blue")
        self.call(
            "council",
            "review",
            "1",
            "--by",
            "red",
            "--proposal",
            "private draft",
            "--risk",
            "Loss",
        )
        self.assertEqual(self.call("council", "list")[0]["waiting_for"], ["blue"])
        self.assertFalse(self.call("context", "red")["inbox"])
        for name in ("json", "claude", "github", "notion", "codex", "markdown"):
            self.assertNotIn(
                "private draft", str(self.call("context", "blue", "--format", name))
            )

    def test_demo_has_no_side_effects(self):
        self.assertEqual(self.call("demo")["task"], "done")
        self.assertEqual(self.b.tasks(), [])

    def test_error(self):
        self.assertIn(
            "error",
            self.call("agent", "add", "bad id", "--role", "QA", "--owns", "tests", code=2),
        )
        self.assertIn("error", self.call("task", "show", "2", code=2))

    def test_symlink_or_tracked_state_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            subprocess.run(["git", "init", "-q", directory], check=True)
            try:
                (p / ".agent-commons").symlink_to(self.root, target_is_directory=True)
            except OSError:
                self.skipTest("Symlinks not supported")
            with self.assertRaises(Conflict), board(p, init=True):
                pass
        self.git("add", "-f", ".agent-commons/.gitignore")
        with self.assertRaises(Conflict), board(self.root):
            pass

    def test_schema_refused(self):
        self.b.db.execute("PRAGMA user_version=9")
        with self.assertRaises(Conflict), board(self.root):
            pass

    def test_non_interpolated(self):
        value = "do not run $(anything) ' ; SELECT 1"
        self.call("memory", "put", "note", value, "--by", "blue")
        self.assertEqual(self.call("memory", "list")[0]["value"], value)

    def test_explicit_argv_and_no_persisted_arguments(self):
        self.b.add("Inspect argv", assign="red")
        sentinel = "literal argument with spaces and $variables"
        result = self.call(
            "gate",
            "run",
            "1",
            "test",
            "--by",
            "red",
            "--",
            sys.executable,
            "-c",
            "import sys; sys.exit(0 if sys.argv[1].startswith('literal argument') else 8)",
            sentinel,
        )
        self.assertEqual(result["result"], "passed")
        self.assertNotIn(sentinel, str(self.call("task", "show", "1")))
        self.assertNotIn(
            sentinel.encode(), (self.root / ".agent-commons/board.sqlite3").read_bytes()
        )

    def test_round_trip_handover_still_requires_new_receipts(self):
        self.b.add("Round trip", assign="red")
        self.call("gate", "run", "1", "test", "--by", "red", "--", sys.executable, "-V")
        for sender, recipient in (("red", "blue"), ("blue", "red")):
            self.b.handover(1, sender, recipient, "Done", "Check", "Encoding")
        self.call("gate", "verify", "1", code=2)
        self.call("task", "done", "1", "--by", "red", code=2)
        self.assertEqual(len(self.b.transfers(1)), 2)
