"""Each isolated worker uses a single region, including its detail threads."""

import os

STATE = os.environ.get("JOBHUNT_STATE", "washington")
if STATE not in ("washington", "california"):
    raise ValueError(f"Unsupported search state: {STATE}")
CALIFORNIA = STATE == "california"
LABEL = STATE.title()
CODE = "CA" if CALIFORNIA else "WA"
