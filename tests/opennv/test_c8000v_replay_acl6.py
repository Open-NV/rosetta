"""Validate ordering, interface placement, traffic controls and readback independently."""

import pytest

from lab.c8000v import replay_acl6 as replay


def projection():
    rows = ["read|before|full|ok"]
    for phase in replay.PHASES:
        for line in replay.PLAN.read_text().splitlines():
            step, key, _, _ = line.split("|")
            if step == phase:
                rows.append("cmd|" + key + "|accepted")
        for view in replay.VIEWS:
            rows.append(f"read|{phase}|{view}|ok")
            if view == "full" and phase == "inbound":
                rows.append("bind|1| ipv6 traffic-filter LAB6 in")
            if view == "full" and phase == "outbound":
                rows.append("bind|2| ipv6 traffic-filter LAB6 out")
            if view == "display":
                rows.extend(
                    [
                        "head|IPv6 access list LAB6",
                        "ace|    deny udp any host 2001:DB8::80 range 5000 5100 sequence 10",
                        "ace|    permit ipv6 any any sequence 30",
                    ]
                )
            else:
                rows.extend(
                    [
                        "head|ipv6 access-list LAB6",
                        "ace| sequence 10 deny udp any host 2001:DB8::80 range 5000 5100",
                        "ace| sequence 30 permit ipv6 any any",
                    ]
                )
        counts = "3|0|0|0|3" if phase in {"inbound", "outbound"} else "3|3|3|3|3"
        rows.append(f"traffic|{phase}|1|{counts}|0")
    return "\n".join(rows) + "\n"


def test_cross_check_all_views_and_wire_results():
    data = replay.decode(projection().encode())
    assert data["matched"]
    assert data["stages"]["inbound"]["traffic"]["received"] == {
        "4999": 3,
        "5000": 0,
        "5050": 0,
        "5100": 0,
        "5101": 3,
    }


@pytest.mark.parametrize(
    ("old", "new", "failed"),
    [
        ("cmd|deny|accepted", "cmd|deny|rejected", "commands_accepted"),
        ("bind|1|", "bind|2|", "full_matched"),
        ("ipv6 traffic-filter LAB6 in", "ipv6 traffic-filter LAB6 out", "full_matched"),
        ("ace| sequence 30 permit", "ace| permit", "full_matched"),
        ("read|inbound|section|ok", "read|inbound|section|unknown", "section_matched"),
        (
            "ace|    permit ipv6 any any sequence 30",
            "ace|    permit ipv6 any any",
            "display_matched",
        ),
        ("traffic|inbound|1|3|0|0|0|3|0", "traffic|inbound|incomplete", "traffic_matched"),
        ("traffic|unbound|1|3|3|3|3|3|0", "traffic|unbound|1|3|3|2|3|3|0", "traffic_matched"),
        ("traffic|inbound|1|3|0|0|0|3|0", "traffic|inbound|1|3|1|0|0|3|0", "traffic_matched"),
        ("traffic|outbound|1|3|0|0|0|3|0", "traffic|outbound|1|3|0|0|2|3|0", "traffic_matched"),
        ("traffic|outbound|1|3|0|0|0|3|0", "traffic|outbound|1|0|0|0|0|0|0", "traffic_matched"),
        ("traffic|restored|1|3|3|3|3|3|0", "traffic|restored|0|3|3|3|3|3|0", "traffic_matched"),
        ("traffic|restored|1|3|3|3|3|3|0", "traffic|restored|1|3|3|3|3|3|1", "traffic_matched"),
    ],
)
def test_compared_without_suppressing_other_observations(old, new, failed):
    data = replay.decode(projection().replace(old, new, 1).encode())
    assert not data["matched"] and not data[failed]
    assert all(value for key, value in data.items() if key not in {"matched", failed})


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("read|before|full|ok", "read|before|full|ok\nhead|ipv6 access-list LAB6"),
        ("head|ipv6 access-list LAB6", "head|ipv6 access-list LAB60"),
        ("head|ipv6 access-list LAB6\n", ""),
        ("sequence 10 deny", "PRIVATE-CANARY"),
        ("cmd|routing|accepted\n", ""),
        ("cmd|source|accepted", "cmd|source|accepted\ncmd|source|accepted"),
        ("read|inbound|section|ok", "read|inbound|full|ok"),
        ("traffic|inbound|1|3|0|0|0|3|0", "traffic|inbound|1|3|0|0|0|4|0"),
        ("traffic|restored|1|3|3|3|3|3|0\n", ""),
    ],
)
def test_invalid_or_unexpected_lines_never_become_evidence(old, new):
    with pytest.raises(ValueError):
        replay.decode(projection().replace(old, new, 1).encode())


def test_private_values_do_not_reach_cli(tmp_path, capsys):
    path = tmp_path / "PRIVATE-CANARY"
    path.write_text(projection() + "PRIVATE-CANARY\n")
    assert replay.main(path) == 2
    out = capsys.readouterr()
    assert "PRIVATE-CANARY" not in out.out + out.err


def followup():
    first = projection()
    rows = ["version|2"]
    for row in first.splitlines():
        rows.append(row)
        if not row.startswith("traffic|"):
            continue
        phase = row.split("|")[1]
        for i, address in (("1", "2001:DB8:1::1"), ("2", "2001:DB8::1")):
            rows.append(f"read|{phase}|port{i}|ok")
            prefix = f"seen|{phase}|port{i}|interface GigabitEthernet{i}| "
            rows.append(prefix + f"ipv6 address {address}/64")
            if (i, phase) in {("1", "inbound"), ("2", "outbound")}:
                rows.append(prefix + "ipv6 traffic-filter LAB6 " + ("in" if i == "1" else "out"))
        early = first.split(f"read|{phase}|full|ok\n")[1].split(f"read|{phase}|section|ok")[0]
        rows.append(f"read|{phase}-late|full|ok")
        rows.extend(early.splitlines())
    replies = []
    for line in replay.MESSAGES.read_text().splitlines():
        _, key, header, cmd = line.split("|")
        rows.append(f"cmd|{key}|accepted")
        body, n = cmd.rsplit(" sequence ", 1)
        replies.append(f"{header}| sequence {n} {body}")
    for view in ("full", "section"):
        rows.append(f"read|messages|{view}|ok")
        rows.extend(f"seen|messages|{view}|{message}" for message in replies)
    return ("\n".join(rows) + "\n").encode()


def test_followup_keeps_each_read_separate():
    raw = followup()
    assert replay.decode(raw)["matched"]
    data = replay.decode(raw.replace(b"bind|2| ipv6 traffic-filter LAB6 out\n", b"", 1))
    assert data["late_matched"] and data["ports_matched"]
    assert not data["full_matched"] and not data["matched"]
    one = replay.decode(raw.replace(b"2001:DB8:1::1/64", b"2001:DB8::1/64", 1))
    assert not one["ports_matched"] and not one["matched"]
    alias = replay.decode(
        raw.replace(b"20 permit icmp any any 2\n", b"20 permit icmp any any packet-too-big\n", 1)
    )
    assert not alias["messages"]["matches"] and alias["messages"]["section"]["matches"]
    assert not alias["matched"] and alias["traffic_matched"]


@pytest.mark.parametrize(
    "value",
    [
        b"version|2",
        b"EDGE-MSG",
        b"seen|outbound|port2|interface GigabitEthernet2",
        b"messages|section|ok",
    ],
)
def test_reject_cross_view_injection(value):
    with pytest.raises(ValueError):
        replay.decode(followup().replace(value, b"unexpected", 1))
