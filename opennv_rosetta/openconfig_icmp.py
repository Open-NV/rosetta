"""Exact ICMPv6 message matches in the OpenConfig IPv6 ACL subtree."""

from .acl import EOS_IPV6_MESSAGES
from .model import ConfigError

_PREFIX = "openconfig-icmpv6-types:"
_TYPES = {
    1: "DESTINATION_UNREACHABLE",
    2: "PACKET_TOO_BIG",
    3: "TIME_EXCEEDED",
    4: "PARAMETER_PROBLEM",
    128: "ECHO_REQUEST",
    129: "ECHO_REPLY",
    130: "MULTICAST_LISTENER_QUERY",
    131: "MULTICAST_LISTENER_REPORT",
    132: "MULTICAST_LISTENER_DONE",
    133: "ROUTER_SOLICITATION",
    134: "ROUTER_ADVERTISEMENT",
    135: "NEIGHBOR_SOLICITATION",
    136: "NEIGHBOR_ADVERTISEMENT",
    137: "REDIRECT",
    143: "VERSION2_MULTICAST_LISTENER",
}
_CODES = {
    1: (
        "DST_UNREACHABLE_NO_ROUTE_TO_DST",
        "DST_UNREACHABLE_DST_ADMIN_PROHIBITED",
        "DST_UNREACHABLE_BEYOND_SCOPE_OF_SRC",
        "DST_UNREACHABLE_ADDR",
        "DST_UNREACHABLE_PORT",
        "DST_UNREACHABLE_SRC_ADDR_FAILED_POLICY",
        "DST_UNREACHABLE_REJECT_ROUTE_TO_DST",
        "DST_UNREACHABLE_ERR_IN_SRC_ROUTING_HDR",
        "DST_UNREACHABLE_HDRS_TOO_LONG",
    ),
    3: ("TIME_EXCEEDED_HOP_LIMIT", "TIME_EXCEEDED_FRAGMENT_REASSEMBLY"),
    4: (
        "PARAM_PROBLEM_ERR_HDR_FIELD",
        "PARAM_PROBLEM_UNRECOGNIZED_NET_HDR_TYPE",
        "PARAM_PROBLEM_UNRECOGNIZED_IPV6_OPT",
        "PARAM_PROBLEM_INCOMPLETE_HDR_CHAIN",
        "PARAM_PROBLEM_SR_UPPER_HDR_ERR",
        "PARAM_PROBLEM_UNRECOGNIZED_NEXT_HDR_TYPE",
        "PARAM_PROBLEM_EXT_HDR_TOO_BIG",
        "PARAM_PROBLEM_EXT_HDR_CHAIN_TOO_LONG",
        "PARAM_PROBLEM_TOO_MANY_EXT_HDRS",
        "PARAM_PROBLEM_TOO_MANY_OPTS",
        "PARAM_PROBLEM_OPT_TOO_BIG",
    ),
    **{i: (_TYPES[i] + "_NO_CODE",) for i in (2, *range(128, 138))},
}
_CISCO = {
    "nd-ns": (135, None),
    "nd-na": (136, None),
    "echo-request": (128, None),
    "echo-reply": (129, None),
    "destination-unreachable": (1, None),
    "no-route": (1, 0),
    "no-admin": (1, 1),
    "beyond-scope": (1, 2),
    "port-unreachable": (1, 4),
    "packet-too-big": (2, None),
    "time-exceeded": (3, None),
    "hop-limit": (3, 0),
    "reassembly-timeout": (3, 1),
    "parameter-problem": (4, None),
    "mld-query": (130, None),
    "mld-report": (131, None),
    "mld-reduction": (132, None),
    "router-solicitation": (133, None),
    "router-advertisement": (134, None),
    "mldv2": (143, None),
}
_IDS = {_PREFIX + name: i for i, name in _TYPES.items()}
_CODE_IDS = {
    (i, _PREFIX + name): code for i, names in _CODES.items() for code, name in enumerate(names)
}


def _require(ok):
    if not ok:
        raise ConfigError("Unsupported ICMPv6 message type, code or target")


def numbers(config):
    """An omitted code matches every code, even for types with a defined code zero."""
    _require(isinstance(config, dict) and config.keys() in ({"type"}, {"type", "code"}))
    key = config["type"]
    _require(isinstance(key, str) and key in _IDS)
    number = _IDS[key]
    if "code" not in config:
        return number, None
    code = config["code"]
    _require(isinstance(code, str) and (number, code) in _CODE_IDS)
    return number, _CODE_IDS[number, code]


def export(entry, platform):
    """Reject mixed spellings and match only recognized numeric values and names."""
    _require(platform != "iosxe_sdwan")
    if platform in {"eos", "sonic", "vyos"}:
        _require(entry["protocol"] == "icmpv6")
    if "icmp-type" in entry:
        _require("icmp-code" not in entry and "icmp-type-number" not in entry)
        names = EOS_IPV6_MESSAGES if platform == "eos" else _CISCO
        name = entry["icmp-type"]
        _require(name in names)
        number, code = names[name]
    else:
        number = entry.get("icmp-type-number")
        code = entry.get("icmp-code")
    _require(type(number) is int and number in _TYPES)
    config = {"type": _PREFIX + _TYPES[number]}
    if code is not None:
        _require(type(code) is int and 0 <= code < len(_CODES.get(number, ())))
        config["code"] = _PREFIX + _CODES[number][code]
    return config


def native(config, platform):
    """Build the native selector without inferring an implicit neighbor exception."""
    _require(platform != "iosxe_sdwan")
    number, code = numbers(config)
    protocol = "icmpv6" if platform in {"eos", "sonic", "vyos"} else "icmp"
    if platform in {"ios", "iosxe", "nxos"} and number in (135, 136) and code is None:
        return {"protocol": protocol, "icmp-type": "nd-ns" if number == 135 else "nd-na"}
    fields = {"protocol": protocol, "icmp-type-number": number}
    if code is not None:
        _require(platform != "vyos")
        fields["icmp-code"] = code
    return fields
