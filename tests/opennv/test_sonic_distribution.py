"""Keep Dell Enterprise SONiC CLI examples separate from upstream CONFIG_DB."""

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parents[2] / "fixtures/distribution/sonic-dell.json"
EXPECTED = {
    "sonic-dell-dhcp-snooping-ipv4": {
        "feature": "DHCP snooping",
        "commands": (
            "ip dhcp snooping",
            "ip dhcp snooping vlan 100",
            "interface Eth 1/1",
            " ip dhcp snooping trust",
        ),
        "scope_terms": ("Dell Enterprise SONiC", "not upstream SONiC CONFIG_DB"),
        "assumption_terms": ("4.1", "4.2.0", "VLAN 100", "trusted"),
        "verification_terms": ("show ip dhcp snooping",),
    },
    "sonic-dell-dhcp-snooping-ipv6": {
        "feature": "DHCP snooping",
        "commands": (
            "ipv6 dhcp snooping",
            "ipv6 dhcp snooping vlan 100",
            "interface Eth 1/1",
            " ipv6 dhcp snooping trust",
        ),
        "scope_terms": ("Dell Enterprise SONiC", "not upstream SONiC CONFIG_DB"),
        "assumption_terms": ("stateful", "4.2.0", "VLAN 100", "trusted"),
        "verification_terms": ("show ipv6 dhcp snooping",),
    },
    "sonic-dell-ptp-boundary-ipv4-multicast": {
        "feature": "PTP and SyncE",
        "commands": (
            "ptp mode boundary-clock",
            "ptp domain-profile default",
            "ptp network-transport ipv4 multicast",
            "interface Eth 1/99/2",
            " ip address 192.0.2.2/24",
            " exit",
            "ptp source-interface Eth 1/99/2",
            "ptp port add Eth 1/99/1",
            "ptp port add Eth 1/99/2",
        ),
        "scope_terms": ("Dell Enterprise SONiC 4.5.0", "not a generic SONiC profile"),
        "assumption_terms": ("S5232F-ON", "S5248F-ON", "S5296F-ON", "Z9432F-ON", "PTP only"),
        "verification_terms": ("show ptp", "grandmaster"),
    },
    "sonic-dell-ptp-boundary-l2": {
        "feature": "PTP and SyncE",
        "commands": (
            "ptp mode boundary-clock",
            "ptp domain-profile default",
            "ptp network-transport l2 multicast",
            "ptp port add Eth 1/1",
            "ptp port add Eth 1/2",
        ),
        "scope_terms": ("Dell Enterprise SONiC 4.5.0", "not a generic SONiC profile"),
        "assumption_terms": ("S5232F-ON", "S5248F-ON", "S5296F-ON", "Z9432F-ON", "PTP only"),
        "verification_terms": ("show ptp", "grandmaster"),
    },
}


def load_cases():
    rows = json.loads(FIXTURES.read_text())
    assert isinstance(rows, list)
    assert len(rows) == len(EXPECTED)
    assert len({row["id"] for row in rows}) == len(rows)
    return {row["id"]: row for row in rows}


@pytest.mark.parametrize("case_id", EXPECTED)
def test_dell_distribution_fixture_has_expected_scope(case_id):
    row = load_cases()[case_id]
    expectation = EXPECTED[case_id]

    fields = {
        "id",
        "feature",
        "source",
        "assumption",
        "native",
        "scope",
        "verification",
    }
    fields.update({"profile", "expected"})
    assert row["profile"] == "dell-enterprise"
    assert set(row) == fields
    assert row["id"].startswith("sonic-dell-")
    assert row["feature"] == expectation["feature"]
    assert row["source"].startswith("https://www.dell.com/") or row["source"].startswith(
        "https://bbpimassetsp-aza7efghcfa8c2dh.a03.azurefd.net/"
    )
    assert tuple(row["native"].splitlines()) == expectation["commands"]
    assert all(term in row["scope"] for term in expectation["scope_terms"])
    assert all(term in row["assumption"] for term in expectation["assumption_terms"])
    assert all(term in row["verification"] for term in expectation["verification_terms"])


def test_native_is_vendor_cli_and_not_upstream_config_db():
    rows = load_cases().values()
    for row in rows:
        with pytest.raises(json.JSONDecodeError):
            json.loads(row["native"])
        assert "CONFIG_DB" not in row["native"]
        assert row["native"].endswith("\n") is False


@pytest.mark.parametrize("name", ["l2", "ipv4-multicast"])
def test_ptp_case_does_not_claim_synce_or_virtual_support(name):
    row = load_cases()["sonic-dell-ptp-boundary-" + name]
    text = " ".join((row["assumption"], row["scope"], row["verification"]))
    assert "makes no SyncE claim" in row["assumption"]
    assert "physical" in text.lower()
    assert "virtual" not in text.lower()
    assert "not a generic SONiC profile" in row["scope"]


def test_dhcp_scope_records_the_dell_model_list():
    row = load_cases()["sonic-dell-dhcp-snooping-ipv4"]
    for model in (
        "S5048F-ON",
        "S5148F-ON",
        "S5212F-ON",
        "S5224F-ON",
        "S5232F-ON",
        "S5248F-ON",
        "S5296F-ON",
        "S5448F-ON",
    ):
        assert model in row["scope"]
