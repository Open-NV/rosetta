"""Local XR file mirroring and global TLS agent configuration only."""

from itertools import product

import pytest

from opennv_rosetta import (
    ConfigError,
    check_device,
    merge,
    parse,
    parse_xr_session,
    translate,
    validate,
)
from opennv_rosetta.model import ROOT
from opennv_rosetta.references import check_references


def session(name="LAB", direction="rx-only", size="", kind="", port=2):
    return (
        f"monitor-session {name} ethernet\n"
        f" destination file{size}{kind}\n"
        f"interface HundredGigE0/0/0/{port}\n"
        f" monitor-session {name} ethernet direction {direction}\n"
    )


@pytest.mark.parametrize(
    "direction,size,kind",
    tuple(
        product(
            ("rx-only", "tx-only", "both"),
            ("", " size 1", " size 1000"),
            ("", " buffer-type linear", " buffer-type circular"),
        )
    ),
)
def test_xr_buffer_preserves_omission_and_direction(direction, size, kind):
    native = session(direction=direction, size=size, kind=kind)
    model = parse("iosxr", native)
    assert not check_references(model)
    row = model[ROOT]["xr-mirroring"]["session"][0]
    assert row["source"][0]["file-direction"] == direction
    assert "destination" not in row
    assert row["file"].get("size-kb") == (int(size.split()[-1]) if size else None)
    assert row["file"].get("buffer-type") == (kind.split()[-1] if kind else None)
    assert parse("iosxr", translate("iosxr", model)) == model
    issues = check_device("iosxr", native).candidate.issues
    assert "mirror-remote-destination-review-required" not in issues
    assert "iosxr-mirror-buffer-capacity-and-retention-review-required" in issues
    assert ("iosxr-mirror-tx-release-and-line-card-review-required" in issues) == (
        direction != "rx-only"
    )


@pytest.mark.parametrize(
    "target",
    [
        "file size 0",
        "file size 01",
        "file size 1001",
        "file size -1",
        "file size 2 size 2",
        "file /tmp/example",
        "file buffer-type rolling",
        "file buffer-type linear size 5",
        "file\n destination interface tunnel-ip10",
        "interface tunnel-ip10\n destination file",
        "file\n destination file",
        "file always-on",
        "file\n match ipv4",
    ],
)
def test_xr_rejects_ambiguous_or_unmodeled_destination(target):
    with pytest.raises(ConfigError):
        parse("iosxr", session().replace("destination file", "destination " + target))


def test_file_schema_and_source_boundaries():
    model = parse("iosxr", session())
    row = model[ROOT]["xr-mirroring"]["session"][0]
    row["destination"] = "tunnel-ip10"
    with pytest.raises(ConfigError):
        validate(model)
    del row["destination"]
    row["source"][0]["receive-only"] = True
    with pytest.raises(ConfigError):
        validate(model)
    row["source"][0].pop("receive-only")
    row["file"]["size-kb"] = True
    with pytest.raises(ConfigError):
        validate(model)


def test_file_reconfiguration_is_never_silently_merged():
    with pytest.raises(ConfigError):
        merge(parse("iosxr", session(size=" size 10")), parse("iosxr", session()))
    with pytest.raises(ConfigError):
        parse("iosxr", session() + session(name="SECOND"))


def test_maximum_file_sessions():
    four = "".join(session(f"LAB{i}", port=i) for i in range(4))
    assert len(parse("iosxr", four)[ROOT]["xr-mirroring"]["session"]) == 4
    with pytest.raises(ConfigError):
        parse("iosxr", four + session("EXTRA", port=4))


def test_maximum_session_source_ports():
    ports = "".join(
        f"interface HundredGigE0/0/{i // 32}/{i % 32}\n monitor-session LAB ethernet direction rx-only\n"
        for i in range(100)
    )
    text = "monitor-session LAB ethernet\n destination file\n" + ports
    assert len(parse("iosxr", text)[ROOT]["xr-mirroring"]["session"][0]["source"]) == 100
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            text
            + "interface HundredGigE0/0/9/0\n monitor-session LAB ethernet direction tx-only\n",
        )


@pytest.mark.parametrize(
    "port,mutual,cert", tuple(product((None, 0, 57400, 65535), (False, True), (False, True)))
)
def test_global_grpc_tls_does_not_conflate_peer_trust_and_certificate_auth(port, mutual, cert):
    source = "grpc\n tlsv1-disable\n"
    if port is not None:
        source += f" port {port}\n"
    if mutual:
        source += " tls-mutual\n"
    if cert:
        source += " certificate-authentication\n"
    if cert and not mutual:
        with pytest.raises(ConfigError):
            parse("iosxr", source)
        return
    model = parse("iosxr", source)
    assert parse("iosxr", translate("iosxr", model)) == model
    assert parse_xr_session(source + "commit\n").candidate == model
    agent = model[ROOT]["telemetry"]["gnmi"]
    assert agent.get("port") == port
    assert ("certificate-authentication" in agent) == cert
    issues = check_device("iosxr", source).candidate.issues
    assert "iosxr-grpc-certificate-trust-and-authorization-review-required" in issues
    assert ("iosxr-grpc-effective-listener-unverified" in issues) == (not port)
    assert ("iosxr-grpc-mutual-authentication-not-explicit" in issues) == (not mutual)


@pytest.mark.parametrize(
    "command",
    [
        "port 65536",
        "port -1",
        "port 057400",
        "tls-mutual",
        "no-tls",
        "credential SECRET",
        "port 1\n port 2",
        "service-layer",
        "tls-trustpoint OTHER",
        "server OTHER\n  services gNMI\n  port 57400\n  vrf MGMT",
    ],
)
def test_xr_unsupported_mixed_or_duplicate_grpc_controls(command):
    with pytest.raises(ConfigError):
        parse("iosxr", "grpc\n tls-mutual\n " + command + "\n")


@pytest.mark.parametrize("profile", ["ios", "nxos", "eos", "iosxe", "iosxe_sdwan"])
def test_agent_tls_flags_are_profile_specific(profile):
    with pytest.raises(ConfigError):
        parse(profile, "grpc\n tls-mutual\n")
