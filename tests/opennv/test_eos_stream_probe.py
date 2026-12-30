"""Offline safety and scope checks for the private cEOS subscriber."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.eos.telemetry import probe

CONFIG = """! Command: show running-config
username OTHER secret hidden
banner login
management api gnmi
   provider eos-native
EOF
interface Loopback110
   description ROSETTA-INITIAL
management api gnmi
   transport grpc LABSTREAM
      port 16030
   provider eos-native
end
"""


def test_stream_input_is_fixed_and_private():
    assert probe.signature() == "8ca123c707b320ac7136b37561b39c65c9d380d15700bb24cdd9ba265a48bd0f"
    view = probe.project(CONFIG)
    assert probe.checked_lines(view) == CONFIG.split("EOF\n")[1].removesuffix("end\n")
    assert "hidden" not in json.dumps(view)
    with pytest.raises(ValueError):
        probe.apply(None, ("write memory",))
    with pytest.raises(ValueError):
        probe.run("not-a-container", Path("unused"), None)


@pytest.mark.parametrize(
    "bad",
    [
        CONFIG.removesuffix("end\n"),
        CONFIG + "unexpected\n",
        CONFIG.replace("      port 16030", "      port 16030\n      port 16030"),
        CONFIG.replace("EOF", "not-closed"),
    ],
)
def test_incomplete_input_rejected(bad):
    with pytest.raises(ValueError):
        probe.project(bad)


def test_transport_parent_must_match():
    view = probe.project(CONFIG.replace("LABSTREAM", "OTHER"))
    assert view["other"] == 2
    assert "port 16030" not in probe.checked_lines(view)
    with pytest.raises(ValueError):
        probe.checked_lines({"paths": [[probe.API, probe.TRANSPORT, "port 16030"]]})


def test_no_child_command_after_refusal(monkeypatch):
    sent = []
    cli = SimpleNamespace(hostname="SW", command=lambda *a, **k: sent.append(a[0]))

    def reject(cli, line):
        sent.append(line)
        return "SW(config)#", True

    monkeypatch.setattr(probe, "send", reject)
    assert probe.apply(cli, probe.STEPS["initial"][1]) == ["diagnostic", 0]
    assert sent == ["configure", probe.API, "end"]


def test_client_has_no_live_device_destination_or_write_method():
    client = (Path(probe.__file__).parent / "client/main.go").read_text()
    assert "passthrough:///127.0.0.1:16030" in client
    assert "Subscribe(ctx)" in client and ".Set(" not in client
    assert "os.Stdin" in client
    assert "grpc.WithNoProxy()" in client
