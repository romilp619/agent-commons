"""Example external adapter. Read a brief and print one line per pending action."""

import json
import sys

brief = json.load(sys.stdin)
if brief.get("schema") != "agent-commons/brief-v1":
    raise SystemExit("Unsupported context version")
for invitation in brief["inbox"]:
    print(f"Council #{invitation['id']} needs a {invitation['stage']} response.")
if brief["handovers"]:
    print(brief["handovers"][0]["next_step"])
elif brief["focus"]:
    print(brief["focus"]["title"])
else:
    print("Check the open tasks with commons task list.")
