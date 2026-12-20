"""Small executable example with a temporary Git repository and scripted reviewers."""

import sys
import tempfile
from pathlib import Path

from . import council, gates
from .context import snapshot
from .store import Conflict, board, git


def demo():
    with tempfile.TemporaryDirectory(prefix="commons-") as directory:
        root = Path(directory)
        git(root, "init", "-q")
        (root / "README.md").write_text("# A tiny calendar\n", encoding="utf-8")
        git(root, "add", "README.md")
        git(
            root,
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=demo@example.org",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "Start example",
        )
        with board(root, init=True) as db:
            db.register("mira", "Builder", "Export calendar data", ["csv"])
            db.register("leo", "Reviewer", "Check calendar compatibility", ["csv"])
            db.add("Export a calendar as CSV", skill="csv")
            db.claim(1, "mira")
            try:
                db.claim(1, "leo")
            except Conflict:
                collision = "Second claim rejected"
            else:
                raise RuntimeError("Two owners accepted")
            db.remember("csv", "Dates are ISO 8601.", "mira")
            council.open_council(db, "How should we handle a failed export?", ["mira", "leo"])
            council.submit(
                db, 1, "mira", "review", proposal="Stream rows.", risk="Partial file."
            )
            council.submit(db, 1, "leo", "review", proposal="Stage output.", risk="Disk space.")
            council.submit(
                db, 1, "mira", "refine", peer="leo", improvement="Use a sibling temporary file."
            )
            council.submit(
                db, 1, "leo", "refine", peer="mira", improvement="Stream into staging."
            )
            decision = council.decide(
                db, 1, "mira", "Stream into a temporary file, then rename."
            )
            db.handover(
                1,
                "mira",
                "leo",
                "Date format recorded.",
                "Check the date example.",
                "Locale drift.",
            )
            brief = snapshot(db, "leo")
            # Exercise the actual check runner. No connection to a model or API.
            failed = gates.run(
                db, 1, "test", "leo", [sys.executable, "-c", "raise SystemExit(1)"]
            )
            try:
                gates.finish(db, 1, "leo")
            except Conflict:
                refusal = "Completion blocked"
            else:
                raise RuntimeError("Failed check did not block completion")
            command = "from datetime import date; print(date.fromisoformat('2026-03-01'))"
            passed = gates.run(db, 1, "test", "leo", [sys.executable, "-c", command])
            result = gates.finish(db, 1, "leo")
            return {
                "example": "Scripted agents · disposable Git project",
                "claim": collision,
                "council": decision["decision"],
                "handover": "mira → leo",
                "memory": brief["memory"][0]["value"],
                "first_check": failed["result"] + " · " + refusal,
                "retry": passed["result"],
                "task": result["state"],
            }
