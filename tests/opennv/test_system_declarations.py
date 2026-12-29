"""Check device-level policy, dependency resolution and overlay behavior."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.references import check_references
from tools.provisioning_vectors import vectors


def example(profile, case_id):
    return dict(vectors(profile, lambda identifier, native, **_: (identifier, native + "\n")))[
        case_id
    ]


def deps(profile, native):
    result = check_device(profile, native)
    assert result.candidate.round_trip and not result.passed_offline_checks
    model = parse(profile, native)
    assert parse(profile, translate(profile, model)) == model
    return {r.code for r in check_references(model)}


@pytest.mark.parametrize(
    "profile,identifier,dependency,prerequisite",
    [
        ("iosxe", "hostapp-management", "iosxe-hosting-iox-service", "iox\n"),
        ("nxos", "hostapp-bridge-8", "nxos-hosting-bridge-vrf", "vrf context LAB\n"),
        (
            "eos",
            "eventreg-link",
            "eos-event-handler-ethernet",
            "interface Ethernet4\n description LAB\n",
        ),
    ],
)
def test_declared_prerequisite_resolves_only_the_reference(
    profile, identifier, dependency, prerequisite
):
    native = example(profile, identifier)
    assert deps(profile, native) == {dependency}
    assert deps(profile, prerequisite + native) == set()
    assert check_device(profile, prerequisite + native).candidate.issues


@pytest.mark.parametrize(
    "addr,mask,overlap",
    [
        ("192.0.2.4", "255.255.255.254", True),
        ("192.0.2.1", "255.255.255.0", True),
        ("192.0.2.1", "255.255.255.252", False),
    ],
)
def test_appmgr_peers_cannot_overlap_a_declared_ipv4_network(addr, mask, overlap):
    native = (
        f"interface TenGigE0/0/0/1\n ipv4 address {addr} {mask}\n"
        " ipv6 address 2001:db8::1/64\n" + example("iosxr", "hostapp-peer-pair")
    )
    expected = {"iosxr-appmgr-peer-network-available"} if overlap else set()
    assert deps("iosxr", native) == expected


def test_external_eem_and_nfs_state_is_never_inferred():
    assert deps("iosxr", example("iosxr", "eventreg-monitor")) == {
        "iosxr-eem-external-policy-file",
        "iosxr-eem-external-user-authorization",
    }
    assert deps("eos", example("eos", "filesvc-crash")) == {
        "eos-nfs-crash-directory",
        "eos-nfs-crash-external-export",
    }
    assert deps("eos", example("eos", "filesvc-all")) == {
        f"eos-nfs-{target}-external-export" for target in ("crash", "file", "flash")
    }


def test_boot_handler_timing_is_explicit_and_not_portable():
    native = example("eos", "eventreg-boot")
    assert (
        "eos-onboot-also-triggers-on-configuration-exit"
        in check_device("eos", native).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("iosxr", parse("eos", native))


@pytest.mark.parametrize(
    "profile,label,fields,old,new",
    [
        (
            "eos",
            "eventreg-link",
            ("event-registration", "event-handler"),
            "LAB-EVENT",
            "WAN-STATUS",
        ),
        (
            "iosxr",
            "eventreg-monitor",
            ("event-registration", "eem-policy"),
            "monitor.tcl",
            "peer.tcl",
        ),
        (
            "iosxe",
            "hostapp-management",
            ("cisco-app-hosting", "application"),
            "LAB-APP",
            "LAB-OTHER",
        ),
    ],
)
def test_profile_bound_subtrees_require_review_as_a_unit(profile, label, fields, old, new):
    one = example(profile, label)
    running = parse(profile, one)
    candidate = parse(profile, one.replace(old, new))
    group, rows = fields
    with pytest.raises(ConfigError, match=f"Review changes to {group} as a unit"):
        merge(candidate, running)
    assert merge(running, running) == running
    combined = parse(profile, one + one.replace(old, new))
    assert len(combined[ROOT][group][rows]) == 2
    assert parse(profile, translate(profile, combined)) == combined
    assert len(running[ROOT][group][rows]) == 1


@pytest.mark.parametrize(
    "profile,native",
    [
        ("eos", "event-handler WATCH\n action bash echo LAB extra\n trigger onboot\n"),
        ("eos", "management file-systems\n nfs crash: /exports/../crash\n"),
        ("iosxr", "event manager policy /tmp/demo.tcl username TEST type user\n"),
        ("iosxe", "app-hosting appid LAB-APP\n app-vnic management guest-interface 1\n"),
        ("iosxe_sdwan", "app-hosting appid LAB-APP\n app-vnic management guest-interface 0\n"),
    ],
)
def test_reject_operations_and_wrong_profiles(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "platform,identifier,field,bad",
    [
        ("iosxr", "hostapp-peer-pair", "memory-limit-percent", None),
        ("iosxr", "hostapp-peer-pair", "memory-limit-percent", True),
        ("iosxe", "hostapp-address", "netmask", "0.0.0.255"),
        ("iosxe", "hostapp-address", "netmask", 24),
        ("nxos", "hostapp-bridge-8", "default-gateway", "invalid"),
        ("nxos", "hostapp-bridge-8", "default-gateway", 3221225985),
        ("nxos", "hostapp-bridge-8", "default-gateway", None),
    ],
)
def test_hosting_model_rejection_uses_the_public_error_type(platform, identifier, field, bad):
    from opennv_rosetta import cisco_app_hosting as hosting

    model = parse(platform, example(platform, identifier))
    guest = model[ROOT]["cisco-app-hosting"]
    target = (
        guest
        if platform == "iosxr"
        else guest["application"][0]["vnic" if platform == "nxos" else "management-vnic"]
    )
    target[field] = bad
    with pytest.raises(ConfigError):
        hosting.validate(guest)
    with pytest.raises(ConfigError):
        hosting.render(platform, guest)
    with pytest.raises(ConfigError):
        translate(platform, model)


@pytest.mark.parametrize(
    "platform,native",
    [
        ("nxos", "feature app-hosting\napp-hosting appid lab.example\n"),
        (
            "iosxe",
            "app-hosting appid LAB-APP\n app-vnic management guest-interface " + "0" * 5000 + "\n",
        ),
        ("iosxr", "appmgr\n peer active 192.0.2.5 0.0.0.3\n peer standby 192.0.2.6/30\n"),
    ],
)
def test_no_ambiguous_app_id_interface_or_inverse_mask(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)
