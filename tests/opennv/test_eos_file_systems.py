from __future__ import annotations

import pytest

from opennv_rosetta.eos_file_systems import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(text):
    projection = Projection()
    residual = [s for s in inspect("eos", text).statements if not projection.consume(s)]
    return projection.data(), residual


def test_frozen_crash_nfs_case_is_explicitly_unresolved_and_round_trips():
    data, residual = project("management file-systems\n   nfs crash:\n")
    assert residual == []
    assert data == {
        "profile": "eos",
        "nfs": {"crash": {"directory-reference": "unresolved"}},
    }
    assert project(render("eos", data))[0] == data


def test_documented_nfs_file_and_flash_targets_round_trip():
    text = (
        "management file-systems\n"
        " nfs crash: /exports/crash\n"
        " nfs file: /exports/files\n"
        " nfs flash: /exports/flash\n"
    )
    data, residual = project(text)
    assert residual == []
    assert data["nfs"] == {
        "crash": {"directory": "/exports/crash"},
        "file": {"directory": "/exports/files"},
        "flash": {"directory": "/exports/flash"},
    }
    assert project(render("eos", data))[0] == data


def test_documented_single_target_inline_form_round_trips():
    data, residual = project("management file-systems nfs crash: /exports/crash\n")
    assert residual == []
    assert data["nfs"]["crash"] == {"directory": "/exports/crash"}
    assert project(render("eos", data))[0] == data


def test_documented_inline_command_can_include_multiple_target_kinds():
    data, residual = project(
        "management file-systems nfs crash: /exports/crash file: /exports/files flash: /exports/flash\n"
    )
    assert residual == []
    assert set(data["nfs"]) == {"crash", "file", "flash"}
    assert project(render("eos", data))[0] == data


@pytest.mark.parametrize(
    "text",
    [
        "management file-systems\n",
        "management file-systems\n nfs crash: /exports/crash\n nfs crash: /exports/other\n",
        "management file-systems\n nfs host: /exports/crash\n",
        "management file-systems\n nfs crash: relative\n",
        "management file-systems\n nfs crash: /exports/../crash\n",
        "management file-systems\n nfs crash: /exports//crash\n",
        "management file-systems\n mount /dev/sda /mnt\n",
        "management file-systems nfs crash: /a\nmanagement file-systems nfs file: /b\n",
    ],
)
def test_empty_duplicate_unsafe_or_operational_forms_fail_closed(text):
    projection = Projection()
    with pytest.raises(ConfigError):
        for statement in inspect("eos", text).statements:
            projection.consume(statement)
        projection.data()


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "eos", "nfs": {"crash": {"directory-reference": None}}},
        {"profile": "eos", "nfs": {"crash": {"directory": "relative"}}},
        {"profile": "eos", "nfs": {"crash": {"directory-reference": "resolved"}}},
        {"profile": "eos", "nfs": {"other": {"directory": "/x"}}},
        {
            "profile": "eos",
            "nfs": {"crash": {"directory": "/a", "directory-reference": "unresolved"}},
        },
    ],
)
def test_model_rejects_ambiguous_or_unsupported_target_values(data):
    with pytest.raises(ConfigError):
        validate(data)
