"""Guard short-name indexing used by merge and semantic comparison."""

from opennv_rosetta.model import KEYS, ListNode, datamodel


def test_registered_list_keys_match_all_schema_locations():
    def verify(node):
        if isinstance(node, ListNode) and node.name in KEYS:
            assert KEYS[node.name] == tuple(key[0] for key in node.keys), node.name
        for child in getattr(node, "children", ()):
            verify(child)

    verify(datamodel().schema)
