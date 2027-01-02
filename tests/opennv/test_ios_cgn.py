from types import SimpleNamespace

import pytest

from opennv_rosetta.ios_cgn import Projection, render, validate
from opennv_rosetta.model import ConfigError


def statement(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def test_global_cgn_mode_is_consumed_once_and_rendered_atomically():
    projection = Projection("iosxe")
    assert projection.consume(statement("ip nat settings mode cgn"))
    data = projection.data()
    assert data == {"profile": "iosxe", "mode": "cgn"}
    assert render("iosxe", data) == "ip nat settings mode cgn\n"


def test_projection_does_not_claim_other_commands_or_empty_state():
    projection = Projection("iosxe")
    assert (
        projection.consume(
            statement("ip nat pool LAB 198.51.100.1 198.51.100.2 netmask 255.255.255.0")
        )
        is False
    )
    assert projection.data() is None


@pytest.mark.parametrize(
    "command",
    [
        "ip nat settings mode invalid",
        "ip nat settings mode cgn overload",
        "ip nat settings mode",
        "ip nat settings mode CGN",
    ],
)
def test_other_nat_modes_and_extensions_are_rejected(command):
    with pytest.raises(ConfigError):
        Projection("iosxe").consume(statement(command))


def test_cgn_mode_must_be_global_and_must_not_repeat():
    with pytest.raises(ConfigError, match="scope"):
        Projection("iosxe").consume(statement("ip nat settings mode cgn", "router bgp 64512"))
    projection = Projection("iosxe")
    assert projection.consume(statement("ip nat settings mode cgn"))
    with pytest.raises(ConfigError, match="Repeated"):
        projection.consume(statement("ip nat settings mode cgn"))


@pytest.mark.parametrize("profile", ["ios", "iosxe_sdwan", "nxos", None])
def test_projection_is_autonomous_ios_xe_only(profile):
    with pytest.raises(ConfigError):
        Projection(profile)


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"profile": "ios"},
        {"profile": "iosxe", "enabled": True},
        {"profile": []},
        {"profile": "iosxe"},
        {"profile": "iosxe", "mode": "disabled"},
    ],
)
def test_model_injection_is_exact_and_profile_bound(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_renderer_refuses_profile_change():
    with pytest.raises(ConfigError):
        render("ios", {"profile": "iosxe"})


@pytest.mark.parametrize("mode", ["cgn", "default"])
def test_iosxe_modes_have_explicit_ownership_and_require_review(mode):
    from opennv_rosetta import ROOT, check_device, merge, parse, translate

    text = f"ip nat settings mode {mode}\n"
    model = parse("iosxe", text)
    assert model == {ROOT: {"ios-cgn": {"profile": "iosxe", "mode": mode}}}
    assert translate("iosxe", model) == text
    for wrong in ("iosxe_sdwan", "ios", "nxos", "iosxr", "eos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(wrong, model)
    check = check_device("iosxe", text, readback=text)
    assert "iosxe-cgn-mode-transition-and-outside-mapping-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
    other = "cgn" if mode == "default" else "default"
    with pytest.raises(ConfigError):
        merge(model, parse("iosxe", f"ip nat settings mode {other}\n"))
    with pytest.raises(ConfigError):
        parse("iosxe", text + f"ip nat settings mode {other}\n")


def test_pap_flow_export_and_mode_roundtrip():
    from opennv_rosetta import ROOT, parse, translate

    text = (
        "ip nat settings pap limit 120 bpa set-size 512 step-size 4 single-set\n"
        "ip nat log translations flow-export v9 udp destination 192.0.2.40 2055\n"
        "ip nat settings mode cgn\n"
    )
    expected = {
        ROOT: {
            "ios-cgn": {
                "profile": "iosxe",
                "mode": "cgn",
                "paired-address-pooling": {
                    "enabled": True,
                    "limit": 120,
                    "bulk-port-allocation": {"set-size": 512, "step-size": 4, "single-set": True},
                },
                "flow-export": {"address": "192.0.2.40", "port": 2055},
            }
        }
    }
    assert parse("iosxe", text) == expected
    native = translate("iosxe", expected)
    assert native.startswith("ip nat settings mode cgn\n")
    assert parse("iosxe", native) == expected


@pytest.mark.parametrize(
    "text,settings",
    [
        ("no ip nat settings pap\n", {"enabled": False}),
        ("ip nat settings pap\n", {"enabled": True}),
        ("ip nat settings pap bpa\n", {"enabled": True, "bulk-port-allocation": {}}),
        (
            "ip nat settings pap bpa single-set\n",
            {"enabled": True, "bulk-port-allocation": {"single-set": True}},
        ),
    ],
)
def test_pap_optional_settings(text, settings):
    from opennv_rosetta import ROOT, parse

    assert parse("iosxe", text) == {
        ROOT: {"ios-cgn": {"profile": "iosxe", "paired-address-pooling": settings}}
    }


@pytest.mark.parametrize(
    "text",
    [
        "ip nat settings pap limit 30 limit 60\n",
        "ip nat settings pap limit 20\n",
        "ip nat settings pap bpa set-size 64 step-size 3\n",
        "ip nat settings pap bpa single-set single-set\n",
        "ip nat settings pap limit 30 bpa step-size 4\n",
        "ip nat settings pap limit 250 bpa step-size 8\n",
        "ip nat settings pap limit 60 bpa step-size 8\n",
        "ip nat settings pap bpa step-size 16\n",
        "ip nat settings pap bpa set-size 1023\n",
        "ip nat settings pap bpa set-size 128 set-size 128\n",
        "ip nat settings pap\nno ip nat settings pap\n",
        "ip nat log translations flow-export v9 udp destination 224.0.0.1 2055\n",
        "ip nat log translations flow-export v9 udp destination 192.0.2.1 65536\n",
        "ip nat log translations flow-export v9 udp destination 192.0.2.1 0\n",
        "ip nat settings mode default\nip nat settings pap bpa\n",
        "ip nat log translations flow-export v8 udp destination 192.0.2.40 2055\n",
        "ip nat log translations flow-export v9 udp destination 192.0.2.40\n",
    ],
)
def test_invalid_or_duplicate_pap_and_flow_export_arguments_are_rejected(text):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxe", text)


@pytest.mark.parametrize(
    "settings",
    [
        {"enabled": False, "limit": 30},
        {"enabled": True, "bulk-port-allocation": {"single-set": False}},
    ],
)
def test_pap_model_rejects_false_or_inconsistent_booleans(settings):
    with pytest.raises(ConfigError):
        validate({"profile": "iosxe", "paired-address-pooling": settings})


def test_extended_cgn_model_rejects_wrong_profile():
    with pytest.raises(ConfigError):
        render("iosxe", {"profile": "ios", "paired-address-pooling": {"enabled": True}})


def test_pap_review_flags_distinguish_missing_mode_and_explicit_removal():
    from opennv_rosetta import check_device

    for text in ("no ip nat settings pap\n", "ip nat settings pap bpa\n"):
        checked = check_device("iosxe", text, readback=text)
        assert (
            "iosxe-paired-address-pooling-session-reset-review-required" in checked.candidate.issues
        )
        assert ("iosxe-bulk-port-allocation-cgn-mode-unspecified" in checked.candidate.issues) is (
            "bpa" in text
        )
        assert not checked.passed_offline_checks


def pool_example():
    import json
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "fixtures/hardware/iosxe.json"
    return next(
        row["native"]
        for row in json.loads(path.read_text())
        if row["id"] == "iosxe-cgn-bpa-pool-export"
    )


def test_cgn_pool_and_interfaces_use_one_mode_before_mappings():
    from opennv_rosetta import check_device, parse, translate

    text = pool_example()
    model = parse("iosxe", text)
    result = translate("iosxe", model)
    assert result.startswith("ip nat settings mode cgn\n")
    assert result.count("ip nat settings pap") == 1
    assert parse("iosxe", result) == model
    checked = check_device("iosxe", text, readback=result)
    assert not checked.candidate.unresolved
    assert (
        "iosxe-bulk-port-allocation-capacity-and-mapping-review-required"
        in checked.candidate.issues
    )
    assert "iosxe-bulk-port-allocation-cgn-mode-unspecified" not in checked.candidate.issues
    assert "iosxe-nat-logging-destination-and-data-review-required" in checked.candidate.issues
    assert not checked.passed_offline_checks
    with pytest.raises(ConfigError, match="interface overload"):
        parse(
            "iosxe",
            text.replace(
                "list 10 pool LAB-PUBLIC", "list 10 interface GigabitEthernet0/0/1 overload"
            ),
        )


@pytest.mark.parametrize("last", [100, 101, 103])
def test_static_translation_cannot_overlap_active_bulk_pool(last):
    from opennv_rosetta import parse

    text = pool_example()
    static = f"ip nat inside source static 192.0.2.30 198.51.100.{last}\n"
    with pytest.raises(ConfigError, match="overlaps"):
        parse("iosxe", text + static)
    parse("iosxe", text + static.replace(f".{last}\n", ".104\n"))
    parse("iosxe", text.replace("ip nat inside source list 10 pool LAB-PUBLIC", "") + static)


def test_static_block_must_not_contain_a_bulk_pool_in_its_interior():
    from opennv_rosetta import parse

    rule = "ip nat inside source static network 192.0.2.0 198.51.100.96 /28\n"
    with pytest.raises(ConfigError, match="overlaps"):
        parse("iosxe", pool_example() + rule)
    parse("iosxe", pool_example() + rule.replace(".96 /28", ".112 /28"))
