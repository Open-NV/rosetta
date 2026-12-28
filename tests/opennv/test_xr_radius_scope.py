"""Public API checks for IOS XR global and group-private RADIUS endpoints."""

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate


def test_global_endpoint_references_require_prior_exact_port_pair_and_round_trip():
    native = (
        "radius-server host 192.0.2.70 auth-port 1812 acct-port 1813\n"
        "aaa group server radius AUTH\n"
        " server 192.0.2.70 auth-port 1812 acct-port 1813\n"
        "aaa group server radius ACCOUNTING\n"
        " server 192.0.2.70 auth-port 1812 acct-port 1813\n"
    )
    model = parse("iosxr", native)
    rendered = translate("iosxr", model)
    assert "server 192.0.2.70 auth-port 1812 acct-port 1813" in rendered
    assert "server-private" not in rendered
    result = check_device("iosxr", native, readback=rendered)
    assert result.comparison == "equivalent-model"
    assert not result.candidate.unresolved and not result.readback.unresolved


@pytest.mark.parametrize(
    "native",
    [
        # A global host must exist before it can be referenced.
        "aaa group server radius G\n server 192.0.2.71\n",
        # Explicit group ports do not resolve to a global endpoint with omitted ports.
        "radius-server host 192.0.2.72\naaa group server radius G\n server 192.0.2.72 auth-port 1812 acct-port 1813\n",
        # Omitted member ports do not silently match a port-qualified global host.
        "radius-server host 192.0.2.73 auth-port 1812 acct-port 1813\naaa group server radius G\n server 192.0.2.73\n",
        # A partial pair must also match exactly; omitted acct-port is not inferred.
        "radius-server host 192.0.2.74 auth-port 1812 acct-port 1813\naaa group server radius G\n server 192.0.2.74 auth-port 1812\n",
    ],
)
def test_global_group_references_reject_missing_or_nonmatching_endpoint(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_same_address_global_and_private_endpoints_keep_independent_ports_and_scope():
    native = (
        "radius-server host 192.0.2.75 auth-port 1812 acct-port 1813\n"
        "aaa group server radius SHARED\n"
        " server 192.0.2.75 auth-port 1812 acct-port 1813\n"
        "aaa group server radius PRIVATE\n"
        " server-private 192.0.2.75 auth-port 2812 acct-port 2813 timeout 8 retransmit 4\n"
        " vrf CUSTOMER-A\n"
    )
    model = parse("iosxr", native)
    rendered = translate("iosxr", model)
    assert "server 192.0.2.75 auth-port 1812 acct-port 1813" in rendered
    assert (
        "server-private 192.0.2.75 auth-port 2812 acct-port 2813 timeout 8 retransmit 4" in rendered
    )
    assert rendered.index("aaa group server radius SHARED") < rendered.index(
        "aaa group server radius PRIVATE"
    )
    assert parse("iosxr", rendered) == model
    report = check_device("iosxr", native, readback=rendered, implicit_vrfs=("CUSTOMER-A",))
    assert report.comparison == "equivalent-model"
    assert not report.candidate.unresolved and not report.readback.unresolved


def test_private_group_vrf_reference_resolves_only_when_declared_or_explicitly_implicit():
    native = (
        "aaa group server radius PRIVATE\n"
        " server-private 192.0.2.76 auth-port 1812 acct-port 1813\n"
        " vrf CUSTOMER-B\n"
    )
    unresolved = check_device("iosxr", native)
    assert {row.code for row in unresolved.candidate.unresolved} == {"aaa-xr-radius-group-vrf"}
    resolved = check_device("iosxr", native, implicit_vrfs=("CUSTOMER-B",))
    assert not resolved.candidate.unresolved
    assert resolved.comparison == "not-requested"


def test_private_group_only_does_not_satisfy_global_radius_method_reference():
    native = (
        "aaa group server radius PRIVATE\n"
        " server-private 192.0.2.77 auth-port 1812 acct-port 1813\n"
        " vrf CUSTOMER-C\n"
        "aaa authentication login default group radius\n"
    )
    result = check_device("iosxr", native, readback=native, implicit_vrfs=("CUSTOMER-C",))
    assert result.comparison == "identical"
    assert "aaa-radius-servers" in {row.code for row in result.candidate.unresolved}


def test_same_global_address_can_have_multiple_distinct_explicit_port_pairs():
    native = (
        "radius-server host 192.0.2.78 auth-port 1812 acct-port 1813\n"
        "radius-server host 192.0.2.78 auth-port 2812 acct-port 2813\n"
        "aaa group server radius FIRST\n"
        " server 192.0.2.78 auth-port 1812 acct-port 1813\n"
        "aaa group server radius SECOND\n"
        " server 192.0.2.78 auth-port 2812 acct-port 2813\n"
    )
    model = parse("iosxr", native)
    rendered = translate("iosxr", model)
    assert rendered.index(
        "radius-server host 192.0.2.78 auth-port 1812 acct-port 1813"
    ) < rendered.index("radius-server host 192.0.2.78 auth-port 2812 acct-port 2813")
    assert parse("iosxr", rendered) == model


@pytest.mark.parametrize(
    "native",
    [
        "radius-server host 192.0.2.79 auth-port 1812 acct-port 1813\nradius-server host 192.0.2.79 auth-port 1812 acct-port 1813\n",
        "aaa group server radius G\n server-private 192.0.2.80 auth-port 1812 acct-port 1813\n server-private 192.0.2.80 auth-port 1812 acct-port 1813\n",
        "aaa group server radius G\n server-private 192.0.2.80 timeout 0\n",
        "aaa group server radius G\n server-private 192.0.2.80 timeout 1001\n",
        "aaa group server radius G\n server-private 192.0.2.80 retransmit 0\n",
        "aaa group server radius G\n server-private 192.0.2.80 retransmit 101\n",
        "aaa group server radius G\n server-private 192.0.2.80 auth-port 65536\n",
        "aaa group server radius G\n server-private 192.0.2.80 key PRIVATE-SECRET\n",
        "aaa group server radius G\n server-private 192.0.2.80\n vrf BLUE\n vrf RED\n",
    ],
)
def test_invalid_duplicate_range_or_secret_native_is_rejected(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_scoped_xr_radius_model_is_rejected_by_other_profiles():
    model = parse(
        "iosxr",
        "aaa group server radius PRIVATE\n"
        " server-private 192.0.2.81 auth-port 1812 acct-port 1813 timeout 5\n"
        " vrf CUSTOMER-D\n",
    )
    with pytest.raises(ConfigError):
        translate("nxos", model)


def test_xr_implicit_port_pair_only_resolves_within_its_native_profile():
    text = (
        "radius-server host 192.0.2.91\n"
        "aaa group server radius MGMT\n server 192.0.2.91 auth-port 1645 acct-port 1646\n"
    )
    model = parse("iosxr", text)
    output = translate("iosxr", model)
    assert output.splitlines()[0] == "radius-server host 192.0.2.91"
    assert parse("iosxr", output) == model
    with pytest.raises(ConfigError):
        parse("iosxr", "radius-server host 192.0.2.91 auth-port 1645 acct-port 1646\n" + text)


def test_xr_disabled_authentication_cannot_satisfy_login_dependencies():
    group = (
        "aaa group server radius TRACE\n"
        " server-private 192.0.2.92 auth-port 0 acct-port 1813\n"
        "aaa authentication login default group TRACE\n"
    )
    report = check_device("iosxr", group)
    assert {item.code for item in report.candidate.unresolved} == {"aaa-xr-radius-login-disabled"}
    global_host = "radius-server host 192.0.2.92 auth-port 0 acct-port 1813\naaa authentication login default group radius\n"
    report = check_device("iosxr", global_host)
    assert {item.code for item in report.candidate.unresolved} == {"aaa-radius-servers"}
    assert "auth-port 0" in translate("iosxr", parse("iosxr", global_host))


def test_xr_disjoint_group_scope_and_global_defaults():
    text = (
        "aaa group server radius RG1\n server-private 192.0.2.91 timeout 1000 retransmit 100\n"
        " vrf RED\naaa group server radius RG2\n server-private 192.0.2.91 timeout 1 retransmit 1\n"
        " vrf BLUE\n"
    )
    model = parse("iosxr", text)
    output = translate("iosxr", model)
    assert output.count("server-private 192.0.2.91") == 2 and "radius-server host" not in output
    assert parse("iosxr", output) == model
    report = check_device("iosxr", text, implicit_vrfs=("RED", "BLUE"))
    assert not report.candidate.unresolved
    assert "aaa-external-credentials-review-required" in report.candidate.issues


@pytest.mark.parametrize(
    "change",
    [
        {"scope": "unknown"},
        {"address": "192.0.2.72"},
        {"timeout": 1},
        {"key": "omit"},
        {"position": 2},
        {"auth-port": True},
        {"accounting-port": 1813.0},
        {"retransmit": 0},
    ],
)
def test_xr_global_member_model_corruption_fails_closed(change):
    from opennv_rosetta import ROOT

    text = "radius-server host 192.0.2.71 auth-port 1812 acct-port 1813\naaa group server radius LAB\n server 192.0.2.71 auth-port 1812 acct-port 1813\n"
    model = parse("iosxr", text)
    model[ROOT]["aaa-servers"]["xr-radius"]["radius-group"][0]["radius-member"][0].update(change)
    with pytest.raises(ConfigError):
        translate("iosxr", model)
