"""Count only known team device errors inside the running disposable guest."""

import json
import re
from pathlib import Path


def counts(lines):
    result = {}
    for n in range(10, 61, 10):
        name = f"PortChannel{n}"
        rows = [x for x in lines if re.search("teamd_" + name + r"\[\d+\]", x)]
        result[name] = {
            msg: sum(msg in x for x in rows)
            for msg in (
                "teamd_init() failed",
                "Operation not supported",
                "Failed to create team device",
                "Failed to create team interface",
                "Failed to create team device with name",
            )
        }
    return result


if __name__ == "__main__":
    lines = Path("/var/log/syslog").read_text(errors="ignore").splitlines()
    print(
        json.dumps(
            {"team_module_listed": Path("/sys/module/team").exists(), "errors": counts(lines)},
            indent=2,
        )
    )
