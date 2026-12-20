"""One blind review and one refinement round with two independent CLI agents.

Run with an installed Agent Commons or from the checkout. The sample agents
use fixed policies, require no model and work in a disposable repository.
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def review(project, agent):
    # Each agent reads only the visible idea and the current *completed* round.
    state = call(project, "council", "show", "1")
    if state["stage"] == "review":
        if "reviews" in state:
            raise RuntimeError("Premature reveal")
        if agent == "privacy":
            proposal, risk = (
                "Export only selected columns.",
                "Free text may contain personal data.",
            )
        else:
            proposal, risk = "Stream rows in batches.", "A crash can leave a partial file."
        return call(
            project,
            "council",
            "review",
            "1",
            "--by",
            agent,
            "--proposal",
            proposal,
            "--risk",
            risk,
        )
    peer = next(item for item in state["reviews"] if item["agent"] != agent)
    mitigation = {
        "privacy": "Preview the first row and confirm the field list.",
        "reliability": "Write to a private temporary file before renaming.",
    }[peer["agent"]]
    return call(
        project,
        "council",
        "refine",
        "1",
        "--by",
        agent,
        "--peer",
        peer["agent"],
        "--change",
        peer["proposal"] + " " + mitigation,
    )


def call(project, *args):
    command = [
        sys.executable,
        "-m",
        "agent_commons",
        "--project",
        str(project),
        "--json",
        *args,
    ]
    return json.loads(subprocess.check_output(command))


def main():
    with tempfile.TemporaryDirectory() as temp:
        project = Path(temp)
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        call(project, "init")
        agents = ["privacy", "reliability"]
        for agent in agents:
            call(project, "agent", "add", agent, "--role", "Reviewer", "--owns", agent)
        call(
            project,
            "council",
            "open",
            "How should CSV export work?",
            "--reviewer",
            agents[0],
            "--reviewer",
            agents[1],
        )
        with ThreadPoolExecutor(2) as pool:
            for stage in ("review", "refine"):
                jobs = [pool.submit(review, project, agent) for agent in agents]
                for job in jobs:
                    job.result()
                print(f"{stage} round complete")
        decision = call(
            project,
            "council",
            "decide",
            "1",
            "Preview columns, then stream and rename.",
            "--by",
            "privacy",
        )
        print(json.dumps(decision, indent=2))


if __name__ == "__main__":
    main()
