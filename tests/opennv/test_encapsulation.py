import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate


def first_interface(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr"])
def test_subinterface_index_does_not_predict_wire_tag(platform):
    base = "interface Ethernet1.789\n "
    prefix = "encapsulation dot1q " + ("vlan " if platform == "eos" else "")
    tagged = parse(platform, base + prefix + "123")
    assert first_interface(tagged)["dot1q"] == {"outer-id": 123}
    assert "dot1q" not in first_interface(parse(platform, base + "description only"))
    with pytest.raises(ConfigError):
        parse(platform, base + prefix + "123\n " + prefix + "456")
    for wrong in ("0", "4095", "4096", "any", "-1", "20,30"):
        with pytest.raises(ConfigError):
            parse(platform, base + prefix + wrong)


def test_xr_legacy_form_stays_distinct():
    base = "interface GigabitEthernet0/0/0/1.2\n "
    old = parse("iosxr", base + "dot1q vlan 120")
    new = parse("iosxr", base + "encapsulation dot1q 120")
    assert old != new
    assert "dot1q vlan 120" in translate("iosxr", old)
    assert "encapsulation dot1q 120" in translate("iosxr", new)
    with pytest.raises(ConfigError):
        translate("iosxe", old)


@pytest.mark.parametrize("suffix", ["native", "second-dot1q 7"])
def test_tag_variations_require_explicit_target_capability(suffix):
    model = parse("iosxe", "interface GigabitEthernet1.2\n encapsulation dot1Q 120 " + suffix)
    for target in ("nxos", "eos", "iosxr", "iosxe_sdwan", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(target, model)
    first_interface(model)["dot1q"].update({"inner-id": 8, "native": True})
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "platform,native",
    [
        ("ios", "interface GigabitEthernet1\n encapsulation dot1Q 7"),
        ("ios", "interface Vlan1.2\n encapsulation dot1Q 7"),
        ("iosxe", "interface GigabitEthernet1.3\n encapsulation dot1Q 7 second-dot1q 0"),
        ("iosxe", "interface GigabitEthernet1.3\n encapsulation dot1Q 7 second-dot1q 4095"),
        ("iosxe", "interface GigabitEthernet1.3\n encapsulation dot1Q 7 second-dot1q 1-2"),
        ("nxos", "interface Ethernet1/1.2\n encapsulation dot1Q 21\n switchport mode access"),
        ("eos", "interface Ethernet1.2\n encapsulation dot1Q 7"),
        ("vyos", "set interfaces ethernet eth1 vif 07 address 192.0.2.7/24"),
        ("vyos", "set interfaces ethernet eth1 vif 4095 disable"),
        ("vyos", "set interfaces loopback lo vif 2 description bad"),
    ],
)
def test_refuse_wrong_mode_or_unsupported_encapsulation(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_vyos_vif_multi_command_and_conflicting_tag():
    model = parse(
        "vyos",
        "set interfaces ethernet eth2 vif 120\nset interfaces ethernet eth2 vif 120 address 192.0.2.5/24\nset interfaces ethernet eth2 vif 120 disable",
    )
    cfg = first_interface(model)
    assert cfg["name"] == "eth2.120"
    assert cfg["dot1q"] == {"outer-id": 120}
    assert not cfg["enabled"]
    assert parse("vyos", translate("vyos", model)) == model
    cfg["dot1q"]["outer-id"] = 121
    with pytest.raises(ConfigError):
        translate("vyos", model)


@pytest.mark.parametrize(
    "encap",
    ["dot1q 111 second-dot1q 12", "dot1ad 111 second-dot1q 99", "dot1q 111 second-dot1q 70-100"],
)
@pytest.mark.parametrize("parent", ["Bundle-Ether20", "TenGigE0/0/0/3"])
def test_xr_routed_pair_roundtrip_is_profile_bound(encap, parent):
    from opennv_rosetta import check_device

    fragment = f"interface {parent}.400\n encapsulation {encap}\n ipv4 address 192.0.2.1/30\n"
    model = parse("iosxr", fragment)
    assert first_interface(model)["dot1q"]["xr-outer-tag"] == encap.split()[0]
    assert parse("iosxr", translate("iosxr", model)) == model
    assert (
        "xr-routed-qinq-platform-and-tag-review-required"
        in check_device("iosxr", fragment).candidate.issues
    )
    for other in ("iosxe", "ios", "iosxe_sdwan", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(other, model)


@pytest.mark.parametrize(
    "encap",
    [
        "dot1q 111 second-dot1q 70-70",
        "dot1q 111 second-dot1q 88-70",
        "dot1q 111 second-dot1q 88-4095",
        "dot1q 111 second-dot1q 0",
        "dot1ad 111 second-dot1q 1-10",
        "dot1q 111 second-dot1q 99\n vrf OTHER",
    ],
)
def test_xr_routed_pair_rejects_invalid_or_unmodeled_forms(encap):
    with pytest.raises(ConfigError):
        parse("iosxr", "interface TenGigE0/0/0/1.7\n encapsulation " + encap + "\n")


@pytest.mark.parametrize(
    "duplicate",
    [
        "dot1q 100",
        "dot1q 100 second-dot1q 200",
        "dot1q 100 second-dot1q 220-225",
        "dot1q 100 second-dot1q 300-350",
    ],
)
def test_xr_reject_ambiguous_double_tag_services(duplicate):
    one = "interface TenGigE0/0/0/1.1\n encapsulation dot1q 100 second-dot1q 200-300\n"
    with pytest.raises(ConfigError):
        parse("iosxr", one + "interface TenGigE0/0/0/1.2\n encapsulation " + duplicate + "\n")
    for permitted in [
        "dot1q 100 second-dot1q 199",
        "dot1q 100 second-dot1q 301",
        "dot1ad 100 second-dot1q 250",
    ]:
        parse("iosxr", one + "interface TenGigE0/0/0/1.2\n encapsulation " + permitted + "\n")
