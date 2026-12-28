"""Guard the difference between a queue-prompt mismatch and command rejection."""

import hashlib
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.eos.campaign import run

ROOT = Path(__file__).parents[2]
DIGESTS = [
    [
        "734a9eae3014dacf96d5dc8b90c6f80badd63c819fbc7b90404db1c10b0df409",
        "4a1ab440e26282c32590cdab3b3fad947d93077c7ef2431b76476991d5eda624",
    ],
    [
        "a0ca33855074337b4368dd5181c6c109cc323bd0e6785e6a0cf8c1f8f73b1151",
        "000d4e46052936b26acacb6300d2fde17ac02830f8013872716c945296843c47",
    ],
    [
        "f2ea5505f81ae533bdacf9ad88acd142e8828947344873d50c856d30a21c0080",
        "1b741737778f3847aeb28e8208d08662724f8f8803e6ac24b8e98edeeddb29f9",
    ],
]


@pytest.mark.parametrize("number", [1, 2, 3])
def test_queue_trials_retain_attempts_and_never_claim_an_ecn_test(number):
    plan = ROOT / f"lab/eos/campaign/queues-v{number}.json"
    report = ROOT / f"fixtures/captures/eos/queues/trial-{number}.json"
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in (plan, report)] == DIGESTS[
        number - 1
    ]
    record = json.loads(report.read_text())
    case_set, cases, _ = run.get_case_set(f"eos-queues-v{number}")
    assert record["network_mode"] == "none" and record["raw_cli_output_retained"] is False
    assert record["overall_status"] == "mismatches" and record["case_set_id"] == case_set
    assert len(cases) == 2
    for case, trial in zip(cases, record["cases"], strict=True):
        assert trial["id"] == case["id"]
        assert trial["expected_readback"] == case["expected"]
        assert (
            trial["failed_command_index"] == 2
            and trial["failed_command"] == case["steps"][2]["command"]
        )
        assert trial["readback"] == ["interface Ethernet1"]
        assert trial["missing"] == case["expected"][1:]
        assert [step["command"] for step in trial["commands"]] == [
            s["command"] for s in case["steps"]
        ] + ["end"]
        assert trial["commands"][3]["status"] == "not_run"
        if number == 1:
            assert trial["status"] == "prompt_mismatch"
        else:
            assert trial["status"] == "cli_rejected"
            assert trial["commands"][2]["cli_reason"] == "unavailable_command"
        assert trial["commands"][2]["attempts"] == (6 if number == 3 else 1)


@pytest.mark.parametrize(
    "prompt,error,expected,count",
    [
        ("sw(config-if-Et1)#", "% Unavailable command", "cli_rejected", 3),
        ("sw(config-if-Et1)#", "% Invalid input", "cli_rejected", 1),
        ("sw(config-if-Et2)#", "% Unavailable command", "unexpected_prompt", 1),
        ("sw(config-if-Et1-txq-4)#", "", "unexpected_prompt", 1),
        ("sw(config-if-Et1)#", "", "unexpected_prompt", 1),
    ],
)
def test_retry_only_an_unavailable_selector_in_the_original_parent(
    monkeypatch, prompt, error, expected, count
):
    cli = run.CampaignCli.__new__(run.CampaignCli)
    cli.hostname = "sw"
    cli.pty = SimpleNamespace(master=1234, wait_prompt=lambda timeout: (prompt, error))
    cli.deadline = time.monotonic() + 90
    writes = []
    monkeypatch.setattr(run.os, "write", lambda fd, b: writes.append(b))
    monkeypatch.setattr(run.time, "sleep", lambda n: None)
    with pytest.raises(run.StepError) as exc:
        cli.command("tx-queue 3", "tx-queue-3", retries=2, retry_delay=15)
    assert exc.value.category == expected
    assert writes == [b"tx-queue 3\n"] * count


def test_exact_queue_readback_checks_both_parents():
    exp = run.get_case_set("eos-queues-v3")[1][0]["expected"]
    config = "\n".join(exp)
    assert run.filter_readback(config, exp) == (exp, [])
    assert run.filter_readback(config.replace("Ethernet1", "Ethernet2"), exp) == ([], exp)
    assert run.filter_readback(config.replace("tx-queue 3", "tx-queue 4"), exp) == (
        exp[:1],
        exp[1:],
    )
