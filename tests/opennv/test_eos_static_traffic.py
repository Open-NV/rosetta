"""Exercise dual-stack forwarding checks offline, including intentionally broken captures."""

import hashlib
import json
import struct
from datetime import datetime
from ipaddress import ip_address
from pathlib import Path

import pytest

from lab.eos.static_paths import probe, traffic
from lab.eos.vrf_health import check_stack
from opennv_rosetta import ROOT as MODEL
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig
from opennv_rosetta.render import normalized

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "fixtures/captures/eos/static-traffic"
MACS = {i: bytes([2, 0, 0, 0, 0, i]) for i in range(1, 6)}
# Independent of the runner's expected route calculations.
EXPECTED = {
    "empty": ((), ()),
    "both": ((1, 2), (3,)),
    "one-default": ((2,), (3,)),
    "red-only": ((), (3,)),
    "restored": ((1, 2), (3,)),
    "default-only": ((1, 2), ()),
    "cleared": ((), ()),
}


def valid_checksum(data):
    if len(data) % 2:
        data += b"\0"
    return sum(int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)) % 65535 == 0


@pytest.mark.parametrize("version", [4, 6])
@pytest.mark.parametrize("index", [0, 15])
def test_paired_streams_have_identical_addresses_and_ports_but_distinct_markers(version, index):
    left, right = [traffic.datagram(1, i, version, 0, index, 64)[2:] for i in (4, 5)]
    size = 20 if version == 4 else 40
    assert left[: size + 6] == right[: size + 6]
    assert left[size + 8 :] != right[size + 8 :]
    for frame in (left, right):
        if version == 4:
            assert frame[8:10] == bytes([64, 17])
            assert valid_checksum(frame[:20])
            assert ip_address(frame[12:16]) == ip_address("192.0.2.106")
            assert ip_address(frame[16:20]) == ip_address("203.0.113.32") + index
            pseudo = frame[12:20] + b"\x00\x11" + frame[24:26]
        else:
            assert frame[6:8] == bytes([17, 64])
            assert ip_address(frame[8:24]) == ip_address("2001:db8:4::2")
            assert ip_address(frame[24:40]) == ip_address("2001:db8:99::20") + index
            pseudo = frame[8:40] + struct.pack("!I", len(frame) - 40) + b"\x00\x00\x00\x11"
        assert valid_checksum(pseudo + frame[size:])
        assert frame[size + 6 : size + 8] != b"\0\0"


def simulated(stage):
    ports = EXPECTED[list(EXPECTED)[stage]]
    capture = traffic.Capture(stage, MACS)
    for ingress, controls, active in ((4, (1, 2), ports[0]), (5, (3,), ports[1])):
        for version in (4, 6):
            for control in (*controls, 0):
                for index in range(2 if control else 16):
                    args = (ingress, version, control, index)
                    capture.prepare(*args)
                    if control or active:
                        egress = control or active[index % len(active)]
                        capture.receive(
                            egress, MACS[egress] + bytes(6) + traffic.datagram(stage, *args, 63)
                        )
    return capture


@pytest.mark.parametrize("stage", range(7))
def test_accept_only_complete_streams_with_working_controls(stage):
    result = simulated(stage).result
    active = sum(EXPECTED[list(EXPECTED)[stage]], ())
    assert traffic.passed(result, stage, active)
    result["streams"]["VrfRED"]["ipv6"]["controls"][2] = 1
    assert not traffic.passed(result, stage, active)


@pytest.mark.parametrize("endpoint", [1, 3, 4, 5])
def test_withdrawn_gateway_other_company_or_reflected_probe_fails(endpoint):
    result = simulated(2).result
    seen = result["streams"]["default"]["ipv4"]["received"]
    seen[1] -= 1
    seen[endpoint - 1] += 1
    assert sum(seen) == 16
    assert not traffic.passed(result, 2, (2, 3))


@pytest.mark.parametrize(
    "error", ["unexpected", "duplicates", "wrong_mac", "wrong_control", "drops"]
)
def test_capture_errors_prevent_an_isolation_claim(error):
    result = simulated(0).result
    result["errors"][error] = 1
    assert not traffic.passed(result, 0, ())


def test_catch_stale_packet_replay_wrong_hop_limit_and_invalid_next_hop():
    c = traffic.Capture(2, MACS)
    tx = c.prepare(4, 6, 0, 3)
    rx = traffic.datagram(2, 4, 6, 0, 3, 63)
    c.receive(2, MACS[2] + bytes(6) + tx)
    c.receive(2, MACS[2] + bytes(6) + traffic.datagram(1, 4, 6, 0, 3, 63))
    c.receive(2, MACS[3] + bytes(6) + rx)
    c.receive(3, MACS[3] + bytes(6) + rx)
    c.prepare(5, 4, 3, 0)
    c.receive(2, MACS[2] + bytes(6) + traffic.datagram(2, 5, 4, 3, 0, 63))
    assert c.result["errors"] == {
        "unexpected": 2,
        "duplicates": 1,
        "wrong_mac": 1,
        "wrong_control": 1,
        "drops": 0,
    }
    with pytest.raises(ValueError, match="duplicate synthetic"):
        c.prepare(4, 6, 0, 3)


def test_missing_gateway_or_empty_measurement_never_passes():
    assert not traffic.passed({"stage": 0, "gateways": [True, False]}, 0, ())
    assert not traffic.passed(traffic.Capture(0, MACS).result, 0, ())
    for bad in (False, -1, 0.5, "16"):
        result = simulated(3).result
        result["streams"]["default"]["ipv4"]["received"][0] = bad
        with pytest.raises(ValueError):
            traffic.passed(result, 3, (3,))
    with pytest.raises(ValueError):
        traffic.passed(simulated(1).result, 2, (1, 2, 3))
    with pytest.raises(ValueError):
        traffic.passed({"stage": 0, "raw": "diagnostic"}, 0, ())


def test_transmit_worker_refuses_to_start_outside_its_private_lab(monkeypatch):
    monkeypatch.delenv("ROSETTA_EOS_STATIC_TRAFFIC", raising=False)
    with pytest.raises(ValueError, match="isolated"):
        traffic.open_links(None)


def test_only_traffic_mode_adds_the_two_overlapping_ingress_interfaces():
    old = list(probe.setup())
    plan = list(probe.setup(True))
    assert old == plan[: len(old)]
    assert [cmd for cmd, _ in plan[len(old) :]] == [
        "interface Ethernet4",
        "no switchport",
        "ip address 192.0.2.105/30",
        "ipv6 address 2001:db8:4::1/64",
        "no shutdown",
        "exit",
        "interface Ethernet5",
        "no switchport",
        "vrf VrfRED",
        "ip address 192.0.2.105/30",
        "ipv6 address 2001:db8:4::1/64",
        "no shutdown",
        "exit",
    ]


@pytest.mark.parametrize("number", [1, 2])
def test_previously_failed_empty_stage_cannot_be_mistaken_for_isolation(number):
    trial = json.loads((CASES / f"trial-{number}/observations.json").read_text())
    if number == 2:
        assert trial["default_echo_responses"] == {
            "Ethernet1": {"192.0.2.102": 2, "2001:db8:1::2": 2},
            "Ethernet2": {"198.51.100.2": 2, "2001:db8:2::2": 2},
        }
    assert not trial["complete"]
    assert [r["stage"] for r in trial["stages"]] == list(EXPECTED)
    assert [r["delivered"] for r in trial["stages"]] == [False] + [True] * 6
    for i, row in enumerate(trial["stages"]):
        assert row["matched"] and row["readback"] == row["repeat"]
        active = sum(EXPECTED[row["stage"]], ())
        assert traffic.passed(row["traffic"], i, active) is row["delivered"]
    baseline = trial["stages"][0]["traffic"]
    for family in ("ipv4", "ipv6"):
        default = baseline["streams"]["default"][family]
        red = baseline["streams"]["VrfRED"][family]
        assert default["controls"] == [0] * 5 and red["controls"] == [0, 0, 2, 0, 0]
        assert default["received"] == red["received"] == [0] * 5


def test_each_traffic_capture_has_an_isolated_guest_and_pinned_inputs():
    end = None
    runs = sorted(CASES.glob("trial-*/provenance.json"))
    assert runs
    for path in runs:
        meta = json.loads(path.read_text())
        trial = json.loads((path.parent / "observations.json").read_text())
        start = datetime.fromisoformat(meta["started_utc"])
        assert end is None or end <= start
        end = datetime.fromisoformat(meta["finished_utc"])
        assert (
            start
            <= datetime.fromisoformat(trial["started"])
            < datetime.fromisoformat(trial["finished"])
            <= end
        )
        assert meta["removed"] and meta["mode"] == "static-traffic"
        assert meta["container"] == {
            "network": "none",
            "mounts": 0,
            "cpu_limit": 1,
            "memory_limit_bytes": 3 * 1024**3,
        }
        assert trial["complete"] is (meta["exit_status"] == 0)
        assert "lab/eos/static_paths/traffic.py" in meta["runner_sha256"]
        assert set(meta["artifact_sha256"]) == {"observations.json"}
        assert set(meta["example_sha256"]) == {
            "examples/sonic-static.json",
            "examples/eos-static.cfg",
        }
        for field, base in (("artifact_sha256", path.parent), ("example_sha256", ROOT)):
            for name, digest in meta[field].items():
                assert hashlib.sha256((base / name).read_bytes()).hexdigest() == digest


def test_gateway_reply_is_bound_to_the_test_peer_and_gateway_ip():
    router = bytes.fromhex("0200000000aa")
    reply = (
        MACS[4]
        + router
        + bytes.fromhex("08060001080006040002")
        + router
        + ip_address("192.0.2.105").packed
        + MACS[4]
        + ip_address("192.0.2.106").packed
    )
    assert traffic.gateway(reply, MACS[4]) == router
    assert traffic.gateway(reply, MACS[5]) is None
    assert traffic.gateway(reply[:-1], MACS[4]) is None
    assert traffic.gateway(reply[:-1] + b"\x01", MACS[4]) is None
    assert traffic.gateway(traffic.arp_request(MACS[4]), MACS[4]) is None


def test_full_native_config_preserves_overlapping_links_and_each_route_change():
    raw = (ROOT / "examples/eos-static-lab.cfg").read_text()
    trial = json.loads((CASES / "trial-1/observations.json").read_text())
    rows = trial["stages"]
    commands = ["exit" if line == "!" else line.strip() for line in raw.splitlines()]
    assert commands == rows[0]["accepted"] + rows[1]["accepted"]
    base = raw.splitlines()[:-6]
    for row in rows:
        candidate = "\n".join(base + row["readback"]["config"]) + "\n"
        native = parse("eos", candidate)
        rendered = translate("eos", native)
        assert normalized(parse("eos", rendered)) == normalized(native)
        device = native[MODEL]
        by_port = {p["name"]: p["config"] for p in device["interfaces"]["interface"]}
        assert len(by_port) == 5
        assert (
            by_port["Ethernet4"]["address"]
            == by_port["Ethernet5"]["address"]
            == ["192.0.2.105/30", "2001:db8:4::1/64"]
        )
        assert {p for p, c in by_port.items() if c.get("vrf") == "VrfRED"} == {
            "Ethernet3",
            "Ethernet5",
        }
        for config in (
            device["system"]["config"],
            device["network-instances"]["network-instance"][0]["config"],
        ):
            assert config["ipv4-routing"] and config["ipv6-unicast-routing"]
        routing = device.get("routing", {})
        for table, field in (("default", "static-route"), ("VrfRED", "vrf-static-route")):
            installed = {
                (prefix, via["address"])
                for prefix, routes in row["readback"]["tables"].items()
                for via in routes[table]
            }
            native_routes = routing.get(field, [])
            assert all(r.get("vrf", "default") == table for r in native_routes)
            assert len(native_routes) == len(installed)
            assert {(r["prefix"], r["next-hop"]) for r in native_routes} == installed


def test_worker_rejects_a_network_that_includes_any_non_test_link(monkeypatch):
    monkeypatch.setenv("ROSETTA_EOS_STATIC_TRAFFIC", "1")
    monkeypatch.setattr(traffic.Path, "is_file", lambda path: True)

    def forbidden(*args):
        pytest.fail("opened a socket in the wrong network")

    monkeypatch.setattr(traffic.socket, "socket", forbidden)
    monkeypatch.setattr(
        traffic.subprocess,
        "check_output",
        lambda *args, **kwargs: "\n".join(
            f"{i}: {port}@if99: <UP>" for i, port in enumerate(("lo", *traffic.PORTS))
        ),
    )
    for ports in (("lo", *traffic.PORTS, "eth0"), ("lo", *traffic.PORTS[:-1])):
        monkeypatch.setattr(traffic.socket, "if_nameindex", lambda: list(enumerate(ports, 1)))
        with pytest.raises(ValueError, match="unexpected link"):
            traffic.open_links(None)


def test_each_measurement_checks_the_guest_before_loading_its_peer_worker(monkeypatch):
    calls = []

    def verify(cid):
        calls.append(cid)

    def run(args, **kwargs):
        assert calls == ["guest"]
        assert args == [
            "docker",
            "exec",
            "-i",
            "guest",
            "nsenter",
            "--net=/var/run/netns/rosetta-static",
            "--",
            "python3",
            "-",
            "2",
        ]
        assert kwargs["input"] == Path(traffic.__file__).read_bytes()
        assert kwargs["check"] and kwargs["timeout"] <= 20

        class Reply:
            stdout = json.dumps(simulated(2).result).encode()

        return Reply

    monkeypatch.setattr(probe, "verify_owned_container", verify)
    monkeypatch.setattr(probe.subprocess, "run", run)
    assert probe.deliver("guest", 2, (2, 3))[1]


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
def test_a_single_packet_to_an_absent_destination_fails_the_stage(family):
    red_only = simulated(3).result
    red_only["streams"]["default"][family]["received"][2] = 1
    assert not traffic.passed(red_only, 3, (3,))
    default_only = simulated(5).result
    default_only["streams"]["VrfRED"][family]["received"][0] = 1
    assert not traffic.passed(default_only, 5, (1, 2))


def test_kernel_placeholders_cannot_be_active_or_replace_a_test_port():
    initial = json.loads((CASES / "trial-3/observations.json").read_text())
    assert not initial["complete"] and initial["peer_namespace"] == "rosetta-static"
    assert len(initial["stages"]) == 1 and "traffic" not in initial["stages"][0]
    correct = {"lo", *traffic.PORTS}
    names = correct | {"ip6tnl0", "tunl0", "gre0"}
    traffic.check_links(names, correct)
    for active in (correct | {"gre0"}, correct - {"labaccess3"}, correct | {"eth0"}):
        with pytest.raises(ValueError, match="unexpected link"):
            traffic.check_links(names, active)
    with pytest.raises(ValueError, match="unexpected link"):
        traffic.check_links(names | {"eth99"}, correct)


def test_translated_commands_installed_and_withdrawn_in_independent_tables():
    trial = json.loads((CASES / "trial-4/observations.json").read_text())
    previous = json.loads(
        (ROOT / "fixtures/captures/eos/static-paths/trial-6/observations.json").read_text()
    )
    tree = to_openconfig(
        parse("sonic", (ROOT / "examples/sonic-static.json").read_text()), platform="sonic"
    )
    raw = translate("eos", from_openconfig(tree, platform="eos"))
    assert raw == (ROOT / "examples/eos-static.cfg").read_text()
    assert trial["stages"][1]["accepted"] == raw.splitlines()[2:]
    assert trial["complete"] and trial["peer_namespace"] == "rosetta-static"
    initial = json.loads((CASES / "trial-1/observations.json").read_text())
    assert [r["accepted"] for r in trial["stages"]] == [r["accepted"] for r in initial["stages"]]
    check_stack(trial["health"])
    assert [row["stage"] for row in trial["stages"]] == list(EXPECTED)
    sent, delivered, absent, controls = 0, 0, 0, 0
    for i, row in enumerate(trial["stages"]):
        assert row["readback"] == row["repeat"] == previous["stages"][i]["readback"]
        assert row["matched"] and row["delivered"]
        for family in ("interfacesV4", "interfacesV6"):
            assert row["members"]["default"][family] == ["Ethernet1", "Ethernet2", "Ethernet4"]
            assert row["members"]["VrfRED"][family] == ["Ethernet3", "Ethernet5"]
        obs = row["traffic"]
        default, named = EXPECTED[row["stage"]]
        assert not any(obs["errors"].values())
        assert traffic.passed(obs, i, default + named)
        for table, output, checks in (
            ("default", default, [2, 2, 0, 0, 0]),
            ("VrfRED", named, [0, 0, 2, 0, 0]),
        ):
            for family in ("ipv4", "ipv6"):
                stream = obs["streams"][table][family]
                assert stream["sent"] == 16 and stream["controls"] == checks
                sent += stream["sent"]
                controls += sum(stream["controls"])
                seen = stream["received"]
                assert sum(seen) == (16 if output else 0)
                assert all(not count or port in output for port, count in enumerate(seen, 1))
                if output == (1, 2):
                    # Both equal-cost ports carried flows in this capture. Other guests
                    # can use a different split, so the live runner accepts either hop.
                    assert all(seen[:2])
                delivered += sum(seen)
                if not output:
                    absent += stream["sent"]
    assert (sent, delivered, absent, controls) == (448, 256, 192, 84)
