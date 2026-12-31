"""Focused offline comparisons for SONiC's saved FRR RIP observation."""

from opennv_rosetta.sonic_rip_check import check_sonic_frr_rip

EXPECTED = """ip prefix-list LAB-IN seq 10 permit 192.0.2.0/24
ip prefix-list LAB-IN seq 20 deny 198.51.100.0/24
router rip
 version 2
 network Ethernet0
 network Ethernet4
 passive-interface Ethernet4
 timers basic 30 180 120
 distribute-list prefix LAB-IN in Ethernet0
"""

DAEMONS = "zebra mgmtd ripd\n"


def compare(*, expected=EXPECTED, startup=EXPECTED, running=EXPECTED, daemons=DAEMONS):
    return check_sonic_frr_rip(expected, startup=startup, running=running, daemons=daemons)


def test_settings_order_does_not_change_observation_result():
    reordered = """ip prefix-list LAB-IN seq 20 deny 198.51.100.0/24
ip prefix-list LAB-IN seq 10 permit 192.0.2.0/24
router rip
 timers basic 30 180 120
 passive-interface Ethernet4
 network Ethernet4
 network Ethernet0
 distribute-list prefix LAB-IN in Ethernet0
 version 2
"""

    result = compare(startup=reordered, running=reordered)

    assert result["startup"] == "matched"
    assert result["running"] == "matched"
    assert result["passed_observation_checks"] is True
    assert result["issues"] == []
    assert result["required_daemons"] == ["mgmtd", "ripd", "zebra"]


def test_daemon_errors_do_not_count_daemon_names_as_responses():
    for response in (
        "% ripd is not responding; zebra mgmtd\n",
        "process list: zebra mgmtd ripd\n",
        "zebra mgmtd ripd unknown\n",
    ):
        result = compare(daemons=response)
        assert result["responding_daemons"] is None
        assert "daemon-list-unavailable" in result["issues"]
        assert result["passed_observation_checks"] is False


def test_each_policy_detail_is_compared():
    changed = (
        (
            "binding",
            EXPECTED.replace("prefix LAB-IN in", "prefix LAB-IN out"),
            "running-bindings-different",
        ),
        ("timer", EXPECTED.replace("30 180 120", "31 180 120"), "running-timers-different"),
        (
            "prefix rule",
            EXPECTED.replace("permit 192.0.2.0/24", "deny 192.0.2.0/24"),
            "running-prefix-rules-different",
        ),
    )

    for _, running, issue in changed:
        result = compare(running=running)
        assert result["startup"] == "matched"
        assert result["running"] == "different"
        assert issue in result["issues"]
        assert result["passed_observation_checks"] is False
