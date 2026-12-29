"""Strict RFC 8092 attribute checks for the isolated synthetic EOS peer."""

from __future__ import annotations


def _triples(values):
    if not isinstance(values, (tuple, list)):
        raise ValueError("expected large communities must be a sequence")
    result = []
    for item in values:
        if (
            not isinstance(item, (tuple, list))
            or len(item) != 3
            or any(type(part) is not int or not 0 <= part <= 0xFFFFFFFF for part in item)
        ):
            raise ValueError("large community must contain three unsigned 32-bit integers")
        result.append(tuple(item))
    if len(result) != len(set(result)):
        raise ValueError("duplicate expected large community")
    return result


def require_export_large_communities(payload: bytes, expected) -> None:
    """Require exact RFC 8092 values, and no other community attribute, on IPv4 NLRI."""
    expected_values = _triples(expected)
    announced, attributes = ipv4_update_attributes(payload)  # noqa: F821 - injected from med_wire
    large_values = []
    other_communities = []
    large_attributes = 0
    for flags, attribute_type, value in attributes:
        if attribute_type in (8, 16, 25):
            other_communities.append(attribute_type)
        if attribute_type != 32:
            continue
        large_attributes += 1
        if large_attributes != 1:
            raise ValueError("announcement contains repeated large-community attributes")
        if flags not in (0xC0, 0xD0, 0xE0, 0xF0):
            raise ValueError("large community has invalid flags")
        if not value or len(value) % 12:
            raise ValueError("large community attribute must contain 12-byte triples")
        large_values.extend(
            tuple(
                int.from_bytes(value[offset + part : offset + part + 4], "big")
                for part in (0, 4, 8)
            )
            for offset in range(0, len(value), 12)
        )
    if not announced:
        return
    if other_communities:
        raise ValueError("announcement contains another community attribute")
    if len(large_values) != len(set(large_values)):
        raise ValueError("announcement contains duplicate large communities")
    if sorted(large_values) != sorted(expected_values):
        raise ValueError("announcement large communities differ from the exact expected set")
