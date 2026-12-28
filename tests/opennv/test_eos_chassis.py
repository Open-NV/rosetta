import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError, validate
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def test_eos_sso_and_cpu_mirror_round_trip():
    native = """redundancy
 protocol sso
monitor session LAB_CPU source ethernet 1 rx
monitor session LAB_CPU source ethernet 2 tx
monitor session LAB_CPU destination cpu
"""
    candidate = parse("eos", native)
    chassis = candidate[ROOT]["eos-chassis"]
    assert chassis["redundancy-protocol"] == "sso"
    assert chassis["cpu-mirror-session"] == [
        {
            "name": "LAB_CPU",
            "source": [
                {"interface": "Ethernet1", "direction": "rx"},
                {"interface": "Ethernet2", "direction": "tx"},
            ],
        }
    ]
    rendered = translate("eos", candidate)
    assert parse("eos", rendered) == candidate


@pytest.mark.parametrize("protocol", ["rpr", "simplex", "sso"])
def test_eos_redundancy_protocol_variants(protocol):
    parsed = parse("eos", f"redundancy\n protocol {protocol}\n")
    assert parsed[ROOT]["eos-chassis"]["redundancy-protocol"] == protocol
    assert parse("eos", translate("eos", parsed)) == parsed


def test_eos_mirror_default_direction_and_port_channel_source():
    native = """monitor session CAP source port-channel 10
monitor session CAP destination cpu
"""
    parsed = parse("eos", native)
    assert parsed[ROOT]["eos-chassis"]["cpu-mirror-session"][0]["source"] == [
        {"interface": "Port-Channel10", "direction": "both"}
    ]
    assert parse("eos", translate("eos", parsed)) == parsed


@pytest.mark.parametrize(
    "native",
    [
        "redundancy\n",
        "monitor session CAP source ethernet 1 rx\n",
        "monitor session CAP destination cpu\n",
        "monitor session CAP source ethernet 1 rx\n"
        "monitor session CAP source ethernet 1 tx\n"
        "monitor session CAP destination cpu\n",
        "monitor session CAP source ethernet 1 rx\n"
        "monitor session CAP destination cpu\n"
        "monitor session CAP destination cpu\n",
        "monitor session CAP source ethernet 1\n"
        "monitor session NEXT source ethernet 1\n"
        "monitor session CAP destination cpu\n"
        "monitor session NEXT destination cpu\n",
    ],
)
def test_eos_incomplete_duplicate_or_conflicting_configs_fail(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "nxos", "redundancy-protocol": "sso"},
        {"profile": "eos", "redundancy-protocol": "warm"},
        {"profile": "eos", "redundancy-protocol": "sso", "extra": True},
        {
            "profile": "eos",
            "cpu-mirror-session": [
                {"name": "CAP", "source": [{"interface": "Vlan10", "direction": "rx"}]}
            ],
        },
        {
            "profile": "eos",
            "cpu-mirror-session": [
                {"name": "CAP", "source": [{"interface": "Ethernet1", "direction": "all"}]}
            ],
        },
    ],
)
def test_eos_chassis_model_rejects_invalid_scope_and_fields(data):
    with pytest.raises(ConfigError):
        validate({ROOT: {"eos-chassis": data}})


def test_eos_cpu_mirroring_and_sso_are_flagged_for_hardware_review():
    source = """redundancy
 protocol sso
monitor session CAP source ethernet 1 both
monitor session CAP destination cpu
"""
    checked = check_device("eos", source)
    assert not checked.passed_offline_checks
    assert checked.candidate.issues == (
        "eos-cpu-mirroring-hardware-review-required",
        "eos-supervisor-redundancy-hardware-review-required",
    )


def test_eos_chassis_cannot_translate_to_another_profile():
    candidate = parse("eos", "redundancy\n protocol sso\n")
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    with pytest.raises(ConfigError):
        parse("nxos", "redundancy\n protocol sso\n")


def test_chassis_merge_preserves_unrelated_sources_and_blocks_redirects():
    from opennv_rosetta import merge

    def session(name, port):
        return parse(
            "eos",
            f"monitor session {name} source ethernet {port} rx\nmonitor session {name} destination cpu\n",
        )

    old = session("FIRST", 1)
    combined = merge(session("SECOND", 2), old)
    assert len(combined[ROOT]["eos-chassis"]["cpu-mirror-session"]) == 2
    assert parse("eos", translate("eos", combined)) == combined
    with pytest.raises(ConfigError):
        merge(session("FIRST", 3), old)
    with pytest.raises(ConfigError):
        merge(session("SECOND", 1), old)
    with pytest.raises(ConfigError):
        merge(
            parse("eos", "redundancy\n protocol sso\n"), parse("eos", "redundancy\n protocol rpr\n")
        )


@pytest.mark.parametrize("port", ["port-channel 10/2", "port-channel 0", "ethernet 01"])
def test_eos_ambiguous_source_index_rejected(port):
    with pytest.raises(ConfigError):
        parse("eos", f"monitor session CAP source {port}\nmonitor session CAP destination cpu\n")
