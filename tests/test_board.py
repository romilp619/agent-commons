import concurrent.futures
import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_commons.store import board, Conflict
from agent_commons.council import open_council, show, submit, decide


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        (self.root / "README.md").write_text("# Orbit\n## Delivery\n")
        self.git("add", "README.md")
        self.commit()
        self.b = self.enterContext(board(self.root, init=True))
        for name in ("red", "blue", "green"):
            self.b.register(
                name, "Developer", "Work on exports", ["csv"] if name != "green" else []
            )

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def commit(self):
        self.git(
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=demo@example.org",
            "commit",
            "-qm",
            "Snapshot",
            "--allow-empty",
        )


class TestBoard(Project):
    def test_persistent_ignore(self):
        self.assertEqual(self.git("status", "--porcelain"), "")
        with board(self.root, init=True) as second:
            self.assertEqual(second.agent("red")["skills"], ["csv"])
            with self.assertRaises(Conflict):
                second.register("red", "Other", "Owner", [])

    def test_memory_conflict(self):
        self.b.remember("export", "version one", "red", 0)
        self.b.remember("export", "version two", "blue", 1)
        with self.assertRaises(Conflict):
            self.b.remember("export", "lost update", "red", 1)
        self.assertEqual(self.b.notes("ONE"), [])
        self.assertEqual(len(self.b.history("export")), 2)

    def test_one_winner(self):
        self.b.add("CSV reader")

        def claim(name):
            with board(self.root) as db:
                try:
                    return db.claim(1, name)["owner"]
                except Conflict:
                    return None

        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            winners = list(filter(None, pool.map(claim, ["red", "blue", "green"])))
        self.assertEqual(winners, [self.b.task(1)["owner"]])

    def test_handover_is_atomic(self):
        self.b.add("CSV reader", assign="red", skill="csv")
        for sender, recipient in [
            ("blue", "red"),
            ("red", "red"),
            ("red", "missing"),
            ("red", "green"),
        ]:
            with self.assertRaises(Conflict):
                self.b.handover(1, sender, recipient, "Tests", "Read", "Risk")
        self.assertEqual(self.b.transfers(1), [])
        self.b.handover(1, "red", "blue", "Tests", "Read", "Risk")
        self.assertEqual(self.b.task(1)["owner"], "blue")
        self.assertEqual(self.b.transfers(1)[0]["sender"], "red")

    def test_invalid_assignment(self):
        with self.assertRaises(Conflict):
            self.b.add("CSV", assign="green", skill="csv")
        self.b.add("CSV", skill="csv")
        with self.assertRaises(Conflict):
            self.b.claim(1, "green")
        self.assertEqual(self.b.task(1)["state"], "open")

    def test_council(self):
        for names in [["red"], ["red", "red"], ["red", "ghost"]]:
            with self.assertRaises(Conflict):
                open_council(self.b, "Plan", names)
        open_council(self.b, "Plan", ["red", "blue"])
        for by in ("red", "green", "red"):
            if by == "red" and len(show(self.b, 1)["waiting_for"]) == 2:
                submit(self.b, 1, by, "review", proposal="Stream", risk="Truncation")
            else:
                with self.assertRaises(Conflict):
                    submit(self.b, 1, by, "review", proposal="Overwrite", risk="Wrong")
        self.assertNotIn("Stream", str(show(self.b, 1)))
        with self.assertRaises(Conflict):
            submit(self.b, 1, "blue", "refine", peer="red", improvement="Try")
        view = submit(self.b, 1, "blue", "review", proposal="Buffer", risk="RAM")
        self.assertEqual(len(view["reviews"]), 2)
        with self.assertRaises(Conflict):
            submit(self.b, 1, "blue", "refine", peer="blue", improvement="Try")
        submit(self.b, 1, "red", "refine", peer="blue", improvement="Cap memory")
        self.assertNotIn("Cap memory", str(show(self.b, 1)))
        with self.assertRaises(Conflict):
            decide(self.b, 1, "red", "Early")
        submit(self.b, 1, "blue", "refine", peer="red", improvement="Write to temp")
        self.assertEqual(decide(self.b, 1, "green", "Use both")["stage"], "closed")
        with self.assertRaises(Conflict):
            decide(self.b, 1, "green", "Again")
