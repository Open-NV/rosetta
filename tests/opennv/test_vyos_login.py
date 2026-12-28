from __future__ import annotations

import pytest

from opennv_rosetta import check_device, translate
from opennv_rosetta import parse as parse_device
from opennv_rosetta.aaa_servers import from_data
from opennv_rosetta.aaa_servers import parse as parse_aaa
from opennv_rosetta.aaa_servers import render as render_aaa
from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_aaa import issues as aaa_issues


def _radius(
    address: str, *, timeout: int | None = None, priority: int | None = None, disabled: bool = False
) -> str:
    lines = [f"set system login radius server {address} port 1812"]
    if timeout is not None:
        lines.append(f"set system login radius server {address} timeout {timeout}")
    if priority is not None:
        lines.append(f"set system login radius server {address} priority {priority}")
    if disabled:
        lines.append(f"set system login radius server {address} disable")
    return "\n".join(lines) + "\n"


def _tacacs(address: str, *, disabled: bool = False) -> str:
    lines = [f"set system login tacacs server {address} port 49"]
    if disabled:
        lines.append(f"set system login tacacs server {address} disable")
    return "\n".join(lines) + "\n"


def _codes(native: str) -> set[str]:
    return set(check_device("vyos", native).candidate.issues)


@pytest.mark.parametrize("priority", [1, 255])
def test_radius_priority_bounds_round_trip(priority: int) -> None:
    native = _radius("192.0.2.10", priority=priority)
    config = parse_aaa("vyos", native)
    assert config.servers[0].priority == priority
    assert parse_aaa("vyos", render_aaa("vyos", config)) == config


@pytest.mark.parametrize("priority", [0, 256, -1])
def test_radius_priority_rejects_out_of_range_values(priority: int) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", _radius("192.0.2.10", priority=priority))


def test_tacacs_server_priority_is_not_in_the_vyos_endpoint_tree() -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", "set system login tacacs server 192.0.2.10 priority 1\n")
    # The shared YANG server list can represent priority; VyOS translation must
    # reject it because the pinned TACACS+ CLI has no per-server priority leaf.
    data = from_data({"servers": [{"protocol": "tacacs+", "address": "192.0.2.10", "priority": 1}]})
    with pytest.raises(ConfigError):
        render_aaa("vyos", data)


@pytest.mark.parametrize("timeout", [1, 240])
def test_radius_server_timeout_bounds(timeout: int) -> None:
    native = _radius("192.0.2.10", timeout=timeout)
    config = parse_aaa("vyos", native)
    assert config.servers[0].timeout == timeout


@pytest.mark.parametrize("timeout", [0, 241])
def test_radius_server_timeout_rejects_out_of_range(timeout: int) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", _radius("192.0.2.10", timeout=timeout))


@pytest.mark.parametrize("timeout", [1, 240])
def test_tacacs_global_timeout_bounds(timeout: int) -> None:
    native = f"set system login tacacs timeout {timeout}\n"
    config = parse_aaa("vyos", native)
    assert config.vyos_login == {"tacacs-timeout": timeout}
    assert render_aaa("vyos", config) == native


@pytest.mark.parametrize("timeout", [0, 241])
def test_tacacs_global_timeout_rejects_out_of_range(timeout: int) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", f"set system login tacacs timeout {timeout}\n")
    with pytest.raises(ConfigError):
        parse_aaa("vyos", f"set system login tacacs server 192.0.2.10 timeout {timeout}\n")


@pytest.mark.parametrize("mode", ["mandatory", "optional"])
def test_both_backend_security_mode_enums_round_trip(mode: str) -> None:
    native = (
        f"set system login radius security-mode {mode}\n"
        f"set system login tacacs security-mode {mode}\n"
    )
    config = parse_aaa("vyos", native)
    assert config.vyos_login == {
        "radius-security-mode": mode,
        "tacacs-security-mode": mode,
    }
    assert parse_aaa("vyos", render_aaa("vyos", config)) == config


@pytest.mark.parametrize("protocol", ["radius", "tacacs"])
def test_security_mode_rejects_unknown_enum(protocol: str) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", f"set system login {protocol} security-mode required\n")


def test_radius_sources_support_both_families_only_as_a_cross_family_pair() -> None:
    for primary, secondary in (("192.0.2.1", "2001:db8::1"), ("2001:db8::1", "192.0.2.1")):
        native = (
            f"set system login radius source-address {primary}\n"
            f"set system login radius source-address {secondary}\n"
        )
        config = parse_aaa("vyos", native)
        assert config.source_address == primary
        assert config.vyos_login == {"radius-additional-source": secondary}
        assert parse_aaa("vyos", render_aaa("vyos", config)) == config


@pytest.mark.parametrize(
    "native",
    [
        "set system login radius source-address 192.0.2.1\nset system login radius source-address 198.51.100.1\n",
        "set system login radius source-address 2001:db8::1\nset system login radius source-address 2001:db8::2\n",
        "set system login radius source-address fe80::1%eth0\n",
        "set system login radius source-address 192.0.02.1\n",
    ],
)
def test_radius_sources_reject_duplicate_family_or_noncanonical_address(native: str) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", native)


def test_tacacs_server_and_source_are_ipv4_only() -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", _tacacs("2001:db8::10"))
    with pytest.raises(ConfigError):
        parse_aaa("vyos", "set system login tacacs source-address 2001:db8::1\n")


def test_radius_servers_accept_ipv4_and_ipv6_literals() -> None:
    native = _radius("192.0.2.10") + _radius("2001:db8::10")
    config = parse_aaa("vyos", native)
    assert [row.address for row in config.servers] == ["192.0.2.10", "2001:db8::10"]


def test_tacacs_active_server_limit_counts_only_active_endpoints() -> None:
    nine_active = "".join(_tacacs(f"192.0.2.{10 + i}") for i in range(9))
    assert "vyos-aaa-active-server-limit" in _codes(nine_active)

    nine_disabled = "".join(_tacacs(f"192.0.2.{10 + i}", disabled=True) for i in range(9))
    codes = _codes(nine_disabled)
    assert "vyos-aaa-no-active-server" in codes
    assert "vyos-aaa-active-server-limit" not in codes

    eight_active_one_disabled = "".join(_tacacs(f"192.0.2.{10 + i}") for i in range(8))
    eight_active_one_disabled += _tacacs("192.0.2.30", disabled=True)
    assert "vyos-aaa-active-server-limit" not in _codes(eight_active_one_disabled)


def test_radius_timeout_budget_is_inclusive_at_50_and_exceeded_at_51() -> None:
    at_limit = _radius("192.0.2.10", timeout=25) + _radius("192.0.2.11", timeout=25)
    over_limit = _radius("192.0.2.10", timeout=25) + _radius("192.0.2.11", timeout=26)
    assert "vyos-aaa-radius-timeout-budget" not in _codes(at_limit)
    assert "vyos-aaa-radius-timeout-budget" in _codes(over_limit)
    assert "vyos-aaa-radius-timeout-budget" in aaa_issues(parse_aaa("vyos", over_limit).candidate())

    disabled_excluded = _radius("192.0.2.10", timeout=25) + _radius(
        "192.0.2.11", timeout=26, disabled=True
    )
    assert "vyos-aaa-radius-timeout-budget" not in _codes(disabled_excluded)


def test_radius_and_tacacs_backends_are_marked_mutually_exclusive() -> None:
    native = _radius("192.0.2.10") + _tacacs("192.0.2.20")
    codes = _codes(native)
    assert "vyos-aaa-mutually-exclusive-backends" in codes
    assert "vyos-aaa-external-keys-required" in codes


def test_vyos_login_controls_cannot_mix_with_cross_profile_aaa() -> None:
    with pytest.raises(ConfigError):
        from_data({"enabled": True, "vyos_login": {"tacacs-timeout": 5}})
    with pytest.raises(ConfigError):
        from_data(
            {
                "method_lists": [
                    {
                        "profile": "ios",
                        "kind": "authentication-login",
                        "name": "default",
                        "methods": ["local"],
                    }
                ],
                "vyos_login": {"radius-security-mode": "optional"},
            }
        )


@pytest.mark.parametrize(
    "native",
    [
        "set system login radius server 192.0.2.10 key synthetic-not-a-secret\n",
        "set system login tacacs server 192.0.2.10 key synthetic-not-a-secret\n",
        "set system login tacacs server 192.0.2.10 secret synthetic-not-a-secret\n",
    ],
)
def test_native_key_and_secret_material_is_rejected(native: str) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", native)


def test_unknown_vyos_login_controls_and_data_fields_are_rejected() -> None:
    for native in (
        "set system login radius priority 1\n",
        "set system login tacacs accounting enable\n",
        "set system login tacacs server 192.0.2.10 timeout 5\n",
    ):
        with pytest.raises(ConfigError):
            parse_aaa("vyos", native)
    with pytest.raises(ConfigError):
        from_data({"vyos_login": {"tacacs-key": "not-a-key"}})
    with pytest.raises(ConfigError):
        from_data({"vyos_login": {"unknown-control": "optional"}})


@pytest.mark.parametrize(
    "native",
    [
        "set system login radius server\n",
        "set system login tacacs server 192.0.2.10 port 49 extra\n",
        "set system login tacacs security-mode 'mandatory\n",
        "set system login tacacs server 2001:db8::10 port 49\n",
    ],
)
def test_malformed_vyos_candidates_fail_closed(native: str) -> None:
    with pytest.raises(ConfigError):
        parse_aaa("vyos", native)
    with pytest.raises(ConfigError):
        parse_device("vyos", native)


def test_public_yang_projection_native_render_and_device_check_round_trip() -> None:
    native = (
        "set interfaces ethernet eth0 address 192.0.2.1/24\n"
        "set interfaces ethernet eth0 address 2001:db8::1/64\n"
        "set system login radius server 192.0.2.10 timeout 25\n"
        "set system login radius server 2001:db8::10 priority 255\n"
        "set system login radius source-address 192.0.2.1\n"
        "set system login radius source-address 2001:db8::1\n"
        "set system login radius security-mode mandatory\n"
        "set system login tacacs server 192.0.2.20 disable\n"
        "set system login tacacs security-mode optional\n"
        "set system login tacacs timeout 240\n"
        "set system login tacacs source-address 192.0.2.1\n"
    )
    typed = parse_aaa("vyos", native)
    assert parse_aaa("vyos", render_aaa("vyos", typed)) == typed

    yang = parse_device("vyos", native)
    aaa = yang["opennv-rosetta:device"]["aaa-servers"]
    assert aaa["server"] == [
        {"protocol": "radius", "address": "192.0.2.10", "timeout": 25},
        {"protocol": "radius", "address": "2001:db8::10", "priority": 255},
        {"protocol": "tacacs-plus", "address": "192.0.2.20", "disabled": True},
    ]
    assert aaa["source-address"] == "192.0.2.1"
    assert aaa["vyos-login"] == {
        "radius-additional-source": "2001:db8::1",
        "radius-security-mode": "mandatory",
        "tacacs-security-mode": "optional",
        "tacacs-timeout": 240,
        "tacacs-source-address": "192.0.2.1",
    }
    rendered = translate("vyos", yang)
    assert parse_device("vyos", rendered) == yang

    report = check_device("vyos", native, readback=rendered)
    assert report.comparison == "equivalent-model"
    assert report.candidate.round_trip is True
    assert report.readback is not None and report.readback.round_trip is True
    assert "aaa-vyos-source-address" not in {row.code for row in report.candidate.unresolved}
    assert "vyos-aaa-external-keys-required" in report.candidate.issues
