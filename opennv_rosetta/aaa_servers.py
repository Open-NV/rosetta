"""Typed, non-secret RADIUS and TACACS+ server configuration subset.

This module intentionally excludes local users, shared secrets, key-encryption
controls, line bindings, live policy decisions and accounting delivery.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import asdict, dataclass
from ipaddress import ip_address

from . import vyos_aaa
from .model import ConfigError
from .native import decode_json

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos", "sonic"}
PROTOCOLS = {"radius", "tacacs+"}
_WIRED_KINDS = {"authentication-dot1x", "authorization-network", "accounting-dot1x"}
_IOS = {"ios", "iosxe", "iosxe_sdwan"}
_COMMAND_KINDS = {"authorization-commands", "accounting-commands"}
_ACCOUNTING = {"accounting-" + k for k in ("exec", "network", "system", "connection", "commands")}
_ACCOUNTING_MODES = ("start-stop", "stop-only", "none")
_METHOD_KINDS = (
    _WIRED_KINDS | _COMMAND_KINDS | _ACCOUNTING | {"authentication-login", "authorization-exec"}
)
_POLICY_COMMAND = re.compile(
    r"aaa (authorization commands|accounting (?:commands|exec|network|connection|system)) (.+)"
)
_METHOD_COMMAND = re.compile(
    r"aaa (authentication login|authorization exec|authentication dot1x|authorization network|accounting dot1x) (\S+) (.+)"
)
SECRET_WORDS = re.compile(
    r"(?:^|[-_ ])(?:key|secret|passkey|password|credential|token)(?:$|[-_ ])", re.I
)
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def _fail(message="Unsupported or secret-bearing AAA configuration"):
    raise ConfigError(message)


def _address(value):
    if not isinstance(value, str) or not value or value != value.strip() or "%" in value:
        _fail("Invalid AAA server address")
    try:
        return str(ip_address(value))
    except (ValueError, TypeError):
        if re.fullmatch(r"[0-9.]+", value):
            _fail("Invalid AAA server address")
        labels = value.rstrip(".").split(".")
        if (
            len(value) > 253
            or not labels
            or any(
                not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                for label in labels
            )
        ):
            _fail("Invalid AAA server address")
        return value.rstrip(".").lower()


def _integer(value, low, high, field_name):
    if (
        isinstance(value, bool)
        or not isinstance(value, (str, int))
        or not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})", str(value))
    ):
        _fail(f"Invalid {field_name}")
    number = int(value)
    if not low <= number <= high:
        _fail(f"Invalid {field_name}")
    return number


@dataclass(frozen=True)
class Server:
    protocol: str
    address: str
    name: str | None = None
    port: int | None = None
    auth_port: int | None = None
    accounting_port: int | None = None
    timeout: int | None = None
    retransmit: int | None = None
    priority: int | None = None
    disabled: bool = False
    vrf: str | None = None


@dataclass(frozen=True)
class Group:
    protocol: str
    name: str
    members: tuple[str, ...]
    vrf: str | None = None
    named_members: tuple[str, ...] = ()


@dataclass(frozen=True)
class MethodList:
    profile: str
    kind: str
    name: str
    methods: tuple[str, ...]
    accounting_mode: str | None = None
    broadcast: bool | None = None
    privilege_level: int | None = None
    implicit_default: bool | None = None
    broadcast_logger: bool | None = None

    def candidate(self):
        data = {"profile": self.profile, "kind": self.kind, "name": self.name}
        if self.methods:
            data["method"] = list(self.methods)
        for key in (
            "accounting_mode",
            "broadcast",
            "privilege_level",
            "implicit_default",
            "broadcast_logger",
        ):
            value = getattr(self, key)
            if value is not None:
                data[key.replace("_", "-")] = value
        return data


def _candidate_lists(rows):
    result = {}
    for row in rows:
        key = "command-method-list" if row.kind in _COMMAND_KINDS else "method-list"
        result.setdefault(key, []).append(row.candidate())
    return result


def _validate_policy(row, radius_groups):
    command = row.kind in _COMMAND_KINDS
    accounting = row.kind in _ACCOUNTING
    managed = row.profile == "iosxe_sdwan"
    if command:
        if type(row.privilege_level) is not int or not 0 <= row.privilege_level <= 15:
            _fail("Command methods require a privilege level from 0 to 15")
    elif row.privilege_level is not None:
        _fail("Unexpected AAA privilege level")
    if row.implicit_default is not None and not (
        accounting and managed and row.name == "default" and row.implicit_default is True
    ):
        _fail("Only managed default accounting can omit the list name")
    if row.broadcast_logger is not None and not (
        row.broadcast_logger is True
        and managed
        and row.kind == "accounting-commands"
        and row.accounting_mode == "start-stop"
        and len(row.methods) == 2
    ):
        _fail("Expected two managed command accounting groups for broadcast logger")
    if row.kind == "accounting-dot1x":
        if row.accounting_mode != "start-stop" or (
            row.broadcast is not None and row.broadcast is not True
        ):
            _fail("Expected dot1x start-stop accounting with optional broadcast")
    elif not accounting and (row.accounting_mode is not None or row.broadcast is not None):
        _fail("Accounting options require an accounting list")
    if not (command or accounting):
        return
    if row.profile not in _IOS:
        _fail("Unsupported AAA policy profile")
    if row.name.lower() in (*_ACCOUNTING_MODES, "broadcast", "group", "local", "if-authenticated"):
        _fail("Ambiguous AAA list name")
    if accounting:
        if (managed or row.kind == "accounting-system") and row.name != "default":
            _fail("This accounting scope requires the default list")
        if row.accounting_mode not in _ACCOUNTING_MODES:
            _fail("Unsupported accounting mode")
        if row.accounting_mode == "none" and (managed or row.methods or row.broadcast is not None):
            _fail("Disabled autonomous accounting accepts no destinations")
        if row.broadcast is not None and (managed or row.broadcast is not True):
            _fail("Broadcast requires autonomous accounting")
        if any(not method.startswith("group ") for method in row.methods):
            _fail("Accounting requires server groups")
    else:
        for index, method in enumerate(row.methods):
            if method.startswith("group "):
                if method == "group radius" or method[6:] in radius_groups:
                    _fail("Command authorization requires TACACS+ server groups")
            elif (
                method not in ("local", "none", "if-authenticated")
                or (managed and method == "if-authenticated")
                or index != len(row.methods) - 1
            ):
                _fail("Unexpected command authorization fallback")


def _parse_list(platform, match):
    kind = match[1].replace(" ", "-")
    privilege = implicit = mode = broadcast = logger = None
    if match.re is _POLICY_COMMAND:
        words = match[2].split()
        if kind in _COMMAND_KINDS:
            if not words or not re.fullmatch(r"[0-9]|1[0-5]", words[0]):
                _fail("Invalid command privilege level")
            privilege = int(words.pop(0))
        if not words:
            _fail("Missing AAA list")
        if kind in _ACCOUNTING and words[0] in _ACCOUNTING_MODES:
            name, implicit = "default", True
        else:
            name = words.pop(0)
    else:
        name, words = match[2], match[3].split()
    if kind in _ACCOUNTING or kind == "accounting-dot1x":
        if not words or words[0] not in _ACCOUNTING_MODES:
            _fail("Missing accounting mode")
        mode = words.pop(0)
        if words and words[0] == "broadcast":
            words.pop(0)
            broadcast = True
    if kind == "accounting-commands" and len(words) == 6 and words[2:4] == ["broadcast", "logger"]:
        logger = True
        del words[2:4]
    methods = []
    fields = iter(words)
    for word in fields:
        if word == "group":
            group = next(fields, "")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}", group):
                _fail("Invalid AAA method group")
            methods.append("group " + group)
        elif word == "local" or (
            kind == "authorization-commands" and word in ("none", "if-authenticated")
        ):
            methods.append(word)
        else:
            _fail("Unsupported AAA method")
    return MethodList(
        platform, kind, name, tuple(methods), mode, broadcast, privilege, implicit, logger
    )


@dataclass(frozen=True)
class AAAConfig:
    servers: tuple[Server, ...] = ()
    groups: tuple[Group, ...] = ()
    source_address: str | None = None
    enabled: bool = False
    method_lists: tuple[MethodList, ...] = ()
    vyos_login: dict | None = None
    eos_endpoints: dict | None = None
    xe_tacacs: dict | None = None
    xr_radius: dict | None = None

    def data(self):
        return asdict(self)

    def candidate(self):
        """Return the OpenNV device-level YANG shape."""
        names = {"auth_port": "auth-port", "accounting_port": "accounting-port"}
        return {
            "server": [
                {
                    names.get(key, key): (
                        value.replace("tacacs+", "tacacs-plus") if key == "protocol" else value
                    )
                    for key, value in asdict(row).items()
                    if value is not None and (key != "disabled" or value)
                }
                for row in self.servers
            ],
            "group": [
                {
                    "protocol": row.protocol.replace("tacacs+", "tacacs-plus"),
                    "name": row.name,
                    "member": list(row.members),
                    **({"vrf": row.vrf} if row.vrf else {}),
                    **({"named-member": list(row.named_members)} if row.named_members else {}),
                }
                for row in self.groups
            ],
            **({"enabled": True} if self.enabled else {}),
            **_candidate_lists(self.method_lists),
            **({"source-address": self.source_address} if self.source_address else {}),
            **({"vyos-login": deepcopy(self.vyos_login)} if self.vyos_login else {}),
            **({"eos-endpoints": deepcopy(self.eos_endpoints)} if self.eos_endpoints else {}),
            **({"xr-radius": deepcopy(self.xr_radius)} if self.xr_radius else {}),
            **({"xe-tacacs": deepcopy(self.xe_tacacs)} if self.xe_tacacs else {}),
        }


def _server(protocol, address, name=None, **kwargs):
    if not isinstance(protocol, str) or protocol not in PROTOCOLS:
        _fail()
    if name is not None and (not isinstance(name, str) or not _NAME.fullmatch(name)):
        _fail("Invalid AAA server name")
    address = _address(address)
    limits = {
        "port": (1, 65535),
        "auth_port": (1, 65535),
        "accounting_port": (1, 65535),
        "timeout": (1, 240),
        "retransmit": (0, 10),
        "priority": (1, 255),
    }
    for key, value in list(kwargs.items()):
        if key in limits and value is not None:
            kwargs[key] = _integer(value, *limits[key], key)
    if set(kwargs) - set(limits) - {"disabled", "vrf"}:
        _fail()
    if "disabled" in kwargs and not isinstance(kwargs["disabled"], bool):
        _fail("Invalid disabled flag")
    if kwargs.get("vrf") is not None and (
        not isinstance(kwargs["vrf"], str) or not _NAME.fullmatch(kwargs["vrf"])
    ):
        _fail("Invalid AAA VRF")
    return Server(protocol, address, name, **kwargs)


def validate(config):
    if not isinstance(config, AAAConfig):
        _fail("Expected typed AAA configuration")
    if (
        not isinstance(config.servers, tuple)
        or not isinstance(config.groups, tuple)
        or not isinstance(config.method_lists, tuple)
        or not isinstance(config.enabled, bool)
    ):
        _fail("Invalid AAA collection type")
    for server in config.servers:
        if not isinstance(server, Server):
            _fail("Invalid AAA server object")
        normalized = _server(
            server.protocol,
            server.address,
            server.name,
            port=server.port,
            auth_port=server.auth_port,
            accounting_port=server.accounting_port,
            timeout=server.timeout,
            retransmit=server.retransmit,
            priority=server.priority,
            disabled=server.disabled,
            vrf=server.vrf,
        )
        if normalized != server:
            _fail("Noncanonical AAA server object")
    server_ids = {(s.protocol, s.name or s.address) for s in config.servers}
    address_ids = {(s.protocol, s.address) for s in config.servers}
    named_ids = {(s.protocol, s.name) for s in config.servers if s.name}
    if len(server_ids) != len(config.servers):
        _fail("Duplicate AAA server")
    if len(address_ids) != len(config.servers):
        _fail("Duplicate AAA server address")
    for group in config.groups:
        if (
            not isinstance(group, Group)
            or not isinstance(group.protocol, str)
            or group.protocol not in PROTOCOLS
            or not isinstance(group.name, str)
            or not _NAME.fullmatch(group.name)
            or not isinstance(group.members, tuple)
            or not group.members
            or any(not isinstance(member, str) for member in group.members)
            or not isinstance(group.named_members, tuple)
            or any(not isinstance(member, str) for member in group.named_members)
        ):
            _fail("Invalid AAA group object")
    group_ids = {(g.protocol, g.name) for g in config.groups}
    if len(group_ids) != len(config.groups):
        _fail("Duplicate AAA group")
    for group in config.groups:
        if group.vrf is not None and (
            not isinstance(group.vrf, str) or not _NAME.fullmatch(group.vrf)
        ):
            _fail("Invalid AAA group VRF")
        if len(set(group.members)) != len(group.members):
            _fail("Duplicate AAA group member")
        named = set(group.named_members)
        if (
            len(named) != len(group.named_members)
            or tuple(member for member in group.members if member in named) != group.named_members
            or any((group.protocol, member) not in named_ids for member in named)
        ):
            _fail("Invalid named AAA group members")
        resolved_members = set()
        for member in group.members:
            if not isinstance(member, str) or not _NAME.fullmatch(member):
                _fail("Invalid AAA group member")
            named_server = (group.protocol, member)
            server_id = (
                named_server if named_server in server_ids else (group.protocol, _address(member))
            )
            if server_id not in server_ids:
                _fail("AAA group references an undefined server")
            if server_id in resolved_members:
                _fail("Duplicate AAA group member")
            resolved_members.add(server_id)
    method_ids = set()
    group_names = [g.name for g in config.groups]
    profiles = {
        row.profile
        for row in config.method_lists
        if isinstance(row, MethodList) and isinstance(row.profile, str)
    }
    vyos_aaa.validate(config.vyos_login, config.source_address)
    if config.vyos_login is not None and (profiles or config.enabled or config.groups):
        _fail("Mixed VyOS and CLI login controls")
    if config.eos_endpoints is not None:
        from . import eos_aaa

        if (
            config.servers
            or config.groups
            or config.source_address
            or config.enabled
            or config.vyos_login is not None
            or config.xe_tacacs is not None
            or profiles - {"eos"}
        ):
            _fail("Mixed EOS AAA representations")
        if not isinstance(config.eos_endpoints, dict) or not config.eos_endpoints.get("eos-host"):
            _fail("Missing EOS host declarations")
        eos_aaa.render(config.eos_endpoints)
        group_names.extend(g["name"] for g in config.eos_endpoints.get("eos-group", []))
    if config.xe_tacacs is not None:
        from . import xe_tacacs

        xe_tacacs.render(config.xe_tacacs)
        if (
            config.source_address
            or config.vyos_login is not None
            or profiles - {config.xe_tacacs["profile"]}
            or any(s.protocol == "tacacs+" for s in (*config.servers, *config.groups))
        ):
            _fail("Mixed IOS XE TACACS+ profiles")
        group_names.extend(g["name"] for g in config.xe_tacacs.get("server-group", []))
    if config.xr_radius is not None:
        from . import xr_radius

        xr_radius.render(config.xr_radius)
        if (
            config.enabled
            or config.source_address
            or config.vyos_login is not None
            or config.xe_tacacs is not None
            or config.eos_endpoints is not None
            or profiles - {"iosxr"}
            or any(s.protocol == "radius" for s in (*config.servers, *config.groups))
        ):
            _fail("Mixed IOS XR RADIUS profiles")
        group_names.extend(g["name"] for g in config.xr_radius.get("radius-group", []))
    if len(group_names) != len(set(group_names)):
        _fail("Ambiguous AAA group name")
    groups_by_name = set(group_names)
    radius_groups = {group.name for group in config.groups if group.protocol == "radius"}
    for row in config.method_lists:
        if not isinstance(row, MethodList):
            _fail("Invalid AAA method list")
        if not isinstance(row.profile, str) or row.profile not in {
            "ios",
            "iosxe",
            "iosxe_sdwan",
            "iosxr",
            "nxos",
            "eos",
            "sonic",
        }:
            _fail("Unsupported AAA method-list profile")
        if not isinstance(row.kind, str) or row.kind not in _METHOD_KINDS:
            _fail("Unsupported AAA method-list kind")
        if row.kind == "authorization-exec" and row.profile == "nxos":
            _fail("NX-OS EXEC authorization is outside this subset")
        if not isinstance(row.name, str) or not _NAME.fullmatch(row.name):
            _fail("Invalid AAA method-list name")
        if row.profile in {"nxos", "eos"} and row.name not in {"default", "console"}:
            _fail("Unsupported AAA connection list name")
        # NX-OS does not use an explicit local suffix after a server group.
        # Keep multi-group NX-OS syntax outside this conservative subset.
        maximum = 1 if row.profile == "nxos" else (None if row.profile == "eos" else 4)
        if (
            not isinstance(row.methods, tuple)
            or (not row.methods and not (row.kind in _ACCOUNTING and row.accounting_mode == "none"))
            or (maximum is not None and len(row.methods) > maximum)
            or any(not isinstance(method, str) for method in row.methods)
        ):
            _fail("Invalid AAA method order")
        if len(set(row.methods)) != len(row.methods):
            _fail("Duplicate AAA method")
        _validate_policy(row, radius_groups)
        if row.kind in _WIRED_KINDS:
            if row.profile not in {"ios", "iosxe"}:
                _fail("Wired AAA method lists require a Catalyst IOS or IOS XE profile")
            if (
                row.profile == "ios"
                and row.kind != "accounting-dot1x"
                and (row.name != "default" or row.methods != ("group radius",))
            ):
                _fail(
                    "Classic Catalyst authentication and network authorization require the default RADIUS list"
                )
            for method in row.methods:
                if method != "group radius" and (
                    not method.startswith("group ")
                    or method[6:] not in radius_groups
                    or method[6:].lower() in {"tacacs+", "radius"}
                ):
                    _fail("Wired AAA methods require RADIUS server groups")
        if row.profile == "sonic":
            if row.kind != "authentication-login" or row.name != "authentication":
                _fail("Unsupported SONiC AAA function")
            if "default" in row.methods and row.methods != ("default",):
                _fail("Ambiguous SONiC AAA default selection")
        for method in row.methods:
            if row.profile == "sonic":
                if method not in {"local", "radius", "ldap", "default"}:
                    _fail("Unsupported SONiC login method or missing external credentials")
                continue
            if method == "local" or (
                row.kind == "authorization-commands" and method in ("none", "if-authenticated")
            ):
                continue
            match = re.fullmatch(r"group ([A-Za-z0-9][A-Za-z0-9_.+-]{0,63})", method)
            if not match:
                _fail("Unsupported AAA method")
            group = match[1]
            if group in {"radius", "tacacs+"}:
                if group in groups_by_name:
                    _fail("AAA built-in group conflicts with a named group")
            elif group not in groups_by_name:
                _fail("AAA method needs a unique named server group")
        key = (row.profile, row.kind, row.privilege_level, row.name)
        if key in method_ids:
            _fail("Duplicate AAA method list")
        method_ids.add(key)
    profiles = {row.profile for row in config.method_lists}
    if len(profiles) > 1 or (config.enabled and profiles - {"ios", "iosxe"}):
        _fail("Inconsistent AAA method-list profiles")
    if config.source_address is not None:
        if not isinstance(config.source_address, str) or "%" in config.source_address:
            _fail("Invalid AAA source address")
        try:
            if str(ip_address(config.source_address)) != config.source_address:
                _fail("Noncanonical AAA source address")
        except ValueError:
            _fail("Invalid AAA source address")
    return config


def from_data(data):
    if not isinstance(data, dict) or set(data) - {
        "servers",
        "groups",
        "source_address",
        "enabled",
        "method_lists",
        "vyos_login",
        "eos_endpoints",
        "xe_tacacs",
        "xr_radius",
    }:
        _fail("Invalid AAA data")
    if not isinstance(data.get("servers", []), (list, tuple)) or not isinstance(
        data.get("groups", []), (list, tuple)
    ):
        _fail("Invalid AAA collection")
    servers = []
    for row in data.get("servers", []):
        if not isinstance(row, dict) or set(row) - {
            "protocol",
            "address",
            "name",
            "port",
            "auth_port",
            "accounting_port",
            "timeout",
            "retransmit",
            "priority",
            "disabled",
            "vrf",
        }:
            _fail("Invalid AAA server fields")
        protocol = row.get("protocol")
        kwargs = {k: v for k, v in row.items() if k not in {"protocol", "address", "name"}}
        servers.append(_server(protocol, row.get("address"), row.get("name"), **kwargs))
    groups = []
    for row in data.get("groups", []):
        if not isinstance(row, dict) or set(row) - {
            "protocol",
            "name",
            "members",
            "vrf",
            "named_members",
        }:
            _fail("Invalid AAA group fields")
        members = row.get("members", [])
        named_members = row.get("named_members", [])
        if not isinstance(members, (list, tuple)) or not isinstance(named_members, (list, tuple)):
            _fail("Invalid AAA group members")
        groups.append(
            Group(
                row.get("protocol"),
                row.get("name"),
                tuple(members),
                row.get("vrf"),
                tuple(named_members),
            )
        )
    method_lists = []
    if not isinstance(data.get("method_lists", []), (list, tuple)):
        _fail("Invalid AAA method-list collection")
    for row in data.get("method_lists", []):
        if not isinstance(row, dict) or set(row) - {
            "accounting_mode",
            "broadcast",
            "privilege_level",
            "implicit_default",
            "broadcast_logger",
        } != {
            "profile",
            "kind",
            "name",
            "methods",
        }:
            _fail("Invalid AAA method-list fields")
        if not isinstance(row["methods"], (list, tuple)) or any(
            not isinstance(method, str) for method in row["methods"]
        ):
            _fail("Invalid AAA method order")
        method_lists.append(
            MethodList(
                row["profile"],
                row["kind"],
                row["name"],
                tuple(row["methods"]),
                row.get("accounting_mode"),
                row.get("broadcast"),
                row.get("privilege_level"),
                row.get("implicit_default"),
                row.get("broadcast_logger"),
            )
        )
    enabled = data.get("enabled", False)
    if not isinstance(enabled, bool):
        _fail("Invalid AAA activation flag")
    return validate(
        AAAConfig(
            tuple(servers),
            tuple(groups),
            data.get("source_address"),
            enabled,
            tuple(method_lists),
            deepcopy(data.get("vyos_login")),
            deepcopy(data.get("eos_endpoints")),
            deepcopy(data.get("xe_tacacs")),
            deepcopy(data.get("xr_radius")),
        )
    )


def _opts(tokens, *, allow):
    result = {}
    i = 0
    names = {
        "auth-port": "auth_port",
        "acct-port": "accounting_port",
        "port": "port",
        "timeout": "timeout",
        "retransmit": "retransmit",
        "priority": "priority",
    }
    while i < len(tokens):
        key = tokens[i]
        if key not in names or names[key] not in allow or i + 1 >= len(tokens):
            _fail()
        name = names[key]
        if name in result:
            _fail("Duplicate AAA server option")
        result[name] = tokens[i + 1]
        i += 2
    return result


def _extended_sections(platform, text):
    """Preserve endpoint-specific syntax without consuming method lists."""
    if platform not in {"eos", "iosxe", "iosxe_sdwan", "iosxr"}:
        return text, {}
    lines = text.splitlines()
    if platform == "iosxr":
        starts = ("radius-server host ", "aaa group server radius ")
        extended = any(line.startswith(starts) for line in lines)
    elif platform == "eos":
        hosts = [
            (line.split()[0], _address(line.split()[2]))
            for line in lines
            if re.match(r"^(?:radius|tacacs)-server host \S+", line)
        ]
        # The port(s) in a group reference must resolve to the same EOS
        # endpoint, even if the reference omits them and thus selects defaults.
        qualified_group = any(line.startswith("aaa group server ") for line in lines) and any(
            re.match(r"^(?:radius|tacacs)-server host \S+ .*(?:port|vrf) ", line) for line in lines
        )
        extended = (
            qualified_group
            or len(hosts) != len(set(hosts))
            or any(
                re.search(
                    r"^(?:(?:radius|tacacs)-server host \S+ .*(?:timeout|single-connection|vrf|port 0\b)|\s+server \S+ (?:port|auth-port|acct-port|vrf) )",
                    line,
                )
                for line in lines
            )
        )
        starts = ("radius-server host ", "tacacs-server host ", "aaa group server ")
    else:
        extended = any(line.startswith("tacacs server ") for line in lines)
        if platform == "iosxe_sdwan" and any(
            line.startswith("aaa group server tacacs+ ") for line in lines
        ):
            extended = extended or any(line.strip().startswith("server-private ") for line in lines)
        starts = ("tacacs server ", "aaa group server tacacs+ ")
    if not extended:
        return text, {}
    selected, rest = [], []
    active = False
    for line in lines:
        if not line.strip():
            continue
        if not line[:1].isspace() or line.strip() == "!":
            active = line.startswith(starts)
        (selected if active else rest).append(line)
    if not selected:
        _fail()
    remainder = "\n".join(rest)
    if platform == "iosxr":
        from . import xr_radius

        return remainder, {"xr_radius": xr_radius.parse("\n".join(selected))}
    if platform == "eos":
        from . import eos_aaa

        return remainder, {"eos_endpoints": eos_aaa.parse("\n".join(selected))}
    from . import xe_tacacs

    return remainder, {"xe_tacacs": xe_tacacs.parse(platform, "\n".join(selected))}


def parse(platform, text):
    """Parse the supported server subset from native CLI or SONiC CONFIG_DB JSON."""
    if platform not in PROFILES or not isinstance(text, str):
        _fail("Unsupported AAA profile")
    if platform == "sonic":
        cfg = _parse_sonic(text)
        _limits(platform, cfg)
        return cfg
    if platform == "vyos":
        return validate(vyos_aaa.parse(text))
    text, extensions = _extended_sections(platform, text)
    servers: dict[tuple[str, str], Server] = {}
    groups: dict[tuple[str, str], dict] = {}
    context = None
    source = None
    named_seen = set()
    explicit_named_members = set()
    enabled = False
    method_lists: dict[tuple[str, int | None, str], MethodList] = {}
    lines = text.splitlines()
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line == "!":
            context = None
            continue
        child_line = bool(raw[:1].isspace()) and context is not None
        if child_line and SECRET_WORDS.search(line):
            _fail()
        # Group-child commands are parsed before the namespace guard because they
        # begin with `server`, rather than with `aaa` or a protocol name.
        if child_line and context[0] == "group":
            _, proto, name = context
            m = re.fullmatch(r"server name (\S+)", line)
            if m:
                if platform not in {"ios", "iosxe"} or proto != "radius":
                    _fail("Named RADIUS group members are unsupported on this profile")
                members = groups[(proto, name)]["members"]
                member = m[1]
                if (proto, member) not in servers:
                    _fail("Named RADIUS group member must reference a prior server definition")
                if member in members:
                    _fail("Duplicate AAA group member")
                members.append(member)
                groups[(proto, name)]["named-members"].append(member)
                explicit_named_members.add((proto, member))
                continue
            m = re.fullmatch(r"server(?:-private)? (\S+)(.*)", line)
            if m:
                members = groups[(proto, name)]["members"]
                member = m[1]
                if member in members:
                    _fail("Duplicate AAA group member")
                if platform in {"nxos", "eos"} and (proto, _address(member)) not in servers:
                    _fail("AAA group requires a previously configured endpoint")
                if line.startswith("server-private ") or m[2].strip():
                    _fail("Unsupported AAA group member scope")
                members.append(member)
                continue
            m = re.fullmatch(r"use-vrf (\S+)", line)
            if m and platform == "nxos":
                if groups[(proto, name)]["vrf"] is not None:
                    _fail("Duplicate AAA group VRF")
                groups[(proto, name)]["vrf"] = m[1]
                continue
            _fail("Unsupported AAA group child")
        if child_line and context[0] == "named":
            if line.startswith("address ipv4 "):
                m = re.fullmatch(r"address ipv4 (\S+)(.*)", line)
                if not m:
                    _fail()
                opts = _opts(m[2].split(), allow={"auth_port", "accounting_port"})
                if ("radius", context[2]) in servers:
                    _fail("Duplicate AAA server address")
                servers[("radius", context[2])] = _server("radius", m[1], name=context[2], **opts)
                continue
            _fail("Unsupported AAA server child")
        if context is not None:
            context = None
        if not line.startswith(("aaa ", "radius", "tacacs")):
            continue
        if raw[:1].isspace():
            _fail("AAA declarations require global scope")
        if SECRET_WORDS.search(line):
            _fail()
        # Ignore lines from unrelated configuration families, but fail closed for AAA-looking lines.
        if line.startswith(("aaa ", "radius", "tacacs")):
            if line == "aaa new-model":
                if platform not in {"ios", "iosxe"}:
                    _fail("AAA activation is unsupported on this profile")
                if enabled or method_lists:
                    _fail("Duplicate or late AAA activation")
                enabled = True
                continue
            match = _METHOD_COMMAND.fullmatch(line) or _POLICY_COMMAND.fullmatch(line)
            if match:
                row = _parse_list(platform, match)
                key = (row.kind, row.privilege_level, row.name)
                if key in method_lists:
                    _fail("Duplicate AAA method list")
                method_lists[key] = row
                context = None
                continue
            if re.match(r"aaa\s+(?:authentication|authorization|accounting)\b", line, re.I):
                _fail("Unsupported AAA method-list form")
            m = re.fullmatch(r"(radius|tacacs)-server host (\S+)(.*)", line)
            if m:
                proto = "radius" if m[1] == "radius" else "tacacs+"
                if platform in {"ios", "iosxe", "iosxe_sdwan"}:
                    # Group-only addresses do not carry a global host declaration.
                    # Accepting both forms here would erase the explicit command.
                    _fail("Global host declaration is outside this IOS profile")
                allow = (
                    {"auth_port", "accounting_port", "timeout", "retransmit"}
                    if proto == "radius"
                    else {"port", "timeout", "retransmit"}
                )
                opts = _opts(m[3].split(), allow=allow)
                name = _address(m[2])
                previous = servers.get((proto, name))
                if previous is not None:
                    if (
                        platform != "nxos"
                        or proto != "tacacs+"
                        or not opts
                        or not set(opts) <= {"port", "timeout"}
                    ):
                        _fail("Duplicate AAA server endpoint")
                    existing = {
                        k: getattr(previous, k)
                        for k in ("port", "timeout", "retransmit")
                        if getattr(previous, k) is not None
                    }
                    if not existing or existing.keys() & opts.keys() or "retransmit" in existing:
                        _fail("Duplicate AAA server option")
                    opts = existing | opts
                servers[(proto, name)] = _server(proto, m[2], **opts)
                context = None
                continue
            m = re.fullmatch(r"radius server (\S+)", line)
            if m and platform in {"ios", "iosxe", "iosxe_sdwan"}:
                if m[1] in named_seen:
                    _fail("Duplicate AAA server declaration")
                named_seen.add(m[1])
                context = ("named", "radius", m[1])
                continue
            m = re.fullmatch(r"aaa group server (radius|tacacs\+) (\S+)", line)
            if m:
                if (m[1], m[2]) in groups:
                    _fail("Duplicate AAA server group")
                context = ("group", m[1], m[2])
                groups[(m[1], m[2])] = {"members": [], "named-members": [], "vrf": None}
                continue
            if context and context[0] == "named":
                if line.startswith("address ipv4 "):
                    m = re.fullmatch(r"address ipv4 (\S+)(.*)", line)
                    if not m:
                        _fail()
                    opts = _opts(m[2].split(), allow={"auth_port", "accounting_port"})
                    servers[("radius", context[2])] = _server(
                        "radius", m[1], name=context[2], **opts
                    )
                    continue
            # A recognized AAA namespace line not supported by this subset is an error.
            _fail()
    if any(("radius", name) not in servers for name in named_seen):
        _fail("Named RADIUS server has no address")
    if any(name not in named_seen for _, name in explicit_named_members):
        _fail("AAA group references an undefined named server")
    # Resolve group references to implicit direct-host server declarations when native syntax permits.
    for (protocol, name), row in groups.items():
        for member in row["members"]:
            sid = (protocol, member)
            if sid not in servers and (protocol, _address(member)) not in servers:
                if platform in {"eos", "nxos"}:
                    _fail("Server group member requires a configured host endpoint")
                address = _address(member)
                servers[(protocol, address)] = _server(protocol, address)
    cfg = AAAConfig(
        tuple(servers.values()),
        tuple(
            Group(p, n, tuple(v["members"]), v["vrf"], tuple(v["named-members"]))
            for (p, n), v in groups.items()
        ),
        source,
        enabled,
        tuple(method_lists.values()),
        **extensions,
    )
    _limits(platform, cfg)
    return validate(cfg)


def is_statement(platform, statement):
    """Whether an inspected native statement belongs to this AAA subset."""
    if platform == "sonic":
        return bool(
            statement.parents and statement.parents[0] in {"RADIUS_SERVER", "TACPLUS_SERVER", "AAA"}
        )
    if platform == "vyos":
        fields = statement.fields or ()
        return (
            len(fields) > 3
            and fields[:3] == ("set", "system", "login")
            and fields[3] in {"radius", "tacacs"}
        )
    line = statement.command
    if line == "aaa new-model" or line.startswith(
        (
            "radius-server ",
            "tacacs-server ",
            "radius server ",
            "tacacs server ",
            "aaa group server ",
        )
    ):
        return True
    if platform in _IOS and _POLICY_COMMAND.fullmatch(line):
        return True
    # XR owns its distinct dot1x authentication grammar in xr_mab.
    if platform in {"ios", "iosxe"} and _METHOD_COMMAND.fullmatch(line):
        return True
    if re.match(r"aaa (?:authentication login|authorization exec) ", line):
        return True
    return bool(
        statement.parents
        and (
            statement.parents[0].startswith("aaa group server ")
            or statement.parents[0].startswith(("radius server ", "tacacs server "))
        )
    )


def selected_native(platform, text, statements):
    """Build a minimal native document containing only inspected AAA statements."""
    if platform == "sonic":
        db = {}
        for statement in statements:
            if statement.parents and statement.parents[0] in {
                "RADIUS_SERVER",
                "TACPLUS_SERVER",
                "AAA",
            }:
                db.setdefault(statement.parents[0], {})[statement.command] = statement.fields
        return json.dumps(db)
    selected = []
    for statement in statements:
        if platform == "vyos":
            if is_statement(platform, statement):
                selected.append(statement.command)
            continue
        if statement.parents:
            parent = statement.parents[0]
            if parent.startswith(("aaa group server ", "radius server ", "tacacs server ")):
                if len(statement.parents) != 1:
                    _fail("Unsupported AAA nesting")
                selected.append(" " + statement.command)
            elif is_statement(platform, statement):
                _fail("Unsupported AAA scope")
            continue
        if is_statement(platform, statement):
            selected.append(statement.command)
    return "\n".join(selected)


def _parse_sonic(text):
    value = decode_json(text)
    if not isinstance(value, dict):
        _fail("Invalid SONiC CONFIG_DB JSON")
    methods = ()
    if "AAA" in value:
        table = value["AAA"]
        if not isinstance(table, dict) or set(table) != {"authentication"}:
            _fail("Unsupported SONiC AAA function")
        row = table["authentication"]
        if not isinstance(row, dict) or set(row) != {"login"} or not isinstance(row["login"], str):
            _fail("Invalid SONiC AAA login row")
        methods = (
            MethodList(
                "sonic", "authentication-login", "authentication", tuple(row["login"].split(","))
            ),
        )
    rows = []
    allowed = {
        "RADIUS_SERVER": {"auth_port", "timeout", "retransmit", "priority", "vrf"},
        "TACPLUS_SERVER": {"tcp_port", "timeout", "priority", "vrf"},
    }
    for table, protocol in (("RADIUS_SERVER", "radius"), ("TACPLUS_SERVER", "tacacs+")):
        servers = value.get(table, {})
        if not isinstance(servers, dict):
            _fail("Invalid SONiC AAA table")
        for addr, fields in servers.items():
            if not isinstance(fields, dict) or set(fields) - allowed[table]:
                _fail()
            if any(not isinstance(v, (str, int)) or isinstance(v, bool) for v in fields.values()):
                _fail()
            mapped = {
                "auth_port": "auth_port",
                "tcp_port": "port",
                "timeout": "timeout",
                "priority": "priority",
                "retransmit": "retransmit",
                "vrf": "vrf",
            }
            rows.append(_server(protocol, addr, **{mapped[k]: v for k, v in fields.items()}))
    return validate(AAAConfig(tuple(rows), method_lists=methods))


def from_candidate(config):
    """Decode and validate a modeled list of server endpoints and groups."""
    if isinstance(config, dict) and any(
        key in config
        for key in (
            "server",
            "group",
            "source-address",
            "method-list",
            "command-method-list",
            "vyos-login",
            "eos-endpoints",
            "xe-tacacs",
            "xr-radius",
        )
    ):
        if set(config) - {
            "server",
            "group",
            "source-address",
            "enabled",
            "method-list",
            "command-method-list",
            "vyos-login",
            "eos-endpoints",
            "xe-tacacs",
            "xr-radius",
        }:
            _fail("Invalid AAA candidate")
        raw_servers = config.get("server", [])
        raw_groups = config.get("group", [])
        if (
            not isinstance(raw_servers, (list, tuple))
            or not isinstance(raw_groups, (list, tuple))
            or any(not isinstance(row, dict) for row in raw_servers)
            or any(not isinstance(row, dict) for row in raw_groups)
        ):
            _fail("Invalid AAA candidate")
        for row in [*raw_servers, *raw_groups]:
            if not isinstance(row.get("protocol"), str) or row["protocol"] not in {
                "radius",
                "tacacs-plus",
            }:
                _fail("Invalid AAA protocol")
        for key in ("vyos-login", "eos-endpoints", "xe-tacacs", "xr-radius"):
            if key in config and (not isinstance(config[key], dict) or not config[key]):
                _fail("Invalid AAA extension")
        for row in raw_groups:
            if set(row) - {"protocol", "name", "member", "named-member", "vrf"}:
                _fail("Invalid AAA group fields")
            if not isinstance(row.get("member", []), (list, tuple)):
                _fail("Invalid AAA group members")
            if not isinstance(row.get("named-member", []), (list, tuple)):
                _fail("Invalid named AAA group members")
        if "enabled" in config and config["enabled"] is not True:
            _fail("Only explicit AAA activation is supported")
        raw_methods = []
        for key in ("method-list", "command-method-list"):
            rows = config.get(key, [])
            command = key == "command-method-list"
            required = {"profile", "kind", "name"}
            if command:
                required.add("privilege-level")
            if not isinstance(rows, (list, tuple)):
                _fail("Invalid AAA method-list collection")
            for row in rows:
                if (
                    not isinstance(row, dict)
                    or set(row)
                    - {
                        "accounting-mode",
                        "broadcast",
                        "implicit-default",
                        "broadcast-logger",
                        "method",
                    }
                    != required
                    or ("method" in row) == (row.get("accounting-mode") == "none")
                    or ("broadcast-logger" in row and row["broadcast-logger"] is not True)
                    or not isinstance(row["kind"], str)
                    or (row["kind"] in _COMMAND_KINDS) != command
                    or not isinstance(row.get("method", []), (list, tuple))
                    or ("broadcast" in row and row["broadcast"] is not True)
                    or ("implicit-default" in row and row["implicit-default"] is not True)
                    or (
                        "accounting-mode" in row and row["accounting-mode"] not in _ACCOUNTING_MODES
                    )
                ):
                    _fail("Invalid AAA method-list candidate")
                raw_methods.append(row)
        config = {
            "servers": [
                {
                    **{
                        k.replace("auth-port", "auth_port").replace(
                            "accounting-port", "accounting_port"
                        ): v
                        for k, v in row.items()
                    },
                    "protocol": row.get("protocol", "").replace("tacacs-plus", "tacacs+"),
                }
                for row in raw_servers
            ],
            "groups": [
                {
                    "protocol": row.get("protocol", "").replace("tacacs-plus", "tacacs+"),
                    "name": row.get("name"),
                    "members": row.get("member", []),
                    **({"vrf": row["vrf"]} if "vrf" in row else {}),
                    **({"named_members": row["named-member"]} if "named-member" in row else {}),
                }
                for row in raw_groups
            ],
            **({"source_address": config["source-address"]} if "source-address" in config else {}),
            "enabled": config.get("enabled", False),
            "vyos_login": config.get("vyos-login"),
            "eos_endpoints": config.get("eos-endpoints"),
            "xe_tacacs": config.get("xe-tacacs"),
            "xr_radius": config.get("xr-radius"),
            "method_lists": [
                {
                    "profile": row.get("profile"),
                    "kind": row.get("kind"),
                    "name": row.get("name"),
                    "methods": row.get("method", []),
                    "accounting_mode": row.get("accounting-mode"),
                    "broadcast": row.get("broadcast"),
                    "privilege_level": row.get("privilege-level"),
                    "implicit_default": row.get("implicit-default"),
                    "broadcast_logger": row.get("broadcast-logger"),
                }
                for row in raw_methods
            ],
        }
    return from_data(config) if isinstance(config, dict) else validate(config)


def _limits(platform, cfg):
    if platform != "vyos" and any(
        (s.timeout or 0) > 60 or (s.priority or 0) > 64 for s in cfg.servers
    ):
        _fail("Server option outside target profile")


def render(platform, config):
    """Render only explicitly modeled settings without emitting secrets."""
    cfg = from_candidate(config)
    if platform not in PROFILES:
        _fail("Unsupported AAA profile")
    _limits(platform, cfg)
    if cfg.vyos_login is not None and platform != "vyos":
        _fail("VyOS login controls require the VyOS profile")
    if cfg.eos_endpoints is not None and platform != "eos":
        _fail("EOS endpoint identity requires the EOS profile")
    if cfg.xe_tacacs is not None and platform != cfg.xe_tacacs["profile"]:
        _fail("TACACS+ configuration requires its original XE profile")
    if cfg.xr_radius is not None and platform != "iosxr":
        _fail("IOS XR RADIUS endpoints require their native profile")
    if platform == "iosxr" and any(g.protocol == "radius" for g in cfg.groups):
        _fail("IOS XR RADIUS groups require explicit member scope")
    if cfg.enabled and platform not in {"ios", "iosxe"}:
        _fail("AAA activation is unsupported on this profile")
    if any(row.profile != platform for row in cfg.method_lists):
        _fail("AAA method lists require their original platform")
    for server in cfg.servers:
        common = {"disabled": False, "vrf": None}
        values = {
            "port": server.port,
            "auth_port": server.auth_port,
            "accounting_port": server.accounting_port,
            "timeout": server.timeout,
            "retransmit": server.retransmit,
            "priority": server.priority,
            "disabled": server.disabled,
            "vrf": server.vrf,
        }
        if platform in {"ios", "iosxe", "iosxe_sdwan"}:
            allowed = {"auth_port", "accounting_port"} if server.protocol == "radius" else set()
            if server.protocol == "radius" and server.name is None:
                _fail("IOS-style RADIUS requires a named server")
        elif platform in {"eos", "nxos"}:
            allowed = {"auth_port", "accounting_port"} if server.protocol == "radius" else {"port"}
            if platform == "nxos" and server.protocol == "tacacs+":
                allowed.add("timeout")
            if server.name is not None:
                _fail("This profile uses the server address as its native key")
        elif platform == "iosxr":
            allowed = (
                {"auth_port", "accounting_port", "timeout", "retransmit"}
                if server.protocol == "radius"
                else {"port", "timeout", "retransmit"}
            )
            if server.name is not None:
                _fail("This profile uses the server address as its native key")
        elif platform == "vyos":
            allowed = {"port", "timeout", "priority"}
            if server.name is not None:
                _fail("This profile uses the server address as its native key")
        else:
            allowed = (
                {"auth_port", "timeout", "retransmit", "priority", "vrf"}
                if server.protocol == "radius"
                else {"port", "timeout", "priority", "vrf"}
            )
            if server.name is not None:
                _fail("This profile uses the server address as its native key")
        if server.disabled and platform != "vyos":
            _fail("Server disable is unsupported on this profile")
        if server.vrf is not None and platform != "sonic":
            _fail("Server VRF is unsupported on this profile")
        if any(
            value is not None
            for key, value in values.items()
            if key not in allowed and key not in common
        ):
            _fail("Server fields cannot be represented on this profile")
    if cfg.groups and platform in {"vyos", "sonic"}:
        _fail("Server groups unavailable on this profile")
    if any(g.vrf for g in cfg.groups) and platform != "nxos":
        _fail("Group VRF is unsupported on this profile")
    if cfg.source_address and platform != "vyos":
        _fail("AAA source address is unsupported on this profile")
    if platform == "sonic":
        result = {}
        for s in cfg.servers:
            table = "RADIUS_SERVER" if s.protocol == "radius" else "TACPLUS_SERVER"
            fields = {}
            for attr, native in (
                ("auth_port", "auth_port"),
                ("port", "tcp_port"),
                ("timeout", "timeout"),
                ("retransmit", "retransmit"),
                ("priority", "priority"),
                ("vrf", "vrf"),
            ):
                value = getattr(s, attr)
                if value is not None:
                    fields[native] = str(value)
            result.setdefault(table, {})[s.address] = fields
        if cfg.groups or cfg.source_address or cfg.enabled or any(s.disabled for s in cfg.servers):
            _fail("Unsupported SONiC AAA server feature")
        if cfg.method_lists:
            result["AAA"] = {"authentication": {"login": ",".join(cfg.method_lists[0].methods)}}
        # Preserve the input server sequence for strict model replay. Sorting
        # object keys would move endpoints without changing their priorities.
        return json.dumps(result, indent=2) + "\n"
    lines = []
    if cfg.enabled:
        lines.append("aaa new-model")
    if cfg.eos_endpoints is not None:
        from . import eos_aaa

        lines.extend(eos_aaa.render(cfg.eos_endpoints).splitlines())
    if cfg.xe_tacacs is not None:
        from . import xe_tacacs

        lines.extend(xe_tacacs.render(cfg.xe_tacacs).splitlines())
    if cfg.xr_radius is not None:
        from . import xr_radius

        lines.extend(xr_radius.render(cfg.xr_radius).splitlines())
    by_id = {(s.protocol, s.name or s.address): s for s in cfg.servers}
    grouped = {(g.protocol, m) for g in cfg.groups for m in g.members}
    if platform in {"ios", "iosxe", "iosxe_sdwan"}:
        for s in cfg.servers:
            if s.protocol == "radius" and s.name:
                suffix = ""
                if s.auth_port is not None:
                    suffix += f" auth-port {s.auth_port}"
                if s.accounting_port is not None:
                    suffix += f" acct-port {s.accounting_port}"
                lines += [f"radius server {s.name}", f" address ipv4 {s.address}{suffix}", "!"]
            elif (s.protocol, s.name or s.address) not in grouped:
                _fail("This profile requires named RADIUS or grouped TACACS servers")
    else:
        for s in cfg.servers:
            if platform in {"eos", "nxos"}:
                base = "radius-server host" if s.protocol == "radius" else "tacacs-server host"
                suffix = (
                    f" auth-port {s.auth_port}"
                    if s.auth_port
                    else (f" port {s.port}" if s.port else "")
                )
                if s.accounting_port:
                    suffix += f" acct-port {s.accounting_port}"
                if platform == "nxos" and s.timeout:
                    if suffix:
                        lines.append(f"{base} {s.address}{suffix}")
                    suffix = f" timeout {s.timeout}"
                lines.append(f"{base} {s.address}{suffix}")
            elif platform == "iosxr":
                base = "radius-server host" if s.protocol == "radius" else "tacacs-server host"
                opts = (
                    ("auth-port", s.auth_port),
                    ("acct-port", s.accounting_port),
                    ("port", s.port),
                    ("timeout", s.timeout),
                    ("retransmit", s.retransmit),
                )
                lines.append(
                    base + " " + s.address + "".join(f" {k} {v}" for k, v in opts if v is not None)
                )
        if platform == "vyos":
            lines.extend(vyos_aaa.lines(cfg))
    for g in cfg.groups:
        if platform == "vyos" or platform == "sonic":
            _fail("Server groups unavailable on this profile")
        if g.named_members and (platform not in {"ios", "iosxe"} or g.protocol != "radius"):
            _fail("Named RADIUS group members are unsupported on this profile")
        lines.append(f"aaa group server {g.protocol} {g.name}")
        for member in g.members:
            s = by_id.get((g.protocol, member)) or by_id.get((g.protocol, _address(member)))
            if s is None:
                _fail("Missing AAA group member")
            line = f" server name {member}" if member in g.named_members else f" server {member}"
            lines.append(line)
        if g.vrf:
            if platform != "nxos":
                _fail("Group VRF is unsupported on this profile")
            lines.append(f" use-vrf {g.vrf}")
    for row in cfg.method_lists:
        words = ["aaa", row.kind.replace("-", " ")]
        if row.privilege_level is not None:
            words.append(str(row.privilege_level))
        if not row.implicit_default:
            words.append(row.name)
        if row.accounting_mode is not None:
            words.append(row.accounting_mode)
            if row.broadcast:
                words.append("broadcast")
        if row.broadcast_logger:
            words.extend([row.methods[0], "broadcast logger", row.methods[1]])
        else:
            words.extend(row.methods)
        lines.append(" ".join(words))
    return "".join(line + "\n" for line in lines)
