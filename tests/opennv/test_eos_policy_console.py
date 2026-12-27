"""Prompt recognition must fail closed outside the named guest and mode."""

from types import SimpleNamespace

import pytest

from lab.eos import cli_session


@pytest.mark.parametrize(
    "prompt,ok",
    [
        ("LAB(config-route-map-LAB-IN)#", True),
        ("LAB(config-route-map-OUT.2)#", True),
        ("LAB(config-route-map-)#", False),
        ("LAB(config-route-map-LAB-IN)>", False),
        ("LAB(config-router-bgp)#", False),
        ("OTHER(config-route-map-LAB-IN)#", False),
        ("LAB(config)#", False),
        ("LAB#", False),
    ],
)
def test_route_map_mode_is_scoped(monkeypatch, prompt, ok):
    written = []
    monkeypatch.setattr(cli_session.os, "write", lambda fd, data: written.append((fd, data)))
    session = SimpleNamespace(master=47, wait_prompt=lambda: (prompt, ""))
    command = "route-map LAB-IN permit 10"
    if ok:
        assert cli_session.CliPty.command(session, command, "route-map", "LAB") == ""
    else:
        with pytest.raises(RuntimeError, match="unexpected prompt"):
            cli_session.CliPty.command(session, command, "route-map", "LAB")
    assert written == [(47, (command + "\n").encode())]
