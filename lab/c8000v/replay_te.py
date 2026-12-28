"""Validate the fixed serial probe indices and recover only allowlisted config lines."""

import hashlib
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = "81c95069aefce7e2aac1fb91094ddb35af5c23c1dfeab5a0788db50f7e729699"


def replay(text):
    spec = (ROOT / "te.psv").read_bytes()
    if hashlib.sha256(spec).hexdigest() != PLAN:
        raise ValueError("Unexpected TE input")
    counts = Counter()
    expected = {}
    observed = {}
    for source, result in zip(spec.decode("ascii").splitlines(), text.splitlines(), strict=True):
        key, scope, command = source.split("|")
        actual, status, present = result.split("|")
        if (
            actual != key
            or status not in {"accepted", "rejected", "error"}
            or present not in {"0", "1"}
            or (status != "accepted" and present == "1")
        ):
            raise ValueError("Unexpected result for TE case")
        counts["matched" if present == "1" else "missing" if status == "accepted" else status] += 1
        expected.setdefault(scope, []).append(command)
        if present == "1":
            observed.setdefault(scope, []).append(command)

    def render(groups):
        lines = []
        for scope, commands in groups.items():
            if scope:
                lines.append(scope)
            lines.extend((" " if scope else "") + line for line in commands)
        return "".join(line + "\n" for line in lines)

    return dict(counts), render(expected), render(observed)


if __name__ == "__main__":
    print("TE serial projection", replay(Path(sys.argv[1]).read_text("ascii"))[0])
