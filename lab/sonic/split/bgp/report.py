"""Offline acceptance checks for a complete split-mode BGP trial."""

from hashlib import sha256

from lab.sonic.rip.probe import IMAGE, PIN
from opennv_rosetta import sonic_frr_bgp as bgp

from .run import BASE, FILES


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def check_readback(lines, *, link_state=True):
    """Compare selected FRR settings, allowing FRR to sort peers by address."""
    actual = bgp.parse("\n".join(lines))[bgp.ROOT]
    expected = bgp.parse((BASE / "flowspec.cfg").read_text("ascii"))[bgp.ROOT]
    if link_state:
        link = bgp.parse((BASE / "link-state.cfg").read_text("ascii"))[bgp.ROOT]
        for key in ("neighbor", "afi-safi"):
            expected[key].extend(link.pop(key))
        _require(link.items() <= expected.items(), "conflicting router defaults")
    for data in (actual, expected):
        data["neighbor"].sort(key=lambda peer: peer["address"])
    _require(actual == expected, "active BGP settings differ from loaded files")


def _package(result):
    _require(result["package"] == "10.7.1-sonic-0", "unexpected routing package")
    _require(result["disable_rpki_build_flag"] is True, "RPKI build changed")
    _require(result["rpki_module_present"] is False, "RPKI module changed")
    for name in ("fabric", "flowspec", "link-state"):
        row = result["syntax"][name]
        _require(row["exit"] == 0 and row["unknown"] is False, f"{name} syntax failed")
    for name, numbers in (("rpki", [2, 3]), ("bad-family", [2])):
        row = result["syntax"][name]
        _require(
            row["exit"] == 2
            and row["unknown"] is True
            and row["diagnostic"] is True
            and row["line_numbers"] == numbers,
            f"{name} negative control failed",
        )
    for key in ("load", "link_load"):
        row = result[key]
        _require(row["exit"] == 0 and row["unknown"] is False, f"{key} failed")


def _flowspec(states):
    expected = {
        "before": (False, False),
        "announce": (True, True),
        "withdraw-4": (False, True),
        "withdraw-6": (False, False),
    }
    _require(set(states) == set(expected), "FlowSpec phases mismatch")
    for stage, family_values in expected.items():
        _require(set(states[stage]) == {"4", "6"}, f"{stage} families mismatch")
        for family, present in zip(("4", "6"), family_values):
            row = states[stage][family]
            _require(row["established"] is True, f"{stage} IPv{family} session down")
            for marker in ("destination", "tcp", "port_443"):
                _require(row[marker] is present, f"{stage} IPv{family} {marker} mismatch")
            _require(
                row["lines"] > 0 if present else row["lines"] == 0,
                f"{stage} IPv{family} active count mismatch",
            )


def _topology(stages):
    _require(set(stages) == {"baseline", "export", "remove"}, "topology phases mismatch")
    for name, action in (("baseline", None), ("export", "add"), ("remove", "remove")):
        stage = stages[name]
        enabled = name == "export"
        _require(stage["configured"] is enabled, "unexpected fabric setting")
        expected = []
        if action:
            apply = stage["apply"]
            _require(apply["exit"] == 0 and apply["unknown"] is False, "fabric command failed")
            expected = [[action, kind, 7, 100] for kind in (1, 2, 2, 2)]
        received = stage["received"]
        _require(received["stage"] == name, "wrong peer phase")
        _require(received["active"] == (4 if enabled else 0), "wrong active topology count")
        _require(sorted(received["events"]) == expected, "topology events mismatch")


def check(report):
    """Require the pinned files, selected settings, peer updates and withdrawals."""
    try:
        _require(report["image_config_id"] == IMAGE, "image mismatch")
        _require(report["build"] == PIN["build_label"], "build mismatch")
        _require(report["source_revision"] == PIN["source_revision"], "revision mismatch")
        _require(report["inputs"] == FILES, "input hashes mismatch")
        for name, digest in FILES.items():
            raw = (BASE / f"{name}.cfg").read_bytes()
            _require(sha256(raw).hexdigest() == digest, f"{name} fixture changed")
        result = report["result"]
        _require(result["phase"] == "complete" and "error" not in result, "trial incomplete")
        _package(result)
        check_readback(result["active"])
        _require(result["peer"]["negotiated"] == [4, 6], "FlowSpec families not negotiated")
        _require(
            result["peer"]["link_state"] == "negotiated" and result["ls_established"] is True,
            "link-state session down",
        )
        _flowspec(result["states"])
        _topology(result["topology"])
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("malformed trial report") from exc
