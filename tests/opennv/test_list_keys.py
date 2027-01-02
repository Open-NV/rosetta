"""Guard short-name indexing used by merge and semantic comparison."""

from opennv_rosetta.model import KEYS, ListNode, datamodel, list_key_fields


def test_registered_list_keys_match_all_schema_locations():
    def verify(node):
        if isinstance(node, ListNode) and node.name in KEYS:
            expected = tuple(key[0] for key in node.keys)
            fields = {child.name for child in node.children}
            assert list_key_fields(node.name, fields) == expected, node.name
        for child in getattr(node, "children", ()):
            verify(child)

    verify(datamodel().schema)


def test_packaged_yang_library_selects_the_latest_revision():
    """A local schema change and the released library must identify the same revision."""
    import json
    import re
    from importlib.resources import files

    yang = files("opennv_rosetta").joinpath("yang")
    library = json.loads(yang.joinpath("library.json").read_text(encoding="utf-8"))
    state = library["ietf-yang-library:modules-state"]
    (selected,) = [entry for entry in state["module"] if entry["name"] == "opennv-rosetta"]
    text = yang.joinpath("opennv-rosetta.yang").read_text(encoding="utf-8")
    revisions = re.findall(r"^  revision (\d{4}-\d{2}-\d{2}) \{", text, flags=re.MULTILINE)
    assert revisions and revisions == sorted(set(revisions), reverse=True)
    assert selected["revision"] == revisions[0]
    assert state["module-set-id"] == "opennv-rosetta-" + revisions[0]
