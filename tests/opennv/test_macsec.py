import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate


@pytest.mark.parametrize(
    ("os", "header", "value"),
    [
        ("nxos", "macsec policy P", "window-size 596000001"),
        ("iosxr", "macsec-policy P", "window-size 1025"),
        ("iosxr", "macsec-policy P", "key-server-priority 256"),
        ("iosxe", "mka policy P", "key-server priority 256"),
        ("iosxe", "mka policy P", "security-policy must-secure"),
        ("ios", "mka policy P", "key-server priority 20"),
        ("iosxe_sdwan", "mka policy P", "key-server priority 256"),
        ("nxos", "macsec policy P", "security-policy never-secure"),
        ("nxos", "macsec policy P", "cipher-suite GCM-AES-512"),
        ("nxos", "macsec policy P", "cipher-suite enforce-peer GCM-AES-128 GCM-AES-128"),
        (
            "nxos",
            "macsec policy P",
            "cipher-suite GCM-AES-128\n cipher-suite enforce-peer GCM-AES-256",
        ),
        ("eos", "mac security\n profile P", " cipher aes256-gcm"),
        ("eos", "profile P", "cipher aes256-gcm-xpn"),
        ("nxos", "macsec policy P", "security-policy must-secure\n security-policy should-secure"),
        ("nxos", "macsec policy P", "key-octet-string LAB_PRIVATE_VALUE"),
        ("eos", "mac security\n profile P", " key LAB_PRIVATE_VALUE"),
        ("iosxe", "mka policy P", "key-string LAB_PRIVATE_VALUE"),
    ],
)
def test_policy_rejection(os, header, value):
    with pytest.raises(ConfigError) as exc:
        parse(os, f"{header}\n {value}")
    assert "LAB_PRIVATE_VALUE" not in str(exc.value)


def test_policy_merge_and_cross_target_order():
    partial = parse("nxos", "macsec policy P\n window-size 0\n key-server-priority 0")
    base = parse(
        "iosxr",
        "macsec-policy P\n security-policy must-secure\n window-size 64\nmacsec-policy Q\n window-size 12",
    )
    candidate = merge(partial, base)
    cfg = candidate[ROOT]["macsec"]["policy"]
    assert len(cfg) == 2
    assert cfg[0]["config"] == {
        "name": "P",
        "security-policy": "must-secure",
        "replay-window": 0,
        "key-server-priority": 0,
    }
    assert cfg[1]["config"] == {"name": "Q", "replay-window": 12}
    for target in ("iosxr", "nxos"):
        assert parse(target, translate(target, candidate)) == candidate


@pytest.mark.parametrize("target", ["ios", "iosxe_sdwan", "iosxe", "eos", "vyos", "sonic", "iosxr"])
def test_no_loss_of_peer_constraints(target):
    cfg = parse("nxos", "macsec policy P\n cipher-suite enforce-peer GCM-AES-256 GCM-AES-128")
    with pytest.raises(ConfigError):
        translate(target, cfg)


def test_reject_replay_window_on_smaller_target():
    with pytest.raises(ConfigError):
        translate("iosxr", parse("nxos", "macsec policy P\n window-size 2048"))


def test_profile_attached_after_policy_definition():
    fragments = "mac security\n profile A\n  cipher aes128-gcm-xpn\n  mka key-server priority 0\n profile B\n  cipher aes256-gcm-xpn\ninterface Ethernet3\n mac security profile B"
    candidate = parse("eos", fragments)
    assert [x["name"] for x in candidate[ROOT]["macsec"]["policy"]] == ["A", "B"]
    assert translate("eos", candidate).index("profile B") < translate("eos", candidate).index(
        "interface Ethernet3"
    )


@pytest.mark.parametrize("target", ["iosxe", "nxos", "iosxr", "eos"])
def test_cross_target_explicit_priority_and_xpn(target):
    cfg = parse(
        "eos", "mac security\n profile M\n  cipher aes256-gcm-xpn\n  mka key-server priority 10"
    )
    assert parse(target, translate(target, cfg)) == cfg


def test_merge_interface_reference_is_a_scalar_not_a_policy_list():
    before = parse("eos", "interface Ethernet1\n mac security profile FIRST")
    after = parse("eos", "interface Ethernet1\n mac security profile NEXT")
    assert merge(after, before) == after


@pytest.mark.parametrize(
    "field",
    [
        "delay-protection",
        "confidentiality-offset",
        "include-icv-indicator",
        "use-updated-eth-header",
    ],
)
@pytest.mark.parametrize("enabled", [False, True])
def test_managed_explicit_policy_flags(field, enabled):
    command = field if enabled else "no " + field
    native = "mka policy SITE\n " + command
    doc = parse("iosxe_sdwan", native)
    assert doc[ROOT]["macsec"]["policy"][0]["config"][field] is enabled
    assert command in translate("iosxe_sdwan", doc)
    with pytest.raises(ConfigError):
        translate("iosxe", doc)


@pytest.mark.parametrize("n", [30, 300, 65535])
def test_managed_rekey_interval(n):
    doc = parse("iosxe_sdwan", f"mka policy EDGE\n sak-rekey interval {n}")
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", doc)) == doc


@pytest.mark.parametrize(
    "cfg",
    [
        "mka policy EDGE\n sak-rekey interval 29",
        "mka policy EDGE\n sak-rekey interval 65536",
        "mka policy EDGE\n include-icv-indicator\n no include-icv-indicator",
        "interface GigabitEthernet0/0/1\n macsec replay-protection window-size 4294967296",
        "interface GigabitEthernet0/0/1.10\n macsec access-control must-secure",
        "interface GigabitEthernet0/0/1\n mka pre-shared-key key-chain LAB fallback-key-chain LAB",
        "interface GigabitEthernet0/0/1\n macsec network-link",
        "interface GigabitEthernet0/0/1\n mka pre-shared-key key-chain LAB key-string TEST",
        "interface GigabitEthernet0/0/1\n macsec access-control unknown",
    ],
)
def test_managed_limits_and_scope(cfg):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", cfg)


@pytest.mark.parametrize("n", [0, 10, 4294967295])
def test_managed_interface_window_is_separate_from_policy(n):
    cfg = f"interface GigabitEthernet0/0/1\n macsec replay-protection window-size {n}"
    model = parse("iosxe_sdwan", cfg)
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["managed-macsec"] == {
        "replay-window": n
    }
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize("v", ["should-secure", "must-secure", "must-not-secure"])
def test_classic_linksec_is_a_distinct_policy(v):
    model = parse("ios", f"interface GigabitEthernet1/0/3\n authentication linksec policy {v}")
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["linksec-policy"] == v
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)


def test_qualified_managed_key_server_priority():
    native = "mka policy P\n key-server priority 20"
    model = parse("iosxe_sdwan", native)
    assert model[ROOT]["macsec"]["policy"][0]["config"]["key-server-priority"] == 20
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
