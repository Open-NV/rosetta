"""Offline status and isolation tests for the guest SONiC YANG worker."""

import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "lab/sonic/vxlan_schema.py"
SPEC = importlib.util.spec_from_file_location("vxlan_schema_worker", SCRIPT)
worker = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(worker)

GOOD = {
    "VLAN": {"Vlan120": {"vlanid": "120"}},
    "VXLAN_TUNNEL": {"vtep1": {"src_ip": "192.0.2.20"}},
    "VXLAN_TUNNEL_MAP": {"vtep1|Vlan120": {"vlan": "Vlan120", "vni": "10120"}},
}


class FakeYang:
    behavior = "ok"

    def __init__(self, _yang_dir, **_kwargs):
        self.confDbYangMap = {
            "VLAN": {},
            "VXLAN_TUNNEL": {},
            "VXLAN_TUNNEL_MAP": {},
            "VXLAN_EVPN_NVO": {},
        }
        self.tablesWithOutYang = {}
        self.data = {}

    def loadYangModel(self):
        if self.behavior == "model-load":
            raise RuntimeError("private model diagnostic")

    def loadData(self, data, quiet=False):
        if self.behavior == "load":
            raise RuntimeError("private load diagnostic")
        self.tablesWithOutYang = {k: v for k, v in data.items() if k not in self.confDbYangMap}
        self.data = deepcopy({k: v for k, v in data.items() if k in self.confDbYangMap})
        if self.behavior == "drop-field":
            self.data["VXLAN_TUNNEL_MAP"]["vtep1|Vlan120"].pop("vlan", None)

    def validate_data_tree(self):
        if self.behavior == "validation":
            raise RuntimeError("private validation diagnostic")

    def getData(self):
        return self.data


def _run(config, *, behavior="ok", isolated=True, sonic_class=FakeYang, tmp_path=None):
    model = tmp_path / "sonic-vxlan.yang"
    model.write_text("module sonic-vxlan {}\n", encoding="utf-8")
    FakeYang.behavior = behavior
    return worker.validate_cases(
        {"sonic-vxlan-case": config},
        sonic_class=sonic_class,
        model_path=model,
        yang_dir=tmp_path,
        isolated=isolated,
    )["results"]["sonic-vxlan-case"]


def test_valid_case_and_unmodeled_table_preservation(tmp_path):
    assert _run(GOOD, tmp_path=tmp_path) == "accepted"
    config = {**GOOD, "UNMODELED_TABLE": {"entry": {"opaque": "keep"}}}
    assert _run(config, tmp_path=tmp_path) == "accepted-unmodeled-preserved"


def test_bounded_failure_statuses_do_not_include_exception_text(tmp_path):
    assert _run(GOOD, behavior="model-load", tmp_path=tmp_path) == "model-load-rejected"
    assert _run(GOOD, behavior="load", tmp_path=tmp_path) == "rejected-during-load"
    assert _run(GOOD, behavior="validation", tmp_path=tmp_path) == "rejected-during-validation"
    assert _run(GOOD, behavior="drop-field", tmp_path=tmp_path) == "unmodeled-field"
    assert _run(GOOD, sonic_class=None, tmp_path=tmp_path) == "validator-missing"
    assert _run(GOOD, isolated=False, tmp_path=tmp_path) == "guard-rejected"


def test_changed_value_is_not_misreported_as_unmodeled(tmp_path):
    class ChangedYang(FakeYang):
        def loadData(self, data, quiet=False):
            super().loadData(data, quiet=quiet)
            self.data["VXLAN_TUNNEL_MAP"]["vtep1|Vlan120"]["vni"] = "10121"

    model = tmp_path / "sonic-vxlan.yang"
    model.write_text("module sonic-vxlan {}\n", encoding="utf-8")
    assert (
        worker.validate_cases(
            {"sonic-vxlan-case": GOOD},
            sonic_class=ChangedYang,
            model_path=model,
            yang_dir=tmp_path,
        )["results"]["sonic-vxlan-case"]
        == "readback-mismatch"
    )


def test_unknown_tables_are_flagged_if_guest_does_not_preserve_them(tmp_path):
    class DroppingYang(FakeYang):
        def loadData(self, data, quiet=False):
            self.data = deepcopy({k: v for k, v in data.items() if k in self.confDbYangMap})
            self.tablesWithOutYang = {}

    model = tmp_path / "sonic-vxlan.yang"
    model.write_text("module sonic-vxlan {}\n", encoding="utf-8")
    assert (
        worker.validate_cases(
            {"sonic-vxlan-case": {**GOOD, "UNMODELED_TABLE": {"row": {}}}},
            sonic_class=DroppingYang,
            model_path=model,
            yang_dir=tmp_path,
        )["results"]["sonic-vxlan-case"]
        == "unmodeled-table-dropped"
    )


def test_cli_emits_one_json_object_and_suppresses_guest_diagnostics(tmp_path, monkeypatch, capsys):
    model = tmp_path / "sonic-vxlan.yang"
    model.write_text("module sonic-vxlan {}\n", encoding="utf-8")
    case_file = tmp_path / "cases.json"
    case_file.write_text(json.dumps({"sonic-vxlan-case": GOOD}), encoding="utf-8")
    docker_marker = tmp_path / ".dockerenv"
    docker_marker.touch()
    monkeypatch.setattr(worker, "MODEL_PATH", model)
    monkeypatch.setattr(worker, "YANG_DIR", tmp_path)
    monkeypatch.setattr(worker, "DOCKER_ENV_FILE", docker_marker)
    monkeypatch.setenv("OPENNV_SONIC_DISPOSABLE", "isolated-config-db")
    monkeypatch.setitem(sys.modules, "sonic_yang", type("Module", (), {"SonicYang": FakeYang}))
    FakeYang.behavior = "load"

    assert worker.main([str(case_file)]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert len(output.out.splitlines()) == 1
    result = json.loads(output.out)
    assert result["results"] == {"sonic-vxlan-case": "rejected-during-load"}
    assert "private load diagnostic" not in output.out


def test_validator_cannot_mutate_expected_values_to_conceal_a_drop(tmp_path):
    class MutatingYang(FakeYang):
        def loadData(self, data, quiet=False):
            data["VXLAN_TUNNEL_MAP"]["vtep1|Vlan120"].pop("vlan")
            self.data = data

    assert _run(deepcopy(GOOD), sonic_class=MutatingYang, tmp_path=tmp_path) == "unmodeled-field"


@pytest.mark.parametrize(
    "method,status",
    [
        ("loadYangModel", "model-load-rejected"),
        ("loadData", "rejected-during-load"),
        ("validate_data_tree", "rejected-during-validation"),
    ],
)
def test_explicit_failure_return_is_not_evidence_of_success(method, status, tmp_path):
    rejecting = type("RejectingYang", (FakeYang,), {method: lambda *args, **kwargs: False})
    assert _run(deepcopy(GOOD), sonic_class=rejecting, tmp_path=tmp_path) == status
