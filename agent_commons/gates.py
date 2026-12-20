"""Run only explicit argv from the operator. Never execute commands from board data."""

import subprocess

from .store import Conflict, git


def clean_revision(board):
    revision = git(board.root, "rev-parse", "--verify", "HEAD")
    if git(
        board.root,
        "status",
        "--porcelain=v1",
        "--untracked-files=normal",
        "--ignore-submodules=none",
    ):
        raise Conflict("Checks require a clean Git tree. Commit or set aside changes first.")
    return revision


def run(board, task, name, by, argv, timeout=120):
    if not argv or not 1 <= timeout <= 3600:
        raise Conflict("Supply a command after -- and a timeout of 1–3600 seconds.")
    with board.write():
        item = board.owned(task, by)
        if name not in item["gates"]:
            raise Conflict("Check name is not required for this task.")
        revision = clean_revision(board)
        # A newer attempt immediately supersedes an old pass, even if interrupted.
        check = board.db.execute(
            """INSERT INTO checks(task,cycle,name,actor,revision,result)
            VALUES(?,?,?,?,?,'running')""",
            (task, item["cycle"], name, by, revision),
        ).lastrowid

    # Release the write lock while the process runs. Never persist output or arguments.
    try:
        process = subprocess.run(
            argv,
            check=False,
            cwd=board.root,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        result = "passed" if process.returncode == 0 else f"exit {process.returncode}"
    except subprocess.TimeoutExpired:
        result = "timeout"
    except (OSError, ValueError):
        result = "launch error"

    with board.write():
        try:
            if clean_revision(board) != revision:
                result = "revision changed"
        except Conflict:
            result = "tree changed"
        if (
            board.task(task)["cycle"] != item["cycle"]
            or board.one(
                "SELECT max(id) AS latest FROM checks WHERE task=? AND name=?", task, name
            )["latest"]
            != check
        ):
            result = "superseded"
        board.db.execute("UPDATE checks SET result=? WHERE id=?", (result, check))
        return board.one("SELECT * FROM checks WHERE id=?", check)


def latest(board, item):
    return board.rows(
        """SELECT * FROM checks WHERE id IN
        (SELECT max(id) FROM checks WHERE task=? AND cycle=? GROUP BY name) ORDER BY name""",
        item["id"],
        item["cycle"],
    )


def verify(board, task):
    item = board.task(task)
    revision = clean_revision(board)
    passed = {
        row["name"]
        for row in latest(board, item)
        if row["revision"] == revision and row["result"] == "passed"
    }
    missing = sorted(set(item["gates"]) - passed)
    if missing:
        raise Conflict("Missing or stale checks at this commit: " + ", ".join(missing))
    return {"task": task, "revision": revision, "passed": sorted(passed)}


def finish(board, task, by):
    with board.write():
        board.owned(task, by)
        receipt = verify(board, task)
        board.db.execute(
            "UPDATE tasks SET completed_at=? WHERE id=?", (receipt["revision"], task)
        )
        return board.task(task)
