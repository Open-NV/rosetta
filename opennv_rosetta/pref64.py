"""Validation for IPv6 prefixes carried in RFC 8781 PREF64 options."""

from ipaddress import ip_network

from .model import ConfigError, ip

PREFIX_LENGTHS = frozenset({32, 40, 48, 56, 64, 96})


def prefix(value):
    """Return a canonical IPv6 PREF64 network prefix.

    RFC 8781 encodes only the six listed prefix lengths. Input must be a
    network address in canonical network notation, with no host bits set.
    """
    canonical = ip(value, kind="network", family=6)
    if ip_network(canonical).prefixlen not in PREFIX_LENGTHS:
        raise ConfigError("Unsupported RFC 8781 PREF64 prefix length")
    return canonical
