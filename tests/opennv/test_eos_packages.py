"""EOS repository declaration and non-activated guest configuration tests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.device_check import check_device
from opennv_rosetta.eos_packages import Projection, render, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import parse

ROOT = Path(__file__).parents[2]


def project(text=""):
    projection = Projection("eos")
    residual = []
    for statement in inspect("eos", text).statements:
        if not projection.consume(statement):
            residual.append(statement.command)
    return projection.data(), residual


@pytest.mark.parametrize(
    "case_id",
    [
        "eos-extension-repository-url",
        "eos-extension-repository-described",
        "eos-guest-kvm-definition",
    ],
)
def test_research_case_is_fully_consumed_and_round_trips(case_id):
    cases = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in cases if row["id"] == case_id)
    data, residual = project(native)
    assert residual == []
    assert render("eos", data) == native
    assert data["profile"] == "eos"


def test_repository_variations_and_kvm_can_project_together():
    text = """management package repository lab-one type url https://repo.example.invalid/eos/one/
management package repository lab-two description "Synthetic tools" type url https://repo.example.invalid/eos/tools/
virtual-machine LAB-MONITOR
   disk-image flash:lab-monitor.qcow2 image-format qcow2
   memory-size 536870912
"""
    data, residual = project(text)
    assert residual == []
    assert len(data["repository"]) == 2
    assert data["repository"][1]["description"] == "Synthetic tools"
    assert data["virtual-machine"][0]["name"] == "LAB-MONITOR"
    assert render("eos", data) == text


def test_nested_yum_repository_projects_with_nested_syntax():
    text = """management package
   repository LAB-EXT
      url https://repo.example.invalid/eos/
      description ROSETTA staging
      type yum
"""
    data, residual = project(text)
    assert residual == []
    assert data["repository"] == [
        {
            "syntax": "nested",
            "type": "yum",
            "name": "LAB-EXT",
            "url": "https://repo.example.invalid/eos/",
            "description": "ROSETTA staging",
        }
    ]


def test_nested_named_repository_stub_without_url_is_consumed_and_flagged():
    text = "management package\n   repository LAB-EXT\n      type yum\n"
    data, residual = project(text)
    assert residual == []
    assert data["repository"] == [{"syntax": "nested", "type": "yum", "name": "LAB-EXT"}]
    assert "eos-extension-repository-url-unspecified" in check_device("eos", text).candidate.issues


def test_multiple_nested_repository_names_project_in_order():
    text = """management package
   repository LAB-ONE
      url https://repo.example.invalid/one/
      type yum
   repository LAB-TWO
      url https://repo.example.invalid/two/
      type yum
"""
    data, residual = project(text)
    assert residual == []
    assert [row["name"] for row in data["repository"]] == ["LAB-ONE", "LAB-TWO"]


def test_empty_projection_is_none():
    projection = Projection("eos")
    assert projection.data() is None
    assert project("") == (None, [])


@pytest.mark.parametrize(
    "url",
    [
        "http://repo.example.invalid/eos/",
        "ftp://repo.example.invalid/eos/",
        "https://user:pass@repo.example.invalid/eos/",
        "https://repo.example.invalid/eos/?token=secret",
        "https://repo.example.invalid/eos/#frag",
        "https://repo.example.invalid/eos/../private/",
        "https://repo.example.invalid/eos/%2e%2e/private/",
    ],
)
def test_unsafe_repository_urls_reject(url):
    with pytest.raises(ConfigError):
        project(f"management package repository lab type url {url}\n")


@pytest.mark.parametrize(
    "line",
    [
        "management package repository lab type yum https://repo.example.invalid/eos/",
        "management package repository lab type url https://repo.example.invalid/eos/?key=x",
        "no management package repository lab",
    ],
)
def test_unsupported_repository_forms_reject(line):
    with pytest.raises(ConfigError):
        project(line + "\n")


@pytest.mark.parametrize(
    "native",
    [
        "management package\n   repository LAB\n      url https://repo.example.invalid/\n      type yum\n"
        "management package repository GLOBAL type url https://repo.example.invalid/global/\n",
        "management package\n   repository LAB\n      url https://repo.example.invalid/one/\n      type yum\n"
        "management package\n   repository LAB\n      url https://repo.example.invalid/two/\n      type yum\n",
        "management package\n   repository LAB\n      url https://repo.example.invalid/\n      type rpm\n",
        "management package\n   repository LAB\n      url https://repo.example.invalid/\n      type yum\n         description too-deep\n",
        "management package\n   repository LAB\n      url http://repo.example.invalid/\n      type yum\n",
        "management package\n   repository LAB\n      url https://user:pass@repo.example.invalid/\n      type yum\n",
        "management package\n   repository LAB\n      url https://repo.example.invalid/?token=secret\n      type yum\n",
    ],
)
def test_nested_repository_invalid_forms_reject_through_public_parse(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize(
    "image",
    [
        "https://repo.example.invalid/guest.qcow2",
        "flash:../guest.qcow2",
        "flash:vm/../../guest.qcow2",
        "flash:vm/guest.iso",
        "file://host/guest.qcow2",
    ],
)
def test_remote_or_traversing_guest_image_paths_reject(image):
    with pytest.raises(ConfigError):
        project(
            f"virtual-machine LAB\n   disk-image {image} image-format qcow2\n   memory-size 536870912\n"
        )


@pytest.mark.parametrize("line", ["   enable", "   no enable", "   vnc-port 5901"])
def test_activation_and_unmodeled_vm_commands_reject(line):
    with pytest.raises(ConfigError):
        project(
            "virtual-machine LAB\n   disk-image flash:lab.qcow2 image-format qcow2\n"
            "   memory-size 536870912\n" + line + "\n"
        )


def test_guest_without_required_declaration_fields_rejects():
    with pytest.raises(ConfigError):
        project("virtual-machine LAB\n   memory-size 536870912\n")


def test_duplicate_declarations_and_duplicate_children_reject():
    with pytest.raises(ConfigError):
        project(
            "management package repository lab type url https://a.invalid/\nmanagement package repository lab type url https://b.invalid/\n"
        )
    with pytest.raises(ConfigError):
        project(
            "virtual-machine LAB\n   disk-image flash:lab.qcow2 image-format qcow2\n"
            "   disk-image flash:other.qcow2 image-format qcow2\n   memory-size 536870912\n"
        )


def test_data_validation_rejects_credentials_even_when_constructed_directly():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "eos",
                "repository": [{"name": "lab", "url": "https://user:pass@repo.invalid/"}],
            }
        )
