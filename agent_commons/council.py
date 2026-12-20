"""Two independent rounds. Expose a round only after every seat has submitted."""

from .store import Conflict, key, text


def open_council(board, idea, reviewers):
    names = sorted(set(map(key, reviewers)))
    if len(names) < 2 or len(names) != len(reviewers):
        raise Conflict("Invite at least two distinct agents, each once.")
    with board.write():
        for name in names:
            board.agent(name)
        council = board.db.execute(
            "INSERT INTO councils(idea) VALUES(?)", (text(idea),)
        ).lastrowid
        board.db.executemany(
            "INSERT INTO seats(council,agent) VALUES(?,?)", [(council, n) for n in names]
        )
        return show(board, council)


def show(board, council):
    item = board.one("SELECT * FROM councils WHERE id=?", council)
    seats = board.rows("SELECT * FROM seats WHERE council=? ORDER BY agent", council)
    reviewers = [s["agent"] for s in seats]
    missing = [s["agent"] for s in seats if not s["proposal"]]
    result = {**item, "reviewers": reviewers}
    if missing:
        return {**result, "stage": "review", "waiting_for": missing}
    result["reviews"] = [{k: s[k] for k in ("agent", "proposal", "risk")} for s in seats]
    missing = [s["agent"] for s in seats if not s["improvement"]]
    if missing:
        return {**result, "stage": "refine", "waiting_for": missing}
    result["refinements"] = [
        {k: s[k] for k in ("agent", "builds_on", "improvement")} for s in seats
    ]
    return {**result, "stage": "closed" if item["decision"] else "decide"}


def submit(board, council, by, stage, *, proposal=None, risk=None, peer=None, improvement=None):
    with board.write():
        view = show(board, council)
        if view["stage"] != stage or by not in view.get("waiting_for", []):
            raise Conflict("Check the council stage, invitation and previous submissions.")
        if stage == "review":
            board.db.execute(
                "UPDATE seats SET proposal=?, risk=? WHERE council=? AND agent=?",
                (text(proposal), text(risk), council, by),
            )
        elif stage == "refine":
            if peer == by or peer not in view["reviewers"]:
                raise Conflict("Build on another invited agent's proposal.")
            board.db.execute(
                "UPDATE seats SET builds_on=?, improvement=? WHERE council=? AND agent=?",
                (peer, text(improvement), council, by),
            )
        return show(board, council)


def decide(board, council, by, decision):
    with board.write():
        board.agent(by)
        if show(board, council)["stage"] != "decide":
            raise Conflict("A decision requires both completed rounds and an open council.")
        board.db.execute(
            "UPDATE councils SET chair=?, decision=? WHERE id=?", (by, text(decision), council)
        )
        return show(board, council)


def queue(board, who=None):
    """List pending actions without revealing any submitted text."""
    items = []
    for row in board.rows("SELECT id FROM councils WHERE decision IS NULL ORDER BY id"):
        view = show(board, row["id"])
        waiting = view.get("waiting_for", [])
        if who is None or who in waiting:
            items.append(
                {
                    "id": view["id"],
                    "idea": view["idea"],
                    "stage": view["stage"],
                    "waiting_for": waiting,
                }
            )
    return items
