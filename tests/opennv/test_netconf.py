import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.netconf import render, validate
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def test_eos_management_contexts_do_not_imply_running_services():
    native = "management api netconf\nmanagement api restconf\n"
    candidate = parse("eos", native)
    assert candidate[ROOT]["management-apis"] == {
        "profile": "eos",
        "eos-netconf-context": True,
        "eos-restconf-context": True,
    }
    assert translate("eos", candidate) == native


def test_eos_https_eapi_uses_existing_tls_projection():
    native = "management api http-commands\n   protocol https certificate\n   no shutdown\n"
    candidate = parse("eos", native)
    assert candidate[ROOT]["trust-profiles"] == {
        "profile": "eos",
        "http-commands": {"request-client-certificate": True, "enabled": True},
    }
    assert "protocol https certificate" in translate("eos", candidate)


def test_eos_netconf_vrf_child_is_unverified_and_rejected():
    with pytest.raises(ConfigError):
        parse("eos", "management api netconf\n   vrf MGMT-LAB\n")
    with pytest.raises(ConfigError):
        parse("eos", "management api restconf\n   vrf MGMT-LAB\n")


def test_nxos_netconf_and_https_restconf_round_trip():
    native = "feature netconf\nfeature nxapi\nnxapi https port 443\nfeature restconf\n"
    candidate = parse("nxos", native)
    assert candidate[ROOT]["management-apis"] == {
        "profile": "nxos",
        "netconf-enabled": True,
        "nxapi-https-port": 443,
        "restconf-enabled": True,
    }
    assert candidate[ROOT]["system"]["config"]["nxos-feature"] == ["nxapi"]
    rendered = translate("nxos", candidate)
    assert rendered.count("feature nxapi") == 1
    assert parse("nxos", rendered) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "feature restconf\n",
        "feature nxapi\nfeature restconf\n",
        "feature nxapi\nnxapi http port 80\n",
    ],
)
def test_nxos_restconf_requires_tls_and_http_form_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_iosxr_netconf_requires_agent_and_ssh_server_scope():
    native = "netconf-yang agent ssh\nssh server netconf vrf LAB-MGMT\n"
    candidate = parse("iosxr", native)
    assert candidate[ROOT]["management-apis"] == {
        "profile": "iosxr",
        "xr-agent-ssh-enabled": True,
        "xr-ssh-server-enabled": True,
        "xr-netconf-vrf": "LAB-MGMT",
    }
    assert translate("iosxr", candidate) == native
    with pytest.raises(ConfigError):
        parse("iosxr", "netconf-yang agent ssh\n")
    with pytest.raises(ConfigError):
        parse("iosxr", "ssh server netconf vrf LAB-MGMT\n")


def test_managed_xe_accounting_is_not_transport_enablement():
    native = "system\n aaa netconf-accounting LAB-ACCOUNT\n"
    candidate = parse("iosxe_sdwan", native)
    assert candidate[ROOT]["management-apis"] == {
        "profile": "iosxe_sdwan",
        "netconf-accounting-method-list": "LAB-ACCOUNT",
    }
    assert "aaa netconf-accounting LAB-ACCOUNT" in translate("iosxe_sdwan", candidate)
    assert "netconf-enabled" not in candidate[ROOT]["management-apis"]


def test_explicit_disabled_leaf_is_not_silently_dropped():
    with pytest.raises(ConfigError):
        validate({"profile": "eos", "netconf-enabled": False})


def test_cross_profile_and_unmodeled_fields_fail_closed():
    data = {"profile": "nxos", "netconf-enabled": True}
    validate(data)
    with pytest.raises(ConfigError):
        render("eos", data)
    with pytest.raises(ConfigError):
        validate({"profile": "nxos", "netconf-enabled": True, "username": "operator"})
    with pytest.raises(ConfigError):
        validate({"profile": ["nxos"], "netconf-enabled": True})
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxr",
                "xr-agent-ssh-enabled": True,
                "xr-ssh-server-enabled": True,
                "xr-netconf-vrf": 12,
            }
        )


def test_duplicate_api_declarations_are_rejected():
    with pytest.raises(ConfigError):
        parse("nxos", "feature netconf\nfeature netconf\n")
    with pytest.raises(ConfigError):
        parse("eos", "management api netconf\nmanagement api netconf\n")


def test_old_nxapi_service_settings_retain_one_feature_with_or_without_port():
    for extras in ("", "nxapi https port 443\n"):
        text = "feature nxapi\nnxapi certificate sudi\nnxapi ssl protocols TLSv1.2\n" + extras
        candidate = parse("nxos", text)
        assert candidate[ROOT]["system"]["config"]["nxos-feature"] == ["nxapi"]
        assert ("management-apis" in candidate[ROOT]) == bool(extras)
        rendered = translate("nxos", candidate)
        assert rendered.count("feature nxapi") == 1
        assert parse("nxos", rendered) == candidate
    with pytest.raises(ConfigError):
        parse("nxos", "nxapi https port 443\n")


@pytest.mark.parametrize(
    "api,protocol,port", [("netconf", "ssh", 830), ("restconf", "https", 5900)]
)
def test_eos_transports_are_bound_beneath_their_own_mode(api, protocol, port):
    from opennv_rosetta import check_device

    text = f"management api {api}\n   transport {protocol} LAB\n      port {port}\n"
    candidate = parse("eos", text)
    cfg = candidate[ROOT]["management-apis"]
    assert cfg[f"eos-{api}-{protocol}"] == {"name": "LAB", "port": port}
    assert parse("eos", translate("eos", candidate)) == candidate
    assert "management-api-exposure-review-required" in check_device("eos", text).candidate.issues


def test_eos_vrf_is_on_ssh_transport_only():
    from opennv_rosetta import check_device

    text = "management api netconf\n   transport ssh LAB\n      vrf MGMT-LAB\n      port 830\n"
    candidate = parse("eos", text)
    assert candidate[ROOT]["management-apis"]["eos-netconf-ssh"]["vrf"] == "MGMT-LAB"
    assert parse("eos", translate("eos", candidate)) == candidate
    assert [r.code for r in check_device("eos", text).candidate.unresolved] == ["netconf-ssh-vrf"]
    assert not check_device("eos", text, implicit_vrfs=("MGMT-LAB",)).candidate.unresolved


@pytest.mark.parametrize(
    "command",
    [
        "transport https LAB",
        "transport ssh LAB\n      port 0",
        "transport ssh LAB\n      port 65536",
        "transport ssh LAB\n      port 830\n      port 831",
        "transport ssh LAB\n   transport ssh ALT",
        "transport ssh LAB\n   vrf BAD",
    ],
)
def test_eos_unknown_or_conflicting_bindings_are_not_discarded(command):
    with pytest.raises(ConfigError):
        parse("eos", "management api netconf\n   " + command + "\n")


def test_managed_accounting_uses_existing_system_block():
    from opennv_rosetta import check_device

    native = "system\n host-name EDGE\n site-id 33\n aaa netconf-accounting LAB\n"
    model = parse("iosxe_sdwan", native)
    rendered = translate("iosxe_sdwan", model)
    assert rendered.count("system\n") == 1
    assert parse("iosxe_sdwan", rendered) == model
    assert (
        "netconf-accounting-list-review-required"
        in check_device("iosxe_sdwan", native).candidate.issues
    )
