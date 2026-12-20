import json
import sys

from agent_commons import gates
from agent_commons.adapters import ADAPTERS
from agent_commons.context import snapshot
from agent_commons.store import Conflict

from .test_board import Project


class TestChecks(Project):
    def setUp(self):
        super().setUp()
        self.b.add("CSV reader", assign="red", skill="csv")

    def check(self, code="pass"):
        return gates.run(self.b, 1, "test", "red", [sys.executable, "-c", code])

    def test_pass_then_failure(self):
        self.assertEqual(self.check()["result"], "passed")
        self.assertEqual(self.check("raise SystemExit(4)")["result"], "exit 4")
        with self.assertRaises(Conflict):
            gates.finish(self.b, 1, "red")
        self.check()
        self.assertEqual(gates.finish(self.b, 1, "red")["state"], "done")
        with self.assertRaises(Conflict):
            self.check()

    def test_clean_commit(self):
        self.check()
        self.commit()
        with self.assertRaises(Conflict):
            gates.finish(self.b, 1, "red")
        self.assertEqual(self.check("open('temporary','w').close()")["result"], "tree changed")
        with self.assertRaises(Conflict):
            self.check()
        (self.root / "temporary").unlink()
        with self.assertRaises(Conflict):
            gates.finish(self.b, 1, "red")

    def test_handover_invalidates(self):
        self.check()
        self.b.handover(1, "red", "blue", "Done", "Test", "Regression")
        with self.assertRaises(Conflict):
            gates.finish(self.b, 1, "blue")
        with self.assertRaises(Conflict):
            gates.finish(self.b, 1, "red")

    def test_handover_during_command(self):
        # A real child process opens a separate connection while the check is running.
        code = """import sqlite3
c=sqlite3.connect('.agent-commons/board.sqlite3',timeout=1)
c.execute("UPDATE tasks SET cycle=cycle+1,owner='blue'")
c.commit()
"""
        self.assertEqual(self.check(code)["result"], "superseded")
        self.assertEqual(self.b.task(1)["owner"], "blue")

    def test_missing_check(self):
        self.b.add("Pack", gates=["lint", "test"], assign="red")
        with self.assertRaises(Conflict):
            gates.run(self.b, 2, "invented", "red", ["unused"])
        gates.run(self.b, 2, "lint", "red", [sys.executable, "-V"])
        with self.assertRaisesRegex(Conflict, "test"):
            gates.finish(self.b, 2, "red")
        self.assertEqual(
            gates.run(self.b, 2, "test", "red", ["invalid-command-for-test"])["result"],
            "launch error",
        )
        self.assertEqual(
            gates.run(
                self.b, 2, "test", "red", [sys.executable, "-c", "import time;time.sleep(3)"], 1
            )["result"],
            "timeout",
        )

    def test_context_and_adapters(self):
        self.b.remember("csv", "Use RFC 4180", "blue")
        self.b.remember("other", "Newer but irrelevant", "blue")
        (self.root / ".env").write_text("private sentinel")
        self.b.handover(1, "red", "blue", "Read sample", "Run checks", "Quoting")
        data = snapshot(self.b, "blue")
        self.assertEqual(data["memory"][0]["name"], "csv")
        self.assertEqual(data["repository"]["landmarks"], ["README.md"])
        for render in ADAPTERS.values():
            result = json.dumps(render(data))
            self.assertIn("Read sample", result)
            self.assertNotIn("private sentinel", result)
        self.assertEqual(set(ADAPTERS["github"](data)), {"title", "body"})
        self.assertEqual(ADAPTERS["notion"](data)["children"][0]["type"], "paragraph")
