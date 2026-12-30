"""Authenticated settings stay in the VyOS guest, public commands round trip by index."""

from hashlib import sha256
from pathlib import Path

import pytest

from lab.vyos.vpn_policy import probe, report

START = (
    "start "
    + sha256(Path(probe.__file__).read_bytes()).hexdigest()
    + "\nlogin\nshell\nverified\nstarted\n"
)


def trial(monkeypatch, capsys, fail=None):
    monkeypatch.setattr(probe, "isolation", lambda: None)
    monkeypatch.setattr(probe, "setup", lambda stage: ["set pki ignored PRIVATE-CANARY"])
    stage = None

    def shell(lines):
        nonlocal stage
        if lines == ["run show configuration commands"]:
            text = "set system host-name lab\n"
            if not stage:
                return text
            text += "set pki certificate ignored private key PRIVATE-CANARY\n"
            if stage in {"wg", "peer"}:
                text += probe.WG + "private-key PRIVATE-CANARY\n"
                if stage == "peer":
                    text += probe.WG + "peer LAB public-key PRIVATE-CANARY\n"
            for command in reversed(probe.public(stage)):
                text += command + "\n"
            return text
        assert "PRIVATE-CANARY" in "".join(lines)
        matches = [
            name
            for name in probe.GROUPS
            if any(item.startswith(probe.public(name)[-1] + " ||") for item in lines)
        ]
        assert len(matches) == 1
        stage = matches[0]
        if stage == fail:
            return "SET_OK\nCOMMIT_FAILED\nPRIVATE-CANARY\n"
        if stage == "role":
            return 'SET_OK\nCannot specify "tls role" in client-server mode\nCOMMIT_FAILED\n'
        return "SET_OK\nCOMMIT_OK\n"

    monkeypatch.setattr(probe, "shell", shell)
    assert probe.main() == 0
    stdout, stderr = capsys.readouterr()
    assert not stderr and "PRIVATE-CANARY" not in stdout
    markers = stdout.strip().splitlines()
    assert markers.pop(0) == "ROSETTA_STARTED"
    return (
        START
        + "".join(marker.removeprefix("VPN_RESULT ") + "\n" for marker in markers)
        + "exit 0\n"
    )


def test_sanitized_success(monkeypatch, capsys):
    stream = trial(monkeypatch, capsys)
    info, files = report.decode(stream, 0)
    assert info["status"] == "matched" and info["stages"]["role"] == "role-rejected"
    assert len(files) == 8 and "role.set" not in files
    for name, body in files.items():
        assert "PRIVATE-CANARY" not in body
        assert body.splitlines() == list(reversed(probe.public(name[:-4])))
    for invalid in [
        stream + "secret\n",
        stream.replace("0:0", "0:1,0:0", 1),
        stream.replace("wg match", "wg skipped"),
        stream.replace("role role-rejected", "role skipped"),
        stream.replace("push match", "role match"),
        stream.replace("range6 match", "range6 missing"),
        stream.replace("exit 0", "exit 1"),
        stream.replace("verified\n", ""),
        stream.replace("baseline\n", "baseline\nbaseline\n"),
    ]:
        with pytest.raises(ValueError):
            report.decode(invalid, 0)
    with pytest.raises(ValueError):
        report.decode(stream, 1)


@pytest.mark.parametrize("fail,skipped", [("open", ["push", "role"]), ("wg", ["peer"])])
def test_failed_parent_cannot_imply_success(monkeypatch, capsys, fail, skipped):
    stream = trial(monkeypatch, capsys, fail)
    info, files = report.decode(stream, 0)
    assert info["status"] == "partial" and info["stages"][fail] == "commit"
    assert all(info["stages"][child] == "skipped" for child in skipped)
    assert fail + ".set" not in files and "range4.set" in files


@pytest.mark.parametrize(
    "line", ["private-key SECRET", "mode client", "tls certificate SECRET", "tls role 'passive"]
)
def test_unexpected_input_is_not_echoed(line):
    with pytest.raises(ValueError) as exc:
        probe.select("open", [probe.OV + line])
    assert "SECRET" not in str(exc.value)


def test_out_of_scope_rows_and_absent_keys():
    value = "set vpn ipsec remote-access pool 'CLIENT-4' prefix '198.51.100.0/25'"
    assert probe.select("prefix4", [value, *probe.public("prefix6")]) == {0: 160}
    assert probe.select("wg", [probe.WG + "private-key X"]) == {}
    assert probe.select("peer", [probe.WG + "peer LAB public-key X"]) == {}
    with pytest.raises(ValueError):
        report.reconstruct("wg", "0:0,1:512")
