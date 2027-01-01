"""One isolated SonicYang schema and package presence trial."""

from __future__ import annotations

import datetime as dt
import json
import re

from lab.sonic import feature_schema, vxlan_schema
from lab.sonic.rip.probe import require

LABEL = "opennv.rosetta.sonic.netconf-schema"
IMAGE_PIN = feature_schema.IMAGE_PIN
CASES = {
    "feature-enabled": {"FEATURE": {"netconf-server": {"state": "enabled"}}},
    "feature-disabled": {"FEATURE": {"netconf-server": {"state": "disabled"}}},
    "netconf-server-default-port-proposal": {"NETCONF_SERVER": {"default": {"port": "830"}}},
}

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
models = sorted(p.name for p in folder.glob('*netconf*.yang')) if folder.is_dir() else []
print(json.dumps({
  'results': results,
  'presence': {
    'netconf_server_binary': Path('/usr/sbin/netconf_server').is_file(),
    'netconf_server_service_unit': Path('/lib/systemd/system/netconf-server.service').is_file() or Path('/usr/lib/systemd/system/netconf-server.service').is_file() or Path('/etc/systemd/system/netconf-server.service').is_file(),
    'netconf_yang_models': models,
  },
}, sort_keys=True))
"""


def check(report):
    require(isinstance(report, dict) and set(report) == {"results", "presence"})
    results, presence = report["results"], report["presence"]
    require(isinstance(results, dict) and set(results) == set(CASES))
    require(all(type(v) is str and v in vxlan_schema.STATUSES for v in results.values()))
    require(
        isinstance(presence, dict)
        and set(presence)
        == {"netconf_server_binary", "netconf_server_service_unit", "netconf_yang_models"}
    )
    require(
        type(presence["netconf_server_binary"]) is bool
        and type(presence["netconf_server_service_unit"]) is bool
    )
    require(
        isinstance(presence["netconf_yang_models"], list)
        and all(
            type(x) is str and re.fullmatch(r"[A-Za-z0-9_.-]*netconf[A-Za-z0-9_.-]*\.yang", x)
            for x in presence["netconf_yang_models"]
        )
    )
    return report


def run():
    data = json.dumps(CASES, sort_keys=True, separators=(",", ":"))
    report = check(feature_schema.run_isolated(GUEST, data, LABEL))
    return {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "image_config_id": IMAGE_PIN,
        "worker_sha256": feature_schema.WORKER_SHA,
        "network": "none",
        "config_db_applied": False,
        "daemons_started": False,
        **report,
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
