"""Check peer-address exceptions, timer defaults and negative controls in SONiC VS."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from lab.sonic import feature_schema, vxlan_schema
from lab.sonic.rip.probe import ROOT, require

LABEL = "opennv.rosetta.sonic.mclag-schema"
PLANS = {
    variant: Path(__file__).with_name(f"campaign-mclag-{variant}-12.json")
    for variant in ("unique", "lanes")
}
MODEL = "4f9ba72283aae1a1e8c2ff244664f7273a0f5794fa0e1816ac32b55da2a48484"

GUEST = r"""
import hashlib, json, runpy, sys, tempfile
from pathlib import Path
if not Path('/.dockerenv').is_file(): raise SystemExit(2)
with tempfile.TemporaryDirectory() as tmp:
    worker = Path(tmp) / 'loader.py'
    worker.write_text(sys.argv[1])
    loader = runpy.run_path(str(worker))
folder = Path('/usr/local/yang-models')
cases = json.loads(sys.argv[2])
with loader['suppress_library_output']():
    import sonic_yang
    results = {key: loader['_one_case'](row, sonic_yang.SonicYang, folder)
               for key, row in cases.items()}
    validator = sonic_yang.SonicYang(str(folder), print_log_enabled=False)
    validator.loadYangModel()
    modeled = {table: table in validator.confDbYangMap for table in (
        'MCLAG_DOMAIN', 'MCLAG_INTERFACE', 'MCLAG_UNIQUE_IP', 'ISOLATION_GROUP_TABLE',
        'PORT_ISOLATION', 'PTP', 'PTP_PORT', 'SYNCE')}
print(json.dumps({
  'results': results, 'modeled_tables': modeled,
  'model_sha256': hashlib.sha256((folder / 'sonic-mclag.yang').read_bytes()).hexdigest()
}, sort_keys=True))
"""


def cases(variant="lanes"):
    rows = json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    indexed = {row["id"]: row for row in rows}
    ids = json.loads(PLANS[variant].read_bytes())["source_fixture_ids"]
    result = {key: json.loads(indexed[key]["native"]) for key in ids}
    single = result[f"sonic-mclag-{variant}-minimum"]
    for mutation in (
        "no-domain",
        "no-vlan",
        "disabled",
        "unknown-field",
        "short-timeout",
        "omitted-timeout",
    ):
        item = deepcopy(single)
        if mutation == "no-domain":
            del item["MCLAG_DOMAIN"], item["MCLAG_INTERFACE"]
        elif mutation == "no-vlan":
            del item["VLAN"]
        elif mutation == "disabled":
            item["MCLAG_UNIQUE_IP"]["Vlan125"]["unique_ip"] = "disable"
        elif mutation == "unknown-field":
            item["MCLAG_UNIQUE_IP"]["Vlan125"]["unexpected"] = "enable"
        elif mutation == "short-timeout":
            item["MCLAG_DOMAIN"]["1"]["session_timeout"] = "2"
        else:
            item["MCLAG_DOMAIN"]["1"]["keepalive_interval"] = "11"
        result["control-" + mutation] = item
    return result


def payload(variant="lanes"):
    return json.dumps(cases(variant), sort_keys=True, separators=(",", ":"))


def check(report, variant="lanes"):
    require(
        isinstance(report, dict) and set(report) == {"results", "modeled_tables", "model_sha256"}
    )
    require(report["model_sha256"] == MODEL)
    outcomes = report["results"]
    require(isinstance(outcomes, dict) and set(outcomes) == set(cases(variant)))
    require(all(value in vxlan_schema.STATUSES for value in outcomes.values()))
    tables = report["modeled_tables"]
    require(
        isinstance(tables, dict)
        and set(tables)
        == {
            "MCLAG_DOMAIN",
            "MCLAG_INTERFACE",
            "MCLAG_UNIQUE_IP",
            "ISOLATION_GROUP_TABLE",
            "PORT_ISOLATION",
            "PTP",
            "PTP_PORT",
            "SYNCE",
        }
    )
    require(all(type(flag) is bool for flag in tables.values()))
    return report


def run(variant="lanes"):
    data = payload(variant)
    report = check(
        feature_schema.run_isolated(GUEST, data, LABEL, name="opennv-rosetta-lab-sonic"), variant
    )
    return {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "image_config_id": feature_schema.IMAGE_PIN,
        "worker_sha256": feature_schema.WORKER_SHA,
        "guest_sha256": hashlib.sha256(GUEST.encode()).hexdigest(),
        "cases_sha256": hashlib.sha256(data.encode()).hexdigest(),
        "network": "none",
        "config_db_applied": False,
        "daemons_started": False,
        **report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=PLANS, default="lanes")
    print(json.dumps(run(parser.parse_args().variant), sort_keys=True, indent=2))
