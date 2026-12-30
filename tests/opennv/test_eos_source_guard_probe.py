from __future__ import annotations

import time

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.source_guard import probe


@pytest.fixture(autouse=True)
def no_terminal_writes(monkeypatch):
    monkeypatch.setattr(probe.os, "write", lambda *_args: 1)


def test_probe_plan_is_fixed_and_independent():
    assert [case[0] for case in probe.CASES] == [
        "dhcp_snooping",
        "option82",
        "dhcp_snooping_vlan",
        "dhcp_snooping_bridging",
        "source_binding_global",
        "dai_vlan",
        "ip_source_guard",
        "dai_trust",
    ]
    assert probe.SNOOP_VLAN == "ip dhcp snooping vlan 231"
    assert probe.BINDING == (
        "ip source binding 192.0.2.31 0200.0000.0031 vlan 231 interface Ethernet1"
    )
    assert probe.WITHDRAW[probe.BINDING] == "no " + probe.BINDING
    assert len(probe.signature()) == 64


def test_selector_preserves_only_exact_lines_and_context():
    config = """hostname unrelated
vlan 231
ip dhcp snooping
ip dhcp snooping information option
ip dhcp snooping vlan 231
ip dhcp snooping bridging
ip arp inspection vlan 231
interface Ethernet1
   switchport
   switchport mode access
   switchport access vlan 231
   ip verify source
   ip arp inspection trust
   ip source binding 192.0.2.31 0200.0000.0031 vlan 231 interface Ethernet1
interface Ethernet2
   ip verify source
end
"""
    result = probe.select(config)
    assert {row["line"] for row in result["selected"]} == {
        "vlan 231",
        probe.SNOOP,
        probe.OPTION82,
        probe.SNOOP_VLAN,
        probe.BRIDGING,
        probe.DAI_VLAN,
        "switchport",
        "switchport mode access",
        "switchport access vlan 231",
        probe.IPSG,
        probe.DAI_TRUST,
        probe.BINDING,
    }
    binding = next(row for row in result["selected"] if row["line"] == probe.BINDING)
    assert binding["context"] == probe.PORT_MODE
    assert not any(
        row["line"] == probe.IPSG and row["context"] == probe.GLOBAL for row in result["selected"]
    )
    assert not any(row["line"] == "interface Ethernet1" for row in result["selected"])


@pytest.mark.parametrize("spelling", ["Ethernet1", "Et1", "Ethernet 1"])
def test_selector_canonicalizes_only_known_static_binding_interface_spellings(spelling):
    line = f"ip source binding 192.0.2.31 0200.0000.0031 vlan 231 interface {spelling}"
    assert probe.select(line + "\nend\n")["selected"] == [
        {"line": probe.BINDING, "context": probe.GLOBAL}
    ]
    assert probe.select("interface Ethernet1\n   " + line + "\nend\n")["selected"] == [
        {"line": probe.BINDING, "context": probe.PORT_MODE}
    ]


@pytest.mark.parametrize(
    "text",
    [
        "ip dhcp snooping\n",
        "ip dhcp snooping vlan 232\nend\n",
        "interface Ethernet1\n   ip verify source vlan 232\nend\n",
        "interface Ethernet1\n   ip arp inspection trust extra\nend\n",
        "interface Ethernet1\n   ip source binding 192.0.2.31 0200.0000.0031 vlan 231 interface Ethernet1\n   ip source binding 192.0.2.31 0200.0000.0031 vlan 231 interface Ethernet1\nend\n",
    ],
)
def test_selector_rejects_unframed_or_unrecognized_scoped_lines(text):
    with pytest.raises(ValueError):
        probe.select(text)


class FakePty:
    def __init__(self, prompt, response):
        self.master = 1
        self.prompt = prompt
        self.response = response

    def wait_prompt(self, timeout):
        assert timeout > 0
        return self.prompt, self.response


class FakeCli:
    hostname = "LAB-EOS"

    def __init__(self, prompt, response):
        self.pty = FakePty(prompt, response)
        self.deadline = time.monotonic() + 20


def test_command_outcome_accepts_only_expected_prompt():
    cli = FakeCli("LAB-EOS(config)#", "ip dhcp snooping\nLAB-EOS(config)#")
    assert probe._send_candidate(cli, probe.SNOOP, probe.GLOBAL) == {
        "status": "accepted",
        "prompt": "global",
    }


def test_known_cli_rejection_is_bounded_and_preserves_expected_prompt():
    cli = FakeCli("LAB-EOS(config)#", "% Invalid input\nLAB-EOS(config)#")
    assert probe._send_candidate(cli, probe.BRIDGING, probe.GLOBAL) == {
        "status": "rejected",
        "reason": "invalid_input",
        "prompt": "global",
    }


@pytest.mark.parametrize(
    "prompt,response",
    [
        ("LAB-EOS(config-if-Et1)#", "% Invalid input\nLAB-EOS(config-if-Et1)#"),
        ("LAB-EOS(config-if-Et1)#", "No diagnostic but mode changed\nLAB-EOS(config-if-Et1)#"),
        ("LAB-EOS(config)#", "% Error\nLAB-EOS(config)#"),
    ],
)
def test_command_outcome_fails_closed_on_unexpected_error_or_prompt(prompt, response):
    cli = FakeCli(prompt, response)
    with pytest.raises(CampaignError, match="Unexpected"):
        probe._send_candidate(cli, probe.SNOOP, probe.GLOBAL)


def test_command_guard_rejects_non_plan_input():
    cli = FakeCli("LAB-EOS(config)#", "")
    with pytest.raises(CampaignError):
        probe._send_candidate(cli, "ip dhcp snooping vlan 232", probe.GLOBAL)


@pytest.mark.parametrize("fallback", [False, True])
def test_live_order_and_reverse_cleanup(monkeypatch, fallback):
    state, order = [], []

    class Cli:
        def command(self, line, mode, retries):
            if mode == "vlan":
                state.append({"context": "global", "line": line})

    def submit(cli, line, context):
        order.append(line)
        if line == probe.IPSG or (line == probe.BINDING and context == probe.GLOBAL and fallback):
            return {"status": "rejected", "reason": "unavailable_command"}
        if line.startswith("no "):
            state.remove({"line": line[3:], "context": context})
        else:
            if line == probe.BRIDGING:
                state.remove({"line": probe.SNOOP, "context": context})
            elif line == probe.SNOOP and {"line": probe.BRIDGING, "context": context} in state:
                state.remove({"line": probe.BRIDGING, "context": context})
            state.append({"line": line, "context": context})
        return {"status": "accepted"}

    monkeypatch.setattr(probe, "_run_one", submit)
    monkeypatch.setattr(probe, "_snapshot", lambda cli: {"selected": state.copy()})
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)
    report = probe.experiment(Cli(), {})
    assert report["complete"]
    add = [c[2] for c in probe.CASES]
    withdraw = [
        probe.SNOOP if c == probe.BRIDGING else "no " + c for c in reversed(add) if c != probe.IPSG
    ]
    if fallback:
        add.insert(add.index(probe.BINDING), probe.BINDING)
    assert order == list(probe.PORT_PREREQS) + add + withdraw
    assert report["prerequisites"]["readback"]["repeat"]["selected"] == state
    assert report["baseline"]["selected"] == []
    assert len(report["cases"]["source_binding_global"]["attempts"]) == 1 + int(fallback)


@pytest.mark.parametrize("address", ["02:00:00:00:00:31", "0200.0000.0031", "020000000031"])
def test_binding_spelling_is_evidence(address):
    line = probe.BINDING.replace("0200.0000.0031", address)
    assert probe.select(line + "\nend")["binding_spelling"] == [line]
    with pytest.raises(ValueError) as failure:
        probe.select(line + " PRIVATE-HOST\nend")
    assert "PRIVATE-HOST" not in str(failure.value).upper()


@pytest.mark.parametrize("range_accepted", [True, False])
def test_trunk_fallback_and_expansion(monkeypatch, range_accepted):
    state = [{"line": x, "context": probe.GLOBAL} for x in ("vlan 231", *probe.TRUNK_VLANS)]

    class Cli:
        def command(self, *args, **kwargs):
            pass

    def submit(cli, line, context):
        if line == probe.IPSG or (line == probe.BYPASS and context == probe.GLOBAL):
            return {"status": "rejected", "reason": "unavailable_command"}
        if line == probe.RANGE_BINDING:
            if not range_accepted:
                return {"status": "rejected", "reason": "invalid_input"}
            state.extend(
                {"line": probe.BINDING.replace("231", v), "context": context}
                for v in ("231", "232", "239")
            )
        elif line.startswith("ip source binding ") and line != probe.BINDING:
            state.append(
                {"line": line.replace("0200.0000.0031", "02:00:00:00:00:31"), "context": context}
            )
        elif line != probe.TRUNK_SETUP[0]:
            state.append({"line": line, "context": context})
        return {"status": "accepted"}

    monkeypatch.setattr(probe, "_run_one", submit)
    monkeypatch.setattr(probe, "_trunk_snapshot", lambda cli: {"selected": state.copy()})
    monkeypatch.setattr(probe.time, "sleep", lambda seconds: None)
    report = {}
    probe.trunk_experiment(Cli(), report)
    assert report["complete"] and report["trunk"]["bypass_interface"]["context"] == "interface"
    final = "binding_range" if range_accepted else "binding_239"
    assert report["trunk"][final]["immediate"]["selected"] == state
    assert len([r for r in state if r["line"].startswith("ip source binding ")]) == 3


def test_trunk_selector_retains_only_fixed_vlan_scopes():
    line = probe.RANGE_BINDING.replace("0200.0000.0031", "02:00:00:00:00:31")
    assert probe.select(line + "\nend", trunk=True)["selected"] == [
        {"line": line, "context": "global"}
    ]
    with pytest.raises(ValueError):
        probe.select(line.replace("239", "240") + "\nend", trunk=True)


def test_trunk_grouped_vlan_declaration_is_preserved():
    line = "vlan 231-232,239"
    assert probe.select(line + "\nend", trunk=True)["selected"] == [
        {"line": line, "context": "global"}
    ]


def test_expired_deadline_aborts_before_send(monkeypatch):
    cli = FakeCli("LAB-EOS(config)#", "")
    cli.deadline = time.monotonic() - 1
    monkeypatch.setattr(probe.os, "write", lambda *_: pytest.fail("unexpected write"))
    with pytest.raises(CampaignError, match="deadline"):
        probe._send_candidate(cli, probe.SNOOP, probe.GLOBAL)
