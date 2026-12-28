"""Guard the distribution-specific SONiC MAC ACL evidence scope."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.sonic_paths import validate

CASES = Path(__file__).parents[2] / "fixtures/research/sonic.json"


@pytest.mark.parametrize(
    "suffix,kind,field,ip_type",
    [
        ("source-match", "L3", "SRC_MAC", "IP"),
        ("destination-v6", "L3V6", "DST_MAC", "IPV6ANY"),
    ],
)
def test_netberg_mac_acl_keeps_vendor_scope_and_unverified_tables(suffix, kind, field, ip_type):
    rows = json.loads(CASES.read_text())
    case = next(row for row in rows if row["id"] == "sonic-netberg-mac-acl-" + suffix)
    assert "Netberg SONiC sonic-broadcom-202311.n0" in case["assumption"]
    database = json.loads(case["native"])
    ((name, table),) = database["ACL_TABLE"].items()
    assert table["type"] == kind and table["stage"] == "ingress"
    rule = database["ACL_RULE"][name + "|RULE_10"]
    assert rule[field].startswith("02:00:5e:")
    assert rule["PACKET_ACTION"] == "DROP" and rule["IP_TYPE"] == ip_type
    result = validate(case["native"])
    assert result.unverified_tables == 2
    assert result.unverified_fields == 8
    assert result.invalid_fields == 0
    assert result.known_tables == 0
