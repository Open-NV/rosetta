"""Offline wire, policy-plan and launcher checks for the optional EOS RFC 8092 peer."""

import json
import struct
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).parents[2]
sys.path.insert(0, str(BASE))
from lab.eos.policy import large_community_invoke as invoke  # noqa: E402
from lab.eos.policy import large_community_session as session  # noqa: E402

TRIPLES = ((64512, 120, 1), (4200000001, 4294967295, 4294967294))
SEED = (64512, 120, 99)


def update_with_large(values=TRIPLES, *, flags=0xC0, extra=b"", announce=True):
    attrs = bytearray(b"\x40\x01\x01\x00")
    attrs.extend(b"\x40\x02\x04\x02\x01" + struct.pack("!H", 64513))
    attrs.extend(b"\x40\x03\x04\xc0\x00\x02\x66")
    if values is not None:
        body = b"".join(struct.pack("!III", *triple) for triple in values)
        length = len(body).to_bytes(2, "big") if flags & 0x10 else bytes((len(body),))
        attrs.extend(bytes((flags, 32)) + length + body)
    attrs.extend(extra)
    nlri = b"\x19\xc6\x33\x64\x00" if announce else b""
    return b"\0\0" + len(attrs).to_bytes(2, "big") + bytes(attrs) + nlri


def assembled(mode):
    _, _, expected = invoke.MODE_VALUES[mode]
    scope = {"__name__": "synthetic_large_peer"}
    exec(compile(invoke.worker_source(expected), "<pinned large-community peer>", "exec"), scope)
    return scope


@pytest.mark.parametrize(
    "mode,selector,additive,expected",
    [
        ("policy-large", "large", False, TRIPLES),
        ("policy-large-additive", "large", True, (SEED, *TRIPLES)),
        ("policy-large-disabled", "standard", False, ()),
    ],
)
def test_plan_scopes_only_one_large_community_setter_and_selector(
    mode, selector, additive, expected
):
    steps, got_selector = session.plan(mode)
    assert got_selector == selector
    setter = "set large-community " + session.VALUES + (" additive" if additive else "")
    assert steps.count((setter, "route-map")) == 1
    assert steps.count((f"neighbor {session.PEER_IP} send-community {selector}", "bgp")) == 1
    assert steps.count(("route-map LAB-EOS-SEED permit 10", "route-map")) == 1
    assert steps.count((f"set large-community {session.SEED_VALUE}", "route-map")) == 1
    assert steps.count(("network 198.51.100.0/25 route-map LAB-EOS-SEED", "bgp-af")) == 1
    assert not any(command.startswith("set community ") for command, _ in steps)
    assert expected == (
        (TRIPLES if not additive else (SEED, *TRIPLES)) if selector == "large" else ()
    )


def test_running_config_readback_requires_exact_parent_scopes():
    selector = "neighbor 192.0.2.102 send-community large"
    setter = "set large-community " + session.VALUES
    running = (
        "route-map LAB-EOS-OUT permit 10\n"
        "   match ip address prefix-list LAB-EOS-OUT\n"
        f"   {setter}\n"
        "router bgp 64512\n"
        f"   {selector}\n"
    )
    assert session.scoped_count(running, "route-map LAB-EOS-OUT permit 10", setter) == 1
    assert session.scoped_count(running, "router bgp 64512", selector) == 1
    misplaced = running.replace(f"   {setter}\n", "") + f"route-map OTHER permit 10\n   {setter}\n"
    assert session.scoped_count(misplaced, "route-map LAB-EOS-OUT permit 10", setter) == 0
    duplicate = running.replace("router bgp 64512\n", f"   {setter}\nrouter bgp 64512\n")
    assert session.scoped_count(duplicate, "route-map LAB-EOS-OUT permit 10", setter) == 2
    assert session.scoped_count(duplicate, "router bgp 64512", setter) == 0

    nested = (
        "route-map LAB-EOS-SEED permit 10\n"
        f"   set large-community {session.SEED_VALUE}\n"
        "router bgp 64512\n"
        "   address-family ipv4\n"
        "      network 198.51.100.0/25 route-map LAB-EOS-SEED\n"
    )
    seed_setter = "set large-community " + session.SEED_VALUE
    network = "network 198.51.100.0/25 route-map LAB-EOS-SEED"
    assert session.scoped_count(nested, "route-map LAB-EOS-SEED permit 10", seed_setter) == 1
    path = ("router bgp 64512", "address-family ipv4")
    assert session.scoped_count(nested, path, network) == 1
    wrong = nested.replace(
        "   address-family ipv4", "   vrf OTHER\n      address-family ipv4"
    ).replace("      network", "         network")
    assert session.scoped_count(wrong, path, network) == 0
    misplaced_network = nested.replace("      network", "   network")
    assert session.scoped_count(misplaced_network, path, network) == 0


def test_wire_checks_exact_triples_flags_framing_and_other_community_attributes():
    scope = assembled("policy-large")
    check = scope["require_export_large_communities"]
    payload = update_with_large()
    check(payload, TRIPLES)
    check(update_with_large(flags=0xE0), TRIPLES)
    check(update_with_large(flags=0xD0), TRIPLES)
    for bad, wanted in (
        (update_with_large(TRIPLES[:1]), TRIPLES),
        (update_with_large(TRIPLES + ((1, 2, 3),)), TRIPLES),
        (update_with_large(TRIPLES), ()),
        (update_with_large(TRIPLES, flags=0x40), TRIPLES),
        (update_with_large(TRIPLES, extra=b"\xc0\x08\x04\xfc\x00\x00\x78"), TRIPLES),
        (update_with_large(TRIPLES, extra=b"\xc0\x19\x08\0\0\0\0\0\0\0\0"), TRIPLES),
    ):
        with pytest.raises(ValueError):
            check(bad, wanted)
    # A second type-32 attribute is rejected even when its values are distinct.
    second = b"\xc0\x20\x0c" + struct.pack("!III", 3, 4, 5)
    with pytest.raises(ValueError):
        check(update_with_large(TRIPLES, extra=second), TRIPLES)
    with pytest.raises(ValueError):
        check(payload[:-1], TRIPLES)
    malformed = bytearray(payload)
    # The encoded attribute is fixed at the tail before one /25 NLRI; mutate its length.
    malformed[3] -= 1
    with pytest.raises(ValueError):
        check(bytes(malformed), TRIPLES)
    with pytest.raises(ValueError):
        check(update_with_large(((1, 2, 3), (1, 2, 3))), ((1, 2, 3), (1, 2, 3)))


def test_worker_requires_selector_effect_and_sanitized_evidence_is_separate(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.setenv("ROSETTA_CACHE_DIR", str(tmp_path))
    positive = assembled("policy-large")
    assert positive["policy_update"](update_with_large()) == ([], [positive["POLICY_ALLOWED_OUT"]])
    assert positive["_large_community_reported"] is True
    source = invoke.worker_source(TRIPLES)
    assert source.index("def event(name):") < source.index('if __name__ == "__main__":')
    assert source.index('if __name__ == "__main__":') > source.index(
        "def policy_update(payload):", source.index("_base_policy_update")
    )
    positive["event"]("completed")
    assert capsys.readouterr().out.splitlines() == [
        "EVENT large_community_verified",
        "EVENT completed",
    ]
    disabled = assembled("policy-large-disabled")
    raw = update_with_large(announce=True)
    with pytest.raises(disabled["BgpError"]):
        disabled["policy_update"](raw)
    disabled["policy_update"](update_with_large(None, announce=True))
    additive = assembled("policy-large-additive")
    seeded = update_with_large((SEED, *TRIPLES))
    assert additive["policy_update"](seeded) == ([], [additive["POLICY_ALLOWED_OUT"]])
    with pytest.raises(additive["BgpError"]):
        additive["policy_update"](update_with_large(TRIPLES))
    report = invoke.save_evidence(
        {
            "large_community_selector": "large",
            "seed_large_community": list(SEED),
            "seed_community_exported": True,
            "exported_large_communities": [list(item) for item in TRIPLES],
            "other_community_attributes": False,
        }
    )
    assert report.parent == tmp_path / "policy-large-community"
    assert json.loads(report.read_text())["raw_update_payload_retained"] is False
    assert report.stat().st_mode & 0o777 == 0o600
    import datetime as dt

    moment = dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc)
    with pytest.MonkeyPatch.context() as patcher:
        patcher.setattr(
            invoke.dt, "datetime", type("Frozen", (), {"now": staticmethod(lambda tz: moment)})
        )
        invoke.save_evidence({})
        with pytest.raises(FileExistsError):
            invoke.save_evidence({})


def test_run_sh_wires_opt_in_modes_with_private_peer_lifecycle():
    source = (BASE / "lab/eos/run.sh").read_text()
    for mode in session.MODES:
        assert f"{mode}) start_container {mode} ;;" in source
        assert f"\"$mode\" == '{mode}'" in source
        assert (
            '"$SCRIPT_DIR/policy/large_community_session.py" "$cid" "$policy_dir" "$mode"' in source
        )
    assert "policy/large_community_invoke.py" in source
    assert "peer/prepare.py" in source
    assert "--network none" in source
