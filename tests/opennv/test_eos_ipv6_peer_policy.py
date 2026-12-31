from __future__ import annotations

import ipaddress
import json
from pathlib import Path

import pytest

from lab.eos.ipv6 import invoke, prepare, session
from lab.eos.ipv6.validate_capture import validate_capture

ROOT = Path(__file__).parents[2]


@pytest.fixture()
def codec():
    namespace = {"__name__": "ipv6_codec_test"}
    exec(compile(invoke.source(), "isolated_ipv6_bgp_codec", "exec"), namespace)
    return namespace


def test_candidate_addresses_and_ipv6_policy():
    candidate = [command for command, _ in session.STEPS]
    assert candidate.count("address-family ipv6") == 1
    assert "ipv6 prefix-list LAB-V6-IN" in candidate
    assert "seq 10 permit " + session.ALLOWED_IN in candidate
    assert "match ipv6 address prefix-list LAB-V6-IN" in candidate
    assert "neighbor " + session.PEER_IP + " route-map LAB-V6-IN in" in candidate
    assert "neighbor " + session.PEER_IP + " route-map LAB-V6-OUT out" in candidate
    assert "network " + session.DENIED_OUT in candidate
    assert "no network " + session.ALLOWED_OUT in [command for command, _ in session.WITHDRAW_STEPS]
    assert all(
        ipaddress.IPv6Network(prefix).subnet_of(ipaddress.IPv6Network("2001:db8::/32"))
        for prefix in invoke.PREFIXES
    )
    assert session.scoped_readback("unexpected private data", session.EXPECTED) == []


def test_open_capability_and_pinned_router_identity(codec):
    encoded = codec["ipv6_open"](64512, "192.0.2.101")
    require = codec["require_ipv6_open"]
    require(encoded[19:])
    with pytest.raises(codec["BgpError"], match="lacked IPv6"):
        require(codec["make_open"](64512, "192.0.2.101")[19:])
    with pytest.raises(codec["BgpError"], match="pinned EOS"):
        require(codec["ipv6_open"](64513, "192.0.2.102")[19:])
    with pytest.raises(codec["BgpError"]):
        require(encoded[19:-1])


def test_mp_reach_and_mp_unreach(codec):
    prefixes = [session.ALLOWED_IN, session.DENIED_IN]
    update = codec["ipv6_update"](prefixes)
    parse = codec["parse_ipv6_update"]
    assert parse(update[19:], expected_next_hop=session.PEER_IP) == ([], prefixes)
    assert parse(codec["ipv6_update"](prefixes, withdraw=True)[19:]) == (prefixes, [])
    with pytest.raises(codec["BgpError"], match="next hop"):
        parse(update[19:])
    with pytest.raises(codec["BgpError"]):
        parse(update[19:-1])
    with pytest.raises(codec["BgpError"]):
        parse(update[19:] + b"\x01")
    with pytest.raises(codec["BgpError"]):
        codec["decode_ipv6_nlri"](b"\x81")


def test_outbound_state_requires_exact_advertisement_and_actual_mp_withdrawal(codec):
    state = codec["ExportState"]()
    make = codec["ipv6_update"]
    announce = make([session.ALLOWED_OUT], next_hop=codec["EOS_IP"])[19:]
    withdrawal = make([session.ALLOWED_OUT], withdraw=True)[19:]
    assert not state.initial_ok()
    assert not state.withdrawal_ok()
    with pytest.raises(codec["BgpError"], match="not retained"):
        state.authorize_withdrawal()
    state.update(2, announce)
    assert state.initial_ok()
    assert not state.withdrawal_ok()
    with pytest.raises(codec["BgpError"], match="before EOS network removal"):
        state.update(2, withdrawal)
    state.authorize_withdrawal()
    with pytest.raises(codec["BgpError"], match="unexpected withdrawn"):
        state.update(2, make([session.DENIED_OUT], withdraw=True)[19:])
    state.update(2, withdrawal)
    assert state.withdrawal_ok()
    with pytest.raises(codec["BgpError"], match="reappeared"):
        state.update(2, announce)

    reject_state = codec["ExportState"]()
    with pytest.raises(codec["BgpError"], match="violated"):
        reject_state.update(2, make([session.DENIED_OUT], next_hop=codec["EOS_IP"])[19:])


def test_empty_mp_unreach_eor_is_not_a_prefix_withdrawal(codec):
    state = codec["ExportState"]()
    make = codec["ipv6_update"]
    eor = make([], withdraw=True)[19:]
    assert codec["parse_ipv6_update"](eor) == ([], [])
    state.update(2, eor)
    assert not state.initial_ok()
    state.update(2, make([session.ALLOWED_OUT], next_hop=codec["EOS_IP"])[19:])
    state.update(2, eor)
    assert state.initial_ok()
    state.authorize_withdrawal()
    state.update(2, eor)
    assert not state.withdrawal_ok()
    assert state.routes == {session.ALLOWED_OUT}
    state.update(2, make([session.ALLOWED_OUT], withdraw=True)[19:])
    assert state.withdrawal_ok()


def test_eos_removal_waits_for_peer_checkpoint(monkeypatch, tmp_path):
    activity = []

    class FakeCli:
        def __init__(self, cid):
            assert cid == "synthetic-guest"

        def wait_prompt(self, timeout):
            return (session.HOSTNAME + "#", "")

        def command(self, command, mode, hostname):
            activity.append(command)
            if command == "show running-config":
                lines = ["hostname " + session.HOSTNAME, " network " + session.DENIED_OUT]
                if "no network " + session.ALLOWED_OUT not in activity:
                    lines.append(" network " + session.ALLOWED_OUT)
                return "\n".join(lines)

        def close(self):
            pass

    monkeypatch.setattr(invoke, "check_identity", lambda cid: None)
    monkeypatch.setattr(invoke, "CliPty", FakeCli)
    monkeypatch.setattr(invoke.peer, "control", lambda proc, command: activity.append(command))
    monkeypatch.setattr(
        invoke.peer, "next_event", lambda events, event, timeout: activity.append(event)
    )
    invoke.withdraw_export("synthetic-guest", tmp_path, None, None)
    index = activity.index("no network " + session.ALLOWED_OUT)
    assert "show running-config" in activity[:index]
    assert "show running-config" in activity[index + 1 :]
    assert activity[index - 3 : index] == [
        "address-family ipv6",
        "CHECK_PRE_REMOVAL",
        "export_retained_before_removal",
    ]


def _table(*rows):
    return (
        "BGP routing table information for VRF default\n"
        "       Network Next Hop Metric LocPref Weight Path\n" + "\n".join(rows) + "\n"
    )


def _local(prefix):
    return f" * > {prefix} :: - - 0 i"


def test_route_replay_checks_peer_identity_denial_and_both_withdrawals():
    local = [_local(session.ALLOWED_OUT), _local(session.DENIED_OUT)]
    learned = f" * > {session.ALLOWED_IN} {session.PEER_IP} - - 0 64513 i"
    initial = invoke.snapshot(_table(*local, learned))
    assert initial == invoke.expected_snapshot("initial")
    assert invoke.snapshot(_table(*local)) == invoke.expected_snapshot("after_peer_withdrawal")
    assert invoke.snapshot(_table(local[1])) == invoke.expected_snapshot("after_eos_withdrawal")
    assert (
        invoke.snapshot(_table(*local, learned.replace(session.PEER_IP, "2001:db8:1::9")))
        != initial
    )
    assert (
        invoke.snapshot(
            _table(*local, learned, learned.replace(session.ALLOWED_IN, session.DENIED_IN))
        )
        != initial
    )
    assert invoke.snapshot(_table(*local, learned.replace("* >", "*  "))) != initial
    with pytest.raises(invoke.peer.CheckError):
        invoke.snapshot("")
    with pytest.raises(invoke.peer.CheckError):
        invoke.snapshot("Invalid command " + _table(*local))
    with pytest.raises(invoke.peer.CheckError):
        invoke.snapshot(_table(*local).replace("VRF default", "VRF wrong"))


def test_bounded_capture_replay_and_mutation_rejection(tmp_path):
    candidate = [command for command, _ in session.STEPS]
    (tmp_path / "candidate.txt").write_text("\n".join(candidate) + "\n")
    (tmp_path / "verified-lines.txt").write_text("\n".join(sorted(session.EXPECTED)) + "\n")
    (tmp_path / "withdraw-candidate.txt").write_text(
        "\n".join(command for command, _ in session.WITHDRAW_STEPS) + "\n"
    )
    snapshots = {
        stage: invoke.expected_snapshot(stage)
        for stage in ("initial", "after_peer_withdrawal", "after_eos_withdrawal")
    }
    report = invoke.make_report(snapshots)
    report_path = tmp_path / "readback.json"
    report_path.write_text(json.dumps(report))
    validate_capture(tmp_path)
    assert report["schema_version"] == 2
    assert report["checks"].pop("eos_export_exact_set_before_network_removal") == [
        session.ALLOWED_OUT
    ]
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError):
        validate_capture(tmp_path)
    report["checks"]["eos_export_exact_set_before_network_removal"] = [session.ALLOWED_OUT]
    report["observed_bgp_table"]["initial"][session.DENIED_IN]["present"] = True
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError):
        validate_capture(tmp_path)
    report["observed_bgp_table"]["initial"][session.DENIED_IN]["present"] = False
    report["unrelated"] = "not allowlisted"
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError):
        validate_capture(tmp_path)


def test_runner_reuses_isolated_guest_boundary():
    shell = (ROOT / "lab/eos/run.sh").read_text()
    assert "ipv6-policy) start_container ipv6-policy" in shell
    assert "ipv6/session.py" in shell
    assert "ipv6/prepare.py" in shell
    assert "ipv6/invoke.py" in shell
    assert "--network none" in shell
    assert "--cpus 1" in shell
    assert "--memory 3g" in shell


def test_readiness_checks_only_pinned_global_address_not_tentative_link_local():
    global_addr = "5: labdata0 inet6 2001:db8:1::2/64 scope global"
    tentative_ll = "5: labdata0 inet6 fe80::1/64 scope link tentative"
    assert prepare.pinned_address_ready(global_addr + "\n" + tentative_ll)
    assert not prepare.pinned_address_ready(global_addr + " tentative")
    assert not prepare.pinned_address_ready(global_addr + " dadfailed")
    assert not prepare.pinned_address_ready(tentative_ll)
    assert prepare.link_up("5: labdata0: <BROADCAST,UP,LOWER_UP> state UP")
    assert not prepare.link_up("5: labdata0: <BROADCAST,LOWER_UP> state DOWN")


def test_observed_v1_ipv6_capture_replays():
    capture = ROOT / "fixtures/captures/eos/ipv6-v1"
    report = json.loads((capture / "readback.json").read_text())
    assert report["schema_version"] == 1
    assert "eos_export_exact_set_before_network_removal" not in report["checks"]
    validate_capture(capture)


def test_observed_v2_pre_removal_export_and_exact_withdrawal():
    capture = ROOT / "fixtures/captures/eos/ipv6"
    report = json.loads((capture / "readback.json").read_text())
    assert report["schema_version"] == 2
    for key in (
        "eos_export_exact_set_before_network_removal",
        "eos_mp_unreach_exact_observed_after_checkpoint",
    ):
        assert report["checks"][key] == ["2001:db8:210::/64"]
    validate_capture(capture)
    initial = json.loads((ROOT / "fixtures/captures/eos/ipv6-v1/trial-1.json").read_text())
    assert initial["peer_exchange_verified"] is False
    assert initial["stage"] == "peer-namespace"
