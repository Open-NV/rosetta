"""Read the switch database and FRR daemon files as separate, coordinated inputs."""

from __future__ import annotations

from pathlib import Path

from . import sonic_frr_bgp, sonic_frr_eigrp, sonic_frr_rip, sonic_frr_routing
from .model import ROOT, ConfigError
from .native import decode_json
from .parsers import parse as parse_device
from .render import translate
from .sonic_rip_check import _responding

DB = "config_db.json"
ROUTING = {
    "bgpd.conf": sonic_frr_bgp,
    "eigrpd.conf": sonic_frr_eigrp,
    "ripd.conf": sonic_frr_rip,
    "ripngd.conf": sonic_frr_rip,
    "ospfd.conf": sonic_frr_routing,
    "ospf6d.conf": sonic_frr_routing,
    "isisd.conf": sonic_frr_routing,
}
NAMES = (DB, *ROUTING)
LIMIT = 65536


def _require(ok):
    if not ok:
        raise ConfigError("Invalid or conflicting SONiC split configuration")


def _names(files):
    _require(isinstance(files, dict) and DB in files and len(files) >= 2)
    _require(files.keys() <= set(NAMES))


def read_directory(directory: Path) -> dict[str, str]:
    """Read selected files from a flat directory, never follow file links."""
    _require(not directory.is_symlink() and directory.is_dir())
    result = {}
    for path in directory.iterdir():
        _require(path.name in NAMES and not path.is_symlink() and path.is_file())
        with path.open("rb") as source:
            raw = source.read(LIMIT + 1)
        _require(len(raw) <= LIMIT)
        result[path.name] = raw.decode("utf-8")
    return result


def _references(name, row):
    """Reject mixed-daemon data and return explicit port references."""
    if name in {"ripd.conf", "ripngd.conf"}:
        kind, family = ("rip", "ipv4") if name == "ripd.conf" else ("ripng", "ipv6")
        _require(set(row) <= {"protocol", "prefix-list"})
        _require([p["kind"] for p in row.get("protocol", [])] == [kind])
        _require(all(p["family"] == family for p in row.get("prefix-list", [])))
        protocol = row["protocol"][0]
        yield from (net for net in protocol.get("network", []) if "/" not in net)
        yield from protocol.get("passive-interface", [])
        for field in ("filter", "split-horizon"):
            yield from (rule["interface"] for rule in protocol.get(field, []))
    elif name == "eigrpd.conf":
        for field in ("interface", "passive-interface"):
            yield from (port["name"] for port in row.get(field, []))
        for rule in row.get("distribute-list", []):
            if rule.get("interface"):
                yield rule["interface"]
    elif name == "bgpd.conf":
        for family in row["afi-safi"]:
            yield from (port for port in family.get("local-install", []) if port != "any")
    else:
        protocol = name.removesuffix("d.conf")
        _require(set(row) <= {f"{protocol}-router", f"{protocol}-interface"})
        _require(f"{protocol}-router" in row)
        yield from (port["name"] for port in row.get(f"{protocol}-interface", []))


def _check_scope(models, database):
    service = models[DB][ROOT].get("sonic-services", {})
    _require(service.get("docker-routing-config-mode") == "split")
    _require(not service.get("frr-mgmt-framework-config"))
    # A second owner for the same routing protocol is ambiguous. Static routes
    # and unrelated switch services are still allowed.
    conflicts = {
        "bgpd.conf": "BGP",
        "ospfd.conf": "OSPFV2",
        "ospf6d.conf": "OSPFV3",
        "ripd.conf": "RIP",
        "ripngd.conf": "RIPNG",
        "eigrpd.conf": "EIGRP",
        "isisd.conf": "ISIS",
    }
    ports = {
        port["name"]: port["config"]
        for port in models[DB][ROOT].get("interfaces", {}).get("interface", [])
    }
    filters = {}
    for name in models.keys() - {DB}:
        prefix = conflicts[name]
        _require(not any(k == prefix or k.startswith(prefix + "_") for k in database))
        body = models[name][ROUTING[name].ROOT]
        # FRR shares named prefix lists across services in the same family.
        # A BGP edit must not silently change a RIP policy (or vice versa).
        if name in {"bgpd.conf", "ripd.conf", "ripngd.conf"}:
            for item in body.get("prefix-list", []):
                key = item["family"], item["name"]
                entries = {
                    row.get("seq", row.get("sequence")): {
                        k: v for k, v in row.items() if k not in {"seq", "sequence"}
                    }
                    for row in item["entry"]
                }
                _require(filters.setdefault(key, entries) == entries)
        for port in _references(name, body):
            _require(port in ports and ports[port].get("enabled", True))
            if port.startswith("Ethernet") and "." not in port:
                _require(port in database.get("INTERFACE", {}))
            if "." in port:
                _require(ports.get(port.partition(".")[0], {}).get("enabled", True))


def parse(files: dict[str, str]) -> dict[str, dict]:
    """Convert each supplied file with its own model and check the references."""
    _names(files)
    _require(
        all(isinstance(content, str) and 0 < len(content) <= LIMIT for content in files.values())
    )
    models = {DB: parse_device("sonic", files[DB])}
    for name, adapter in ROUTING.items():
        if name in files:
            models[name] = adapter.parse(files[name])
    _check_scope(models, decode_json(files[DB]))
    return models


def render(models: dict[str, dict]) -> dict[str, str]:
    """Validate the whole set before returning any native files."""
    _names(models)
    _require(all(isinstance(model, dict) for model in models.values()))
    files = {DB: translate("sonic", models[DB])}
    for name, adapter in ROUTING.items():
        if name in models:
            files[name] = adapter.render(models[name])
    _check_scope(models, decode_json(files[DB]))
    _require(all(len(raw.encode()) <= LIMIT for raw in files.values()))
    return files


def _bindings(text):
    # The model can be identical when a base row disappears but its address
    # rows survive. Compare the database keys as well as the typed settings.
    db = decode_json(text)
    return {
        table: set(db.get(table, {}))
        for table in (
            "PORT",
            "INTERFACE",
            "VLAN_SUB_INTERFACE",
            "PORTCHANNEL_INTERFACE",
            "LOOPBACK_INTERFACE",
            "VLAN_INTERFACE",
        )
    }


def _compare(name, intended, observed, source):
    if name not in observed:
        return "missing"
    text = observed[name]
    if not isinstance(text, str) or not text.strip():
        return "empty"
    try:
        actual = parse_device("sonic", text) if name == DB else ROUTING[name].parse(text)
        if name == DB and _bindings(text) != _bindings(source):
            return "different"
    except ConfigError:
        return "unsupported"
    if name == "bgpd.conf":
        # FRR sorts network statements on readback. Compare these as a
        # set while preserving the input order for parse and render.
        return "matched" if _bgp_order(actual) == _bgp_order(intended) else "different"
    return "matched" if actual == intended else "different"


def _bgp_order(model):
    config = model[sonic_frr_bgp.ROOT]
    families = [
        {**row, "network": sorted(row["network"])} if "network" in row else row
        for row in config["afi-safi"]
    ]
    return {**config, "afi-safi": families}


def _peer_status(models, peers, issues):
    """Check activated unicast neighbors in a saved FRR neighbor report."""
    _require("bgpd.conf" in models and isinstance(peers, dict))
    config = models["bgpd.conf"][sonic_frr_bgp.ROOT]
    expected = {n["address"]: n["remote-as"] for n in config["neighbor"]}
    results = {}
    for af in config["afi-safi"]:
        name = af["name"]
        active = af.get("activate", [])
        if not active or name not in ("ipv4-unicast", "ipv6-unicast"):
            continue
        key = name.replace("-unicast", "Unicast")
        status = results[name] = {
            "configured": len(active),
            "established": 0,
            "accepted": 0,
            "sent": 0,
        }
        for address in active:
            peer = peers.get(address)
            if not isinstance(peer, dict):
                issues.add(name + "-neighbor-missing")
                continue
            if type(peer.get("remoteAs")) is not int or peer["remoteAs"] != expected[address]:
                issues.add(name + "-remote-as-different")
            if peer.get("bgpState") != "Established":
                issues.add(name + "-neighbor-down")
                continue
            status["established"] += 1
            families = peer.get("addressFamilyInfo")
            info = families.get(key) if isinstance(families, dict) else None
            if not isinstance(info, dict):
                issues.add(name + "-family-missing")
                continue
            for direction in ("inbound", "outbound"):
                if direction + "EbgpRequiresPolicy" in info:
                    issues.add(f"{name}-{direction}-policy-required")
            for counter in ("accepted", "sent"):
                value = info.get(counter + "PrefixCounter")
                if type(value) is int and 0 <= value <= 4294967295:
                    status[counter] += value
                else:
                    issues.add(name + "-prefix-count-unavailable")
    _require(results)
    return results


def check(expected, *, startup, running, daemons, neighbors=None):
    """Compare matching excerpts of the same switch after a single restart."""
    models = parse(expected)
    _require(all(isinstance(d, dict) and d.keys() <= set(NAMES) for d in (startup, running)))
    responses = _responding(daemons)
    required = {"zebra", "mgmtd", *(name.removesuffix(".conf") for name in models if name != DB)}
    issues = set()
    if responses is None:
        issues.add("daemon-list-unavailable")
    else:
        issues.update(f"{name}-not-responding" for name in required - responses)
    result = {}
    for name, model in models.items():
        values = {}
        for stage, observed in (("startup", startup), ("running", running)):
            state = _compare(name, model, observed, expected[name])
            values[stage] = state
            if state != "matched":
                issues.add(f"{stage}-{name}-{state}")
        result[name] = values
    for stage, observed in (("startup", startup), ("running", running)):
        issues.update(f"{stage}-{name}-unexpected" for name in observed.keys() - models.keys())
    report = {"files": result}
    if neighbors is not None:
        report["neighbors"] = _peer_status(models, neighbors, issues)
    return {"passed_known_checks": not issues, **report, "issues": sorted(issues)}
