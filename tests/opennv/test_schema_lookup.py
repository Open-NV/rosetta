"""A search hint never counts as a tested feature."""

from tools.feature_paths import guide, matches, references, selectors
from tools.inventory import PLATFORMS, read_features

FEATURES = {row["feature"]: row for row in read_features()}


def test_exact_schema_path_hints_are_bound_to_the_selected_model():
    lookup = references(FEATURES, PLATFORMS)
    assert len(lookup) > 600
    assert set(p for p, _ in lookup) == set(PLATFORMS) - {"ios"}
    for platform, expected in {
        "nxos": "System/name",
        "iosxr": "hostname/system-network-name",
        "iosxe": "native/hostname",
        "sonic": "sonic-device_metadata/DEVICE_METADATA/localhost/hostname",
        "eos": "system/config/hostname",
        "vyos": "system/host-name",
    }.items():
        assert lookup[platform, "Hostname"][1]["path"] == expected
    report = guide(read_features(), PLATFORMS)
    assert len({a for a, _ in lookup.values()}) == len(lookup)
    for anchor, _ in lookup.values():
        assert f'<a id="match-{anchor}"></a>' in report


def test_whole_segments_and_unrelated_models():
    index = selectors(FEATURES)
    for path, nonmatch in [
        ("native/ip/ospfv3/name", "OSPFv2"),
        ("System/snmp-items/lclUser-items/User-list/userName", "Local users and RBAC"),
        ("sonic-queue/QUEUE/VOQ_QUEUE_LIST/hostname", "Hostname"),
        ("tracks/track/type/bgp/neighbor/address-family", "Neighbors"),
        ("native/mac/access-list/extended/name", "Extended IPv4 ACLs"),
    ]:
        assert nonmatch not in {name for name, _, _ in matches(path, index)}
