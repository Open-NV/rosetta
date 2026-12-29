"""Image selection and offline byte comparison, with no installed image required."""

import hashlib
import json
import re
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from tools import lab_images as images


def test_image_choices_keep_profiles_and_blockers_separate(capsys):
    assert images.main(["--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == len({r["id"] for r in rows}) == 10
    assert {r["platform"] for r in rows} == set(
        "ios iosxe iosxe_sdwan nxos iosxr eos sonic vyos".split()
    )
    assert {r["platform"] for r in rows if r["status"] == "observations"} == {
        "iosxe",
        "eos",
        "sonic",
        "vyos",
    }
    assert {r["id"]: r["status"] for r in rows if "artifact" not in r} == {
        "iosv": "cml-required",
        "iosvl2": "cml-required",
        "xrd": "entitlement-required",
        "xrv9000": "resource-limited",
        "cedge": "controller-required",
    }
    guide = (images.ROOT / "lab/README.md").read_text()
    for row in rows:
        url = urlsplit(row["source"])
        assert url.scheme == "https" and url.hostname and not url.username and not url.password
        assert row["source"] in guide
        assert row["scope"] and row["target"]
        if "artifact" not in row:
            assert "evidence" not in row
            continue
        pin = row["artifact"]
        assert re.fullmatch(r"[A-Za-z0-9._-]+", pin["filename"])
        assert type(pin["bytes"]) is int and pin["bytes"] > 0
        assert pin["algorithm"] in {"sha512", "sha256"}
        assert len(bytes.fromhex(pin["digest"])) == hashlib.new(pin["algorithm"]).digest_size
        assert pin["evidence_key"].endswith(pin["algorithm"])
        assert row["evidence"].startswith(f"fixtures/captures/{row['platform']}/")
        proof = json.loads((images.ROOT / row["evidence"]).read_text())
        if row["platform"] == "nxos":
            assert row["status"] == "boot-incomplete"
            assert proof["cli_prompt_reached"] is False
            assert proof["synthetic_configuration_started"] is False
        if row["platform"] == "vyos":
            assert proof["minisign_verified"] is True
        if row["platform"] == "sonic":
            assert proof["passed"] == 9 and "Local archive" in pin["verification"]
        else:
            assert proof.get("image", proof.get("iso_filename")) == pin["filename"]


@pytest.mark.parametrize("algorithm", ["sha512", "sha256"])
def test_compare_bytes_does_not_imply_a_successful_boot(tmp_path, monkeypatch, capsys, algorithm):
    name = tmp_path / "private-file"
    name.write_bytes(b"abcd")
    data = {
        "id": "test",
        "status": "boot-incomplete",
        "artifact": {
            "algorithm": algorithm,
            "bytes": 4,
            "digest": hashlib.new(algorithm, b"abcd").hexdigest(),
        },
    }
    monkeypatch.setattr(images, "inventory", lambda: [data])
    for content in (b"abcd", b"dabc", b"abcdx", b""):
        name.write_bytes(content)
        assert images.main(["--json", "--verify", "test", str(name)]) == int(content != b"abcd")
        assert json.loads(capsys.readouterr().out) == {
            "id": "test",
            "status": "boot-incomplete",
            "bytes_match": content == b"abcd",
        }


@pytest.mark.parametrize(
    "target", ["iosv", "iosvl2", "cedge", "xrd", "xrv9000", "unknown", "ceosarm"]
)
def test_cli_requires_a_pinned_target_and_regular_file(target, tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        images.main(["--verify", target, str(tmp_path)])
    assert error.value.code == 2
    output = capsys.readouterr()
    assert not output.out and str(tmp_path) not in output.err


def test_cannot_silently_use_a_changed_capture_digest(tmp_path, monkeypatch):
    (tmp_path / "lab").mkdir()
    rows = images.inventory()
    row = next(item for item in rows if item["platform"] == "iosxe")
    row["evidence"] = "changed.json"
    (tmp_path / "lab/images.json").write_text(json.dumps([row]))
    (tmp_path / "changed.json").write_text(json.dumps({row["artifact"]["evidence_key"]: "0" * 128}))
    monkeypatch.setattr(images, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="disagrees"):
        images.inventory()


def test_file_changed_during_comparison_is_inconclusive(tmp_path, monkeypatch):
    data = b"abcd"
    path = tmp_path / "file"
    path.write_bytes(data)
    stat = path.stat()
    readings = iter([stat, SimpleNamespace(st_size=len(data), st_mtime_ns=stat.st_mtime_ns + 1)])
    monkeypatch.setattr(images, "os", SimpleNamespace(fstat=lambda fd: next(readings)))
    with pytest.raises(ValueError, match="changed"):
        images.matches(
            path,
            {"bytes": len(data), "algorithm": "sha256", "digest": hashlib.sha256(data).hexdigest()},
        )
