"""OpenConfig IS-IS for routed Ethernet and passive IPv4 loopbacks."""

import re
from copy import deepcopy

from . import openconfig_lag
from .isis import PROFILES
from .model import ConfigError

IDENTIFIER = "openconfig-policy-types:ISIS"
_V4 = "ipv4-unicast"
_V6 = "ipv6-unicast"
_AFI = {_V4: "openconfig-isis-types:IPV4", _V6: "openconfig-isis-types:IPV6"}
_DUAL = {"iosxr", "nxos"}
_LEVELS = {"level-1": (1,), "level-2-only": (2,), "level-1-2": (1, 2)}
_NAMES = {"level-1": "LEVEL_1", "level-2-only": "LEVEL_2", "level-1-2": "LEVEL_1_2"}
_EXPLICIT = {"nxos", "eos", "iosxr"}
_SWITCH = {"nxos", "eos"}
_IOS = {"ios", "iosxe"}
_LOOPBACK = re.compile(r"Loopback[0-9]+")
_ERROR = "Outside the supported OpenConfig IS-IS subset"


def _need(condition):
    if not condition:
        raise ConfigError(_ERROR)


def _af(families, **values):
    rows = []
    for family in families:
        key = {"afi-name": _AFI[family], "safi-name": "openconfig-isis-types:UNICAST"}
        rows.append({**key, "config": {**key, **values}})
    return {"af": rows}


def _families(scope):
    by_name = {v: k for k, v in _AFI.items()}
    families = [by_name[af["afi-name"]] for af in scope["afi-safi"]["af"]]
    _need(families and len(set(families)) == len(families))
    return families


def _link_families(proc, link):
    if proc["profile"] == "nxos":
        return [name + "-unicast" for name in link.get("activation-family", [])]
    if proc["profile"] == "iosxr":
        return link.get("address-family", [])
    return [_V4]


def _active(proc):
    # Without an explicit process level, preserve the omission. Only an
    # explicit circuit selection can scope a metric on such a link.
    return _LEVELS[proc["level"]] if "level" in proc else (1, 2)


def _level(number, **values):
    return {"level-number": number, "config": {"level-number": number, **values}}


def _tag(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
        raise ConfigError("Expected a portable IS-IS process name")
    return name


def rename(data, instances, platform, name):
    """Only an explicit local name override can replace a source process tag."""
    if name is None:
        return data
    if platform not in PROFILES:
        raise ConfigError("Specify an IS-IS target before changing the process name")
    data = deepcopy(data)
    found = [
        p
        for vrf in data.get(instances, {}).get("network-instance", [])
        for p in vrf.get("protocols", {}).get("protocol", [])
        if p.get("identifier") == IDENTIFIER
    ]
    if len(found) != 1 or found[0].get("name") != found[0].get("config", {}).get("name"):
        raise ConfigError("Expected exactly one named IS-IS process for this rename")
    proto = found[0]
    _tag(proto["name"])
    proto["name"] = proto["config"]["name"] = _tag(name)
    return data


def _port(device, proc, link, ethernet):
    name = link["name"]
    cfg = next(
        (
            row["config"]
            for row in device.get("interfaces", {}).get("interface", [])
            if row["name"] == name
        ),
        None,
    )
    families = _link_families(proc, link)
    addresses = cfg.get("address", []) if cfg else []
    if _LOOPBACK.fullmatch(name):
        passive = link.get("passive") or name in proc.get("passive-interface", [])
        if (
            proc["profile"] not in {"ios", "iosxe", "eos"}
            or not passive
            or "network-type" in link
            or not cfg
            or "vrf" in cfg
            or "address-client" in cfg
            or families != [_V4]
            or len(addresses) != 1
            or ":" in addresses[0]
            or not addresses[0].endswith("/32")
        ):
            raise ConfigError("IS-IS loopbacks need a passive IPv4 /32 without a network type")
        return cfg
    if (
        not cfg
        or not (ethernet.fullmatch(name) or openconfig_lag.logical(name))
        or "vrf" in cfg
        or "address-client" in cfg
        or not families
        or (_V4 in families and not any(":" not in address for address in addresses))
        or (_V6 in families and not any(":" in address for address in addresses))
    ):
        raise ConfigError(
            "IS-IS needs a declared Ethernet link with addresses for its active families in the default table"
        )
    return cfg


def _export_link(proc, link):
    profile = proc["profile"]
    name = link["name"]
    _need(
        link.keys()
        <= {
            "name",
            "enabled",
            "network-type",
            "metric",
            "metric-level-1",
            "metric-level-2",
            "passive",
            "passive-level",
            "circuit-type",
            "activation-family",
            "address-family",
        }
    )
    _need(link["enabled"] is True)
    families = _link_families(proc, link)
    _need(families and set(families) <= set(proc.get("address-family", [_V4])))
    _need("address-family" not in link or profile == "iosxr")
    cfg = {"interface-id": name, "enabled": True}
    if "network-type" in link:
        cfg["circuit-type"] = "POINT_TO_POINT"
    if link.get("passive") or name in proc.get("passive-interface", []):
        cfg["passive"] = True
    result = {"interface-id": name, "config": cfg}
    if _V6 in proc.get("address-family", []):
        result["afi-safi"] = _af(families, enabled=True)
    active = _active(proc)
    levels = _LEVELS[link["circuit-type"]] if "circuit-type" in link else active
    _need(set(levels) <= set(active))
    passive = _LEVELS.get(link.get("passive-level"), ())
    _need(set(passive) <= set(levels))
    if passive == levels:
        cfg["passive"] = True
    scoped = {n: link[f"metric-level-{n}"] for n in (1, 2) if f"metric-level-{n}" in link}
    _need(not scoped or ("metric" not in link and set(scoped) <= set(levels)))
    if scoped or "metric" in link:
        _need(len(families) == 1 and ("level" in proc or "circuit-type" in link))
    rows = []
    for n in active:
        row = _level(n)
        if "circuit-type" in link:
            row["config"]["enabled"] = n in levels
        if n in passive and passive != levels:
            row["config"]["passive"] = True
        if n in levels and (n in scoped or "metric" in link):
            row["afi-safi"] = _af(families, metric=scoped.get(n, link.get("metric")))
        if len(row["config"]) > 1 or "afi-safi" in row:
            rows.append(row)
    if rows:
        result["levels"] = {"level": rows}
    return result


def take_native(device, platform, ethernet):
    """Consume only protocol prerequisites that the target adapter reconstructs."""
    routing = device.get("routing", {})
    if "isis-process" not in routing:
        return None
    processes = routing.pop("isis-process")
    if not routing:
        del device["routing"]
    if len(processes) != 1:
        raise ConfigError("Expected one IS-IS process in the default table")
    proc = processes[0]
    source = proc["profile"]
    if platform not in (None, source):
        raise ConfigError("IS-IS source profile mismatch")
    _need(
        proc.keys()
        <= {
            "id",
            "profile",
            "net",
            "level",
            "address-family",
            "interface",
            "metric-style",
            "passive-interface",
            "nxos-maximum-paths",
        }
    )
    families = proc.get("address-family", [_V4])
    _need(families == [_V4] or (source in _DUAL and set(families) == {_V4, _V6}))
    if not proc.get("interface"):
        raise ConfigError("Include at least one enabled IS-IS interface")
    _need(set(proc.get("passive-interface", [])) <= {r["name"] for r in proc["interface"]})
    if source == "nxos":
        cfg = device["system"]["config"]
        features = cfg.get("nxos-feature", [])
        _need("isis" in features)
        features.remove("isis")
        if not features:
            del cfg["nxos-feature"]
        if not cfg:
            del device["system"]
    ports = []
    for link in proc["interface"]:
        cfg = _port(device, proc, link, ethernet)
        if (
            source in _SWITCH
            and not openconfig_lag.logical(link["name"])
            and not _LOOPBACK.fullmatch(link["name"])
        ):
            if cfg.pop("routed", None) is not True:
                raise ConfigError("Include no switchport on each IS-IS Ethernet link")
        ports.append(_export_link(proc, link))
    settings = {"net": list(proc["net"])}
    if "level" in proc:
        settings["level-capability"] = _NAMES[proc["level"]]
    if "nxos-maximum-paths" in proc:
        settings["max-ecmp-paths"] = proc["nxos-maximum-paths"]
    isis = {
        "global": {"config": settings, "afi-safi": _af(families, enabled=True)},
        "interfaces": {"interface": ports},
    }
    if "metric-style" in proc:
        _need("level" in proc)
        isis["levels"] = {
            "level": [_level(n, **{"metric-style": "WIDE_METRIC"}) for n in _LEVELS[proc["level"]]]
        }
    key = {"identifier": IDENTIFIER, "name": _tag(proc["id"])}
    return {**key, "config": dict(key), "isis": isis}


def _import_link(item, proc):
    name = item["interface-id"]
    cfg = item["config"]
    profile = proc["profile"]
    link = {"name": name, "enabled": True}
    families = _families(item) if "afi-safi" in item else [_V4]
    if profile == "iosxr":
        link["address-family"] = families
    if profile == "nxos":
        link["activation-family"] = [family[:4] for family in families]
    if cfg.get("circuit-type") == "POINT_TO_POINT":
        link["network-type"] = "point-to-point"
    active = _active(proc)
    rows = item.get("levels", {}).get("level", [])
    selected = {}
    metrics = {}
    passive = []
    for row in rows:
        number = row["level-number"]
        _need(number in active)
        config = row["config"]
        if "enabled" in config:
            selected[number] = config["enabled"]
        if config.get("passive"):
            passive.append(number)
        if "afi-safi" in row:
            _need(len(row["afi-safi"]["af"]) == 1)
            af = row["afi-safi"]["af"][0]
            metrics[number] = af["config"]["metric"]
    if selected:
        _need(set(selected) == set(active) and any(selected.values()) and profile != "eos")
        active = tuple(n for n in active if selected[n])
        link["circuit-type"] = next(k for k, v in _LEVELS.items() if v == active)
    _need(set(metrics) <= set(active))
    if metrics:
        if set(metrics) == set(active) and len(set(metrics.values())) == 1:
            link["metric"] = next(iter(metrics.values()))
        else:
            _need(profile != "vyos")
            link.update({f"metric-level-{n}": cost for n, cost in metrics.items()})
    if passive:
        _need(profile == "nxos" and len(passive) == 1 and not cfg.get("passive"))
        link["passive-level"] = "level-1" if passive[0] == 1 else "level-2-only"
    if cfg.get("passive"):
        if profile in _IOS:
            proc.setdefault("passive-interface", []).append(name)
        elif profile == "nxos":
            _need("level" in proc or "circuit-type" in link)
            link["passive-level"] = link.get("circuit-type", proc.get("level"))
        elif profile in {"eos", "vyos"}:
            link["passive"] = True
        else:
            raise ConfigError("Target cannot preserve the passive IS-IS interface")
    return link


def read(protocol, platform, device):
    if platform not in PROFILES:
        raise ConfigError("Specify a supported IS-IS target profile")
    name = _tag(protocol["name"])
    if platform == "vyos" and name != "default":
        raise ConfigError("VyOS needs an explicit process rename with --isis-instance default")
    data = protocol["isis"]
    settings = data["global"]["config"]
    proc = {"id": name, "profile": platform, "net": settings["net"]}
    if "level-capability" in settings:
        proc["level"] = {v: k for k, v in _NAMES.items()}[settings["level-capability"]]
    families = _families(data["global"])
    _need(families == [_V4] or (platform in _DUAL and set(families) == {_V4, _V6}))
    if platform in _EXPLICIT:
        proc["address-family"] = families
    if "max-ecmp-paths" in settings:
        _need(platform == "nxos")
        proc["nxos-maximum-paths"] = settings["max-ecmp-paths"]
    if "levels" in data:
        _need(platform not in _SWITCH)
        proc["metric-style"] = "wide"
    if platform == "nxos":
        device.setdefault("system", {"config": {}})["config"]["nxos-feature"] = ["isis"]
    proc["interface"] = [_import_link(item, proc) for item in data["interfaces"]["interface"]]
    routing = device.setdefault("routing", {})
    _need("isis-process" not in routing)
    routing["isis-process"] = [proc]


def prepare_ports(device, ethernet):
    for proc in device.get("routing", {}).get("isis-process", []):
        for link in proc["interface"]:
            cfg = _port(device, proc, link, ethernet)
            if (
                proc["profile"] in _SWITCH
                and not openconfig_lag.logical(link["name"])
                and not _LOOPBACK.fullmatch(link["name"])
            ):
                _need("routed" not in cfg)
                cfg["routed"] = True


def bind(device, names):
    for proc in device.get("routing", {}).get("isis-process", []):
        for link in proc["interface"]:
            link["name"] = names.get(link["name"], link["name"])
        if "passive-interface" in proc:
            proc["passive-interface"] = [names.get(n, n) for n in proc["passive-interface"]]


def normalize(data):
    links = data.get("interfaces", {}).get("interface", [])
    links.sort(key=lambda link: link["interface-id"])
    for scope in [data, *links]:
        scope.get("levels", {}).get("level", []).sort(key=lambda row: row["level-number"])
