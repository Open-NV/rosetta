"""Exercise host cleanup with a fake Docker client. No network or images."""

import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

SOURCE = Path(__file__).parents[2] / "lab/vyos/run-container.py"


@pytest.mark.parametrize(
    "failure", ["remove_error", "remove_timeout", "attachment_timeout", "scratch_error"]
)
def test_owned_container_and_attachment_and_scratch_cleanup_are_independent(
    tmp_path, monkeypatch, failure
):
    spec = importlib.util.spec_from_file_location("vyos_launcher", SOURCE)
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    events = []
    owned = "7" * 64

    def run(command, **kwargs):
        assert command[0] == "docker"
        events.append(command[1])
        if command[1] == "ps":
            return SimpleNamespace(stdout="")
        if command[1] == "create":
            return SimpleNamespace(stdout=owned + "\n")
        assert command == ["docker", "rm", "--force", owned]
        assert kwargs.get("check") and kwargs["timeout"] == 40
        if failure == "remove_error":
            raise subprocess.CalledProcessError(1, command)
        if failure == "remove_timeout":
            raise subprocess.TimeoutExpired(command, 40)
        return SimpleNamespace(returncode=0)

    cache = tmp_path / "cache"
    cache.mkdir()
    attachment = Mock()
    attachment.poll.return_value = None
    attachment.wait.side_effect = (
        [1, subprocess.TimeoutExpired("start", 30), -9]
        if failure == "attachment_timeout"
        else [1, -15]
    )
    create = Mock(return_value=attachment)
    monkeypatch.setattr(
        launcher,
        "subprocess",
        SimpleNamespace(
            run=run,
            Popen=create,
            DEVNULL=subprocess.DEVNULL,
            TimeoutExpired=subprocess.TimeoutExpired,
        ),
    )
    monkeypatch.setattr(
        launcher,
        "sys",
        SimpleNamespace(
            stderr=launcher.sys.stderr,
            argv=["launcher", str(cache), str(tmp_path / "results"), "local", "lab", "macsec"],
        ),
    )
    monkeypatch.setattr(launcher.signal, "signal", lambda *a: None)
    monkeypatch.setattr(launcher.getpass, "getpass", lambda *a: "synthetic")
    if failure == "scratch_error":
        unlink = Path.unlink

        def reject_probe(path, **kwargs):
            if path.name == "probe.py":
                raise PermissionError("read-only")
            return unlink(path, **kwargs)

        monkeypatch.setattr(Path, "unlink", reject_probe)
    errors = {
        "remove_error": subprocess.CalledProcessError,
        "remove_timeout": subprocess.TimeoutExpired,
        "scratch_error": PermissionError,
    }
    if failure in errors:
        with pytest.raises(errors[failure]):
            launcher.main()
    else:
        assert launcher.main() == 1
        attachment.kill.assert_called_once()
    assert events == ["ps", "create", "rm"]
    assert create.call_args.args[0] == ["docker", "start", "--attach", owned]
    attachment.terminate.assert_called_once()
    assert not list(cache.rglob("vyos-password"))
    if failure != "scratch_error":
        assert not list(cache.iterdir())
