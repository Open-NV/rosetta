"""Strict standard-community validation for synthetic IPv4 BGP UPDATEs."""

if "ipv4_update_attributes" not in globals():
    from .med_wire import ipv4_update_attributes


def require_export_community(payload: bytes, expected: bool) -> None:
    """Require the exact export community state on announced IPv4 NLRI.

    ``payload`` is an UPDATE body without the nineteen-byte BGP header. A
    withdrawal-only UPDATE or IPv4 end-of-rib marker has no export community
    state to check.
    """
    if not isinstance(expected, bool):
        raise ValueError("expected community state must be a boolean")
    announced, attributes = ipv4_update_attributes(payload)
    communities = []
    extended_or_large = False
    for flags, attribute_type, value in attributes:
        length = len(value)
        if attribute_type == 8:
            if flags not in (0xC0, 0xD0):
                raise ValueError(
                    "standard community has invalid optional, transitive, partial, or reserved flags"
                )
            if length == 0 or length % 4:
                raise ValueError("standard community attribute has invalid length")
            communities.extend(
                int.from_bytes(value[index : index + 4], "big") for index in range(0, length, 4)
            )
        elif attribute_type in (16, 25, 32):
            extended_or_large = True

    if not announced:
        return
    if extended_or_large:
        raise ValueError("announced IPv4 NLRI has extended or large communities")
    if expected:
        if communities != [(64512 << 16) | 120]:
            raise ValueError("IPv4 announcement must contain exactly standard community 64512:120")
    elif communities:
        raise ValueError("IPv4 announcement must not contain a standard community")
