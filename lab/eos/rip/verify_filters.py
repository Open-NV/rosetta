"""Check a fixed cEOS RIP filter result before publishing its two projections."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import parse, translate
from opennv_rosetta.native import decode_json
from opennv_rosetta.references import check_references


def _require(ok):
    if not ok:
        raise ValueError("RIP filter report failed validation")


def verify(config_path: Path, exchange_path: Path, mode: str):
    _require(mode in ("a", "b", "c", "d"))
    rows = validate_report(config_path)
    _require(len(rows) == (8 if mode == "b" else 6))
    _require(all(status == "passed" for _, status, *_ in rows))
    config = decode_json(config_path.read_text())
    name = f"eos-rip-partner-{mode}-v1"
    _require(config["case_set_id"] == name and config["overall_status"] == "passed")
    source = "\n!\n".join("\n".join(c["readback"]) for c in config["cases"]) + "\n"
    model = parse("eos", source)
    _require(not check_references(model) and parse("eos", translate("eos", model)) == model)
    _require(exchange_path.stat().st_size < 16384)
    report = decode_json(exchange_path.read_text())
    timestamp = datetime.fromisoformat(report["captured_utc"])
    _require(timestamp > datetime.fromisoformat(config["captured_utc"]))
    connected = {
        "192.0.2.100/30": {"routeType": "connected", "interface": "Ethernet1"},
        "198.51.100.1/32": {"routeType": "connected", "interface": "Loopback101"},
        "198.51.100.2/32": {"routeType": "connected", "interface": "Loopback102"},
    }
    received, advertised = (
        ("203.0.113.0/25", "198.51.100.1/32")
        if mode == "a"
        else ("203.0.113.128/25", "198.51.100.2/32")
    )
    learned = {
        **connected,
        received: {"routeType": "RIP", "interface": "Ethernet1", "nexthopAddr": "192.0.2.102"},
    }
    worker = Path(__file__).with_name("peer_worker.py")
    expected = {
        "captured_utc": timestamp.isoformat(),
        "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "case_set_id": name,
        "worker_sha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
        "network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "raw_cli_retained": False,
        "data_forwarding_asserted": False,
        "advertised_to_guest": ["203.0.113.0/25", "203.0.113.128/25"],
        "expected_import": received,
        "expected_export": advertised,
        "verified_export_minimum_updates": 2,
        "minimum_update_separation_seconds": 5,
        "checks": {
            "before": connected,
            "learned": learned,
            "before_withdrawal": learned,
            "peer_received": advertised,
            "withdrawn": connected,
        },
    }
    _require(json.dumps(report, sort_keys=True) == json.dumps(expected, sort_keys=True))
    return model


def verify_window(config_path: Path, exchange_path: Path, mode: str):
    """Allow either outcome, with only observations from the bounded sampler."""
    from lab.eos.rip.window import script

    _require(mode in ("b", "c"))
    rows = validate_report(config_path)
    _require(len(rows) == (8 if mode == "b" else 6))
    _require(all(status == "passed" for _, status, *_ in rows))
    config = decode_json(config_path.read_text())
    name = f"eos-rip-partner-{mode}-v1"
    _require(config["case_set_id"] == name and config["overall_status"] == "passed")
    _require(exchange_path.stat().st_size < 16384)
    report = decode_json(exchange_path.read_text())
    captured = datetime.fromisoformat(report["observed_utc"])
    _require(captured > datetime.fromisoformat(config["captured_utc"]))
    imports = report["selected_after_each_pair"]
    exports = report["live_exports_elapsed_ms_and_mask"]
    _require(
        isinstance(imports, list)
        and len(imports) == 5
        and all(v in ("00", "01", "10", "11") for v in imports)
    )
    _require(isinstance(exports, list) and 2 <= len(exports) <= 64)
    last = -1
    for entry in exports:
        _require(isinstance(entry, list) and len(entry) == 2)
        ms, mask = entry
        _require(type(ms) is int and 0 <= ms <= 45000 and ms >= last and mask in ("01", "10", "11"))
        last = ms
    _require(last - exports[0][0] >= 5000)
    good = all(v == "01" for v in imports) and all(v == "01" for _, v in exports)
    expected = {
        "case_set_id": name,
        "observed_utc": captured.isoformat(),
        "network_mode": "none",
        "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
        "worker_sha256": hashlib.sha256(script().encode()).hexdigest(),
        "settle_seconds": 15,
        "import_bit_order": ["203.0.113.0/25", "203.0.113.128/25"],
        "export_bit_order": ["198.51.100.1/32", "198.51.100.2/32"],
        "before": "00",
        "selected_after_each_pair": imports,
        "live_exports_elapsed_ms_and_mask": exports,
        "after_withdrawal": "00",
        "expected_mask": "01",
        "passed_policy_check": good,
        "packet_forwarding_tested": False,
    }
    _require(json.dumps(report, sort_keys=True) == json.dumps(expected, sort_keys=True))
    return expected
