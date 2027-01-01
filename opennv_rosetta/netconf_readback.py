"""Bounded offline validation of a saved NETCONF get-config exchange."""

from __future__ import annotations

import re

from lxml import etree

from .model import ROOT, ConfigError
from .parsers import parse

BASE10 = "urn:ietf:params:xml:ns:netconf:base:1.0"
BASE11 = "urn:ietf:params:netconf:base:1.1"
CAP10 = "urn:ietf:params:netconf:base:1.0"
CANDIDATE = "urn:ietf:params:netconf:capability:candidate:1.0"
ROLLBACK = "urn:ietf:params:netconf:capability:rollback-on-error:1.0"
VALIDATE = {
    "urn:ietf:params:netconf:capability:validate:1.0",
    "urn:ietf:params:netconf:capability:validate:1.1",
}
WRITABLE = "urn:ietf:params:netconf:capability:writable-running:1.0"
OC = "http://openconfig.net/yang/interfaces"
SONIC = "http://github.com/sonic-net/sonic-port"
MAX_XML = 1_048_576


def _xml(text: str):
    if not isinstance(text, str):
        raise ConfigError("NETCONF XML input is missing or too large")
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        huge_tree=False,
        remove_comments=True,
    )
    try:
        encoded = text.encode("utf-8")
        if len(encoded) > MAX_XML:
            raise ConfigError("NETCONF XML input is missing or too large")
        root = etree.fromstring(encoded, parser)
    except (etree.XMLSyntaxError, ValueError, UnicodeError):
        raise ConfigError("Malformed NETCONF XML input") from None
    if root.getroottree().docinfo.doctype:
        raise ConfigError("NETCONF XML DTD is not allowed")
    return root


def _tag(el, ns, name):
    return el.tag == f"{{{ns}}}{name}"


def _children(el, ns, allowed, attributes=()):
    if set(el.attrib) - set(attributes):
        raise ConfigError("Unexpected NETCONF attributes")
    if el.text and el.text.strip():
        raise ConfigError("Unexpected NETCONF container content")
    if any(
        not isinstance(child.tag, str)
        or etree.QName(child).namespace != ns
        or etree.QName(child).localname not in allowed
        or (child.tail and child.tail.strip())
        for child in el
    ):
        raise ConfigError("Unexpected NETCONF element")


def _unique(el):
    names = [etree.QName(child).localname for child in el]
    if len(names) != len(set(names)):
        raise ConfigError("Duplicate NETCONF element")


def _selected_leaf(el, ns, name):
    child = _one(el, ns, name)
    if child.attrib or len(child) or (child.text and child.text.strip()):
        raise ConfigError("NETCONF filter leaf must be empty")
    return child


def _one(el, ns, name):
    found = [child for child in el if _tag(child, ns, name)]
    if len(found) != 1:
        raise ConfigError("Missing or duplicate NETCONF element")
    return found[0]


def _leaf(el, ns, name, preserve=False):
    child = _one(el, ns, name)
    if (
        len(child)
        or child.attrib
        or (not preserve and (child.text is None or not child.text.strip()))
    ):
        raise ConfigError("Invalid NETCONF leaf")
    return child.text if preserve else child.text.strip()


def _hello(root):
    if not _tag(root, BASE10, "hello"):
        raise ConfigError("Invalid NETCONF server hello")
    _children(root, BASE10, {"session-id", "capabilities"})
    sid = _one(root, BASE10, "session-id")
    if (
        sid.attrib
        or len(sid)
        or sid.text is None
        or not re.fullmatch(r"[0-9]{1,10}", sid.text)
        or not 1 <= int(sid.text) <= 4294967295
    ):
        raise ConfigError("Invalid NETCONF session-id")
    caps = _one(root, BASE10, "capabilities")
    _children(caps, BASE10, {"capability"})
    values = set()
    for child in caps:
        if child.attrib or len(child) or not child.text:
            raise ConfigError("Invalid NETCONF capability")
        value = child.text.strip()
        if not value or value in values:
            raise ConfigError("Invalid or duplicate NETCONF capability")
        values.add(value)
    if not any(v in {CAP10, BASE11} for v in values):
        raise ConfigError("NETCONF base:1.0 or base:1.1 capability is required")
    return {
        "base_1_0": CAP10 in values,
        "base_1_1": BASE11 in values,
        "candidate": CANDIDATE in values,
        "rollback_on_error": ROLLBACK in values,
        "validate": any(v in VALIDATE for v in values),
        "writable_running": WRITABLE in values,
    }


def _exchange(req, reply):
    if not _tag(req, BASE10, "rpc") or set(req.attrib) != {"message-id"}:
        raise ConfigError("Invalid NETCONF get-config request")
    _children(req, BASE10, {"get-config"}, {"message-id"})
    msgid = req.get("message-id")
    if not msgid or len(req) != 1 or not _tag(req[0], BASE10, "get-config"):
        raise ConfigError("Expected one NETCONF get-config operation")
    op = req[0]
    _children(op, BASE10, {"source", "filter"})
    source = _one(op, BASE10, "source")
    _children(source, BASE10, {"running"})
    running = _one(source, BASE10, "running")
    _children(running, BASE10, set())
    if len(source) != 1:
        raise ConfigError("NETCONF source must be running")
    filt = _one(op, BASE10, "filter")
    if filt.get("type", "subtree") != "subtree" or set(filt.attrib) - {"type"} or len(filt) != 1:
        raise ConfigError("Expected a NETCONF subtree filter")
    qroot = filt[0]
    if not isinstance(qroot.tag, str):
        raise ConfigError("Expected a NETCONF interface filter")
    ns = etree.QName(qroot).namespace
    if ns not in {OC, SONIC}:
        raise ConfigError("Unsupported NETCONF interface namespace")
    model = "interfaces" if ns == OC else "sonic-port"
    _children(filt, ns, {model}, {"type"})
    if (
        not _tag(reply, BASE10, "rpc-reply")
        or reply.get("message-id") != msgid
        or set(reply.attrib) != {"message-id"}
    ):
        raise ConfigError("NETCONF reply message-id does not match request")
    _children(reply, BASE10, {"data"}, {"message-id"})
    if len(reply) != 1 or not _tag(reply[0], BASE10, "data"):
        raise ConfigError("Expected NETCONF data reply")
    data = reply[0]
    _children(data, ns, {model})
    return ns, qroot, _one(data, ns, model)


def _interface(root, ns):
    if ns == OC:
        _children(root, OC, {"interface"})
        row = _one(root, OC, "interface")
        _children(row, OC, {"name", "config"})
        cfg = _one(row, OC, "config")
        _children(cfg, OC, {"description", "enabled"})
    else:
        _children(root, SONIC, {"PORT"})
        table = _one(root, SONIC, "PORT")
        _children(table, SONIC, {"PORT_LIST"})
        row = cfg = _one(table, SONIC, "PORT_LIST")
        _children(row, SONIC, {"name", "description", "admin_status", "speed"})
    _unique(cfg)
    name = _leaf(row, ns, "name")
    leaves = {etree.QName(x).localname for x in cfg} - {"name"}
    if not leaves:
        raise ConfigError("NETCONF must select a supported interface value")
    return name, cfg, leaves


def check_readback(platform: str, native: str, hello: str, request: str, reply: str) -> dict:
    """Compare a saved, sanitized NETCONF get-config exchange with native config."""
    caps = _hello(_xml(hello))
    req, rep = _xml(request), _xml(reply)
    ns, qroot, data = _exchange(req, rep)
    name, query, selected = _interface(qroot, ns)
    for leaf in selected:
        _selected_leaf(query, ns, leaf)
    returned_name, row, returned = _interface(data, ns)
    if name != returned_name or selected != returned:
        raise ConfigError("NETCONF reply does not match selected interface and leaves")
    observed = {k: _leaf(row, ns, k, preserve=k == "description") for k in selected}
    try:
        candidate = parse(platform, native)
    except ConfigError:
        raise ConfigError("Native configuration is invalid or unsupported") from None
    if not isinstance(candidate, dict) or set(candidate) != {ROOT}:
        raise ConfigError("Native configuration has an unexpected model root")
    interfaces = candidate[ROOT].get("interfaces", {}).get("interface", [])
    matches = [row for row in interfaces if row.get("name") == name]
    if len(matches) != 1:
        raise ConfigError("Native configuration does not contain exactly one selected interface")
    cfg = matches[0].get("config", {})
    if ns == SONIC:
        mapping = {"description": "description", "admin_status": "enabled", "speed": "speed-mbps"}
        if platform != "sonic":
            raise ConfigError("SONiC subtree requires SONiC native configuration")
    else:
        mapping = {"description": "description", "enabled": "enabled"}
    issues = []
    for leaf in sorted(selected):
        key = mapping[leaf]
        if key not in cfg:
            raise ConfigError("Native configuration lacks an explicitly selected value")
        native_value = cfg[key]
        if leaf == "admin_status":
            expected = "up" if native_value is True else "down" if native_value is False else None
        elif leaf == "enabled":
            expected = (
                "true" if native_value is True else "false" if native_value is False else None
            )
        else:
            expected = str(native_value)
        actual = observed[leaf]
        if leaf == "enabled" and actual not in {"true", "false"}:
            raise ConfigError("Unknown OpenConfig enabled value")
        if leaf == "admin_status" and actual not in {"up", "down"}:
            raise ConfigError("Unknown SONiC administrative state")
        if leaf == "speed" and (not re.fullmatch(r"[0-9]{1,7}", actual) or int(actual) < 1):
            raise ConfigError("Unknown SONiC speed value")
        if expected is None or actual != expected:
            issues.append({"code": "value_mismatch", "leaf": leaf})
    # For running datastore, policy disablement is checked from the same native projection.
    if platform == "sonic" and any(
        row.get("name") == "netconf-server" and row.get("state") in {"disabled", "always_disabled"}
        for row in candidate.get(ROOT, {}).get("sonic-feature", [])
    ):
        raise ConfigError("NETCONF server is disabled by native policy")
    return {"passed": not issues, "issues": issues, "capabilities": caps}
