"""Keep the completed temporary point checks separate from a failed package probe."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from lab.c8000v import survey_report
from opennv_rosetta import ConfigError, parse
from opennv_rosetta.capture_plan import parse_capture_plan, render_capture_plan
from opennv_rosetta.operation_audit import audit_operation

ROOT = Path(__file__).parents[2] / "fixtures/captures/iosxe/c8000v-survey"
POINTS = ROOT / "trial-2/points.txt"
WARNING = "iosxe-capture-name-length-and-characters-review-required"


def test_attempts_observed_only_disposable_guest_settings():
    for attempt, outcome in [(1, "incomplete"), (2, "partial")]:
        trial = ROOT / f"trial-{attempt}"
        meta = json.loads((trial / "provenance.json").read_text())
        assert meta["resources"] == dict(
            cpus=1, container_memory_gib=6, network="none", host_mounts=False
        )
        assert meta["outcome"] == outcome
        assert (
            meta["image_sha512"]
            == json.loads((ROOT.parent / "c8000v-management/trial-1/provenance.json").read_text())[
                "image_sha512"
            ]
        )
        assert set(meta["artifact_sha256"]) == {p.name for p in trial.iterdir()} - {
            "provenance.json"
        }
        for name, expected in meta["artifact_sha256"].items():
            assert sha256((trial / name).read_bytes()).hexdigest() == expected
    assert "query timeout" in (ROOT / "trial-1/status.txt").read_text()
    assert "boot timeout after 19 lines" in (ROOT / "trial-2/status.txt").read_text()


def test_checkpoint_is_not_a_full_capture_or_a_software_report():
    with pytest.raises(ValueError):
        survey_report.summary(POINTS)
    rows = survey_report.rows(POINTS, points_only=True)
    points = survey_report.checkpoint(POINTS)
    for point, item in points.items():
        assert item["setup_accepted"] and item["cleanup_accepted"]
        assert item["post_cleanup_observation"] == ["empty"]
        assert item["plan_from_parameters"] is None and not item["parameters_match_twice"]
        assert not item["inactive_target_and_buffer_match_twice"]
        sample = (POINTS.parent / f"{point.lower()}-setup.txt").read_text()
        assert sample == survey_report.setup(point)
        parsed = parse_capture_plan("iosxe", sample)
        assert parse_capture_plan("iosxe", render_capture_plan("iosxe", parsed)) == parsed
        with pytest.raises(ConfigError):
            parse("iosxe", sample)

    for view in ("first", "second"):
        for kind in ("parameter", "status"):
            assert rows["LAB-CAP", view + "-" + kind] == ["capture-unavailable"]
        assert "config:ROSE2:other" in rows["ROSE2", view + "-parameter"]
    assert not points["LAB-CAP"]["repeated_parameter_labels"]
    item = points["ROSE2"]
    assert item["repeated_parameter_labels"] == [
        "config:ROSE2:hosts",
        "config:ROSE2:interface:2:in",
    ]
    assert item["repeated_status_labels"] == [
        "buffer:circular",
        "interface:2:in",
        "point:ROSE2",
        "size:5",
        "status:inactive",
    ]
    assert not item["status_views_identical"]
    assert "other-setting" in rows["ROSE2", "second-status"]


@pytest.mark.parametrize(
    "name,warn",
    [
        ("LAB-CAP", True),
        ("LAB_CAP", False),
        ("ROSE2", False),
        ("TEST.2", True),
        ("abcdef12", False),
        ("abcdef123", True),
    ],
)
def test_review_name_without_echoing_private_endpoints(name, warn):
    text = survey_report.setup("LAB-CAP").replace("LAB-CAP", name)
    result = audit_operation("capture-setup", "iosxe", text)
    assert (WARNING in result["review_reasons"]) == warn
    assert result["deployment_blocked"] and result["round_trip"]
    assert name not in str(result) and "192.0.2.10" not in str(result)
