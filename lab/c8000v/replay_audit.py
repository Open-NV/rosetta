"""Decode the second isolated AAA capture and the SNMP view controls."""

import hashlib
import re
import sys
from pathlib import Path

PLAN = Path(__file__).with_name("audit.cfg")
EXPECTED = "b604b0cfc70e263cf307c792cb72c2cdf21005a43ea03830dcc17bd4d862069d"


def commands():
    raw = PLAN.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Changed audit plan")
    return raw.decode("ascii").splitlines()


def _allowed():
    result = {"aaa new-model"}
    for cmd in commands()[1:]:
        fields = cmd.split()
        if fields[0] == "aaa":
            key = (
                cmd.split(" LAB-", 1)[0]
                + " "
                + next(word for word in fields if word.startswith("LAB-"))
            )
            result.add(key + " none")
            for mode in ("start-stop", "stop-only"):
                for option in ("", " broadcast"):
                    for groups in (
                        "radius",
                        "tacacs+",
                        "radius group tacacs+",
                        "tacacs+ group radius",
                    ):
                        result.add(f"{key} {mode}{option} group {groups}")
        else:
            for subtree in (
                "system",
                "system.2",
                "system.5",
                "sysName",
                "sysObjectID",
                "ifEntry.*.1",
                "1.3.6.1.2.1.1",
                "1.3.6.1.2.1.1.2",
                "1.3.6.1.2.1.1.5",
                "1.3.6.1.2.1.2.2.1.*.1",
            ):
                for prefix in ("", ".") if subtree.startswith("1.") else ("",):
                    for action in ("included", "excluded"):
                        result.add(f"snmp-server view {fields[2]} {prefix}{subtree} {action}")
    return result


def decode(text):
    if not text.isascii() or len(text) > 8192 or not text.endswith("\n"):
        raise ValueError("Invalid audit projection")
    lines = text.splitlines()
    if not lines or lines.pop(0) != "ROSETTA-C8000V audit v1":
        raise ValueError("Invalid audit header")
    result = {"steps": []}
    for index, command in enumerate(commands(), 1):
        match = re.fullmatch(
            rf"{index}\|(prompt|diagnostic|rejected)", lines.pop(0) if lines else ""
        )
        if not match or (index == 1 and match[1] != "prompt"):
            raise ValueError("Invalid audit command status")
        result["steps"].append({"input": command, "status": match[1]})
    allowed = _allowed()
    for phase in ("first", "second"):
        selected = []
        while (
            lines
            and lines[0].startswith(phase + "|")
            and not lines[0].startswith(phase + "|unclassified|")
        ):
            line = lines.pop(0).split("|", 1)[1]
            if line not in allowed or line in selected:
                raise ValueError("Unexpected or duplicate audit readback")
            selected.append(line)
        count = re.fullmatch(
            rf"{phase}\|unclassified\|([0-9]{{1,2}})", lines.pop(0) if lines else ""
        )
        if (
            not count
            or not selected
            or selected[0] != "aaa new-model"
            or selected[1:] != sorted(selected[1:])
        ):
            raise ValueError("Incomplete or unordered audit readback")
        result[phase] = {"selected": selected, "unclassified": int(count[1])}
    if lines:
        raise ValueError("Unexpected audit trailer")
    return result


def main():
    data = decode(Path(sys.argv[1]).read_text(encoding="ascii"))
    expected = set(commands())
    for key in ("first", "second"):
        print(key, "exact", len(expected.intersection(data[key]["selected"])), "of", len(expected))
    return (
        0
        if all(
            not data[k]["unclassified"] and set(data[k]["selected"]) == expected
            for k in ("first", "second")
        )
        and all(r["status"] == "prompt" for r in data["steps"])
        else 3
    )


if __name__ == "__main__":
    raise SystemExit(main())
