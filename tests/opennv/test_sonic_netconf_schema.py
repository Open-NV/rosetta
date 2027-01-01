"""Offline replay of the isolated SONiC NETCONF schema trial."""

import hashlib
import json
from pathlib import Path

from lab.sonic import feature_schema
from lab.sonic import netconf_schema as probe

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "fixtures/captures/sonic/netconf-schema/trial-1.json"


def test_trial_report_and_provenance_replay_offline():
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    replay = probe.check({"results": report["results"], "presence": report["presence"]})
    assert replay["results"] == {
        "feature-enabled": "accepted",
        "feature-disabled": "accepted",
        "netconf-server-default-port-proposal": "accepted-unmodeled-preserved",
    }
    assert hashlib.sha256(feature_schema.WORKER.read_bytes()).hexdigest() == report["worker_sha256"]
    assert report["image_config_id"] == probe.IMAGE_PIN
    assert report["worker_sha256"] == feature_schema.WORKER_SHA
    assert report["network"] == "none"
    assert report["config_db_applied"] is False
    assert report["daemons_started"] is False
    assert report["presence"] == {
        "netconf_server_binary": False,
        "netconf_server_service_unit": False,
        "netconf_yang_models": [],
    }
