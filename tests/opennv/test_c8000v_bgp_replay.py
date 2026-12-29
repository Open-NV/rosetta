"""The offline verifier must distinguish a scoped device projection from a command log."""

from pathlib import Path

import pytest

from lab.c8000v import replay_bgp as replay
from opennv_rosetta import ConfigError, check_device

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "lab/c8000v/bgp.cfg"


def simulated_projection(rows):
    commands = [s.strip() for s in SOURCE.read_text().splitlines()]
    return (
        "\n".join(
            [
                replay.INPUT,
                "configure terminal",
                *commands,
                "end",
                replay.BASELINE,
                replay.OUTPUT,
                *["router\t" + s for s in rows],
            ]
        )
        + "\n"
    ).encode("ascii")


def test_replay_accepts_native_option_order_without_losing_structure():
    lines = SOURCE.read_text().splitlines()
    lines[5], lines[6] = lines[6], lines[5]
    observed = replay.verify(simulated_projection(lines))
    assert observed.splitlines() == lines
    outcome = check_device("iosxe", SOURCE.read_text(), readback=observed)
    assert outcome.comparison == "equivalent-model"
    assert set(outcome.readback.issues) == {
        "bgp-default-origination-policy-review-required",
        "bgp-ttl-security-peer-and-path-review-required",
        "bgp-inbound-update-storage-review-required",
    }
    assert not outcome.passed_offline_checks


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda data: data.replace(b"router\t neighbor", b"router\tneighbor", 1),
        lambda data: data.replace(b"router\trouter bgp", b"peer\trouter bgp", 1),
        lambda data: data.replace(
            b"router\t neighbor 192.0.2.13 ttl-security hops 254",
            b"router\t neighbor 192.0.2.13 ttl-security hops 25",
        ),
        lambda data: data.replace(
            b"router\t neighbor 192.0.2.12", b"router\t neighbor 192.0.2.11", 1
        ),
        lambda data: data.replace(b"configure terminal\n", b""),
        lambda data: data.replace(replay.BASELINE.encode(), b""),
        lambda data: data.replace(b"\n", b"\v", 1),
        lambda data: data.replace(b"\n", b"\r\n"),
        lambda data: data.rstrip(),
        lambda data: data + b"unapproved text\n",
        lambda data: b"router\t" + b" " * 4100 + b"\n",
    ],
)
def test_replay_rejects_tampering(corrupt):
    data = simulated_projection(SOURCE.read_text().splitlines())
    with pytest.raises(ConfigError):
        replay.verify(corrupt(data))


def test_replay_requires_one_process_header_first():
    rows = SOURCE.read_text().splitlines()
    for replacement in [rows[1:] + [rows[0]], rows[:1] + rows, rows[:-1], rows[:1] + rows[2:]]:
        with pytest.raises(ConfigError):
            replay.verify(simulated_projection(replacement))


@pytest.mark.parametrize(
    "status",
    [
        "complete",
        "rejected 10 invalid-input",
        "timeout readback-post",
        "timeout command-1",
        "readback-mismatch unexpected-setting",
        "readback-mismatch missing-query-echo",
    ],
)
def test_known_status_is_validated_separately(status):
    assert replay.verify_status((status + "\n").encode()) == status


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"complete",
        b"complete\ncomplete\n",
        b"Complete\n",
        b"rejected 0 command-error\n",
        b"rejected 12 invalid-input\n",
        b"timeout command-12\n",
        b"timeout command-0\n",
        b"readback-mismatch extra detail\n",
        b"complete \n",
        b"complete\r\n",
    ],
)
def test_unknown_status_rejected(raw):
    with pytest.raises(ConfigError):
        replay.verify_status(raw)
