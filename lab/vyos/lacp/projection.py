"""Strict, read-only projection of a two-ended Linux 802.3ad bond."""

from __future__ import annotations

import re

_LOCAL = {0: "eth0", 1: "eth1"}
_PEER = {0: "eth2", 1: "eth3"}
_ACTOR_KEYS = (
    "system priority",
    "system mac address",
    "port key",
    "port priority",
    "port number",
    "port state",
)
_PARTNER_KEYS = (
    "system priority",
    "system mac address",
    "oper key",
    "port priority",
    "port number",
    "port state",
)


def _need(ok: bool) -> None:
    if not ok:
        raise ValueError("unexpected bonding projection")


def _parse(text: str) -> dict:
    _need(isinstance(text, str))
    header, *sections = text.split("Slave Interface: ")
    lines = [line.strip() for line in header.splitlines()]
    _need("Bonding Mode: IEEE 802.3ad Dynamic link aggregation" in lines)
    _need("LACP rate: fast" in lines)
    _need(len(sections) == 2)
    meta = {}
    for key in (
        "MII Status",
        "Aggregator ID",
        "Number of ports",
        "Actor Key",
        "Partner Key",
        "Partner Mac Address",
    ):
        vals = [m[1] for line in lines if (m := re.fullmatch(re.escape(key) + r":\s*(\S+)", line))]
        _need(len(vals) == 1)
        meta[key] = vals[0]
    _need(meta["MII Status"] in {"up", "down"})
    ports = {}
    for section in sections:
        rows = section.splitlines()
        _need(bool(rows))
        name = rows[0].strip()
        groups: list[dict[str, str]] = []
        status: dict[str, str] = {}
        current: dict[str, str] = {}
        for line in rows[1:]:
            if ":" not in line:
                continue
            key, value = (part.strip() for part in line.split(":", 1))
            key = key.lower()
            if key == "system priority" and current:
                groups.append(current)
                current = {}
            if key in _ACTOR_KEYS or key in _PARTNER_KEYS:
                _need(key not in current)
                current[key] = value
            elif key in {"mii status", "aggregator id"}:
                label = "MII Status" if key == "mii status" else "Aggregator ID"
                _need(label not in status)
                status[label] = value
        if current:
            groups.append(current)
        _need(set(status) == {"MII Status", "Aggregator ID"})
        # The kernel can omit PDU detail entirely when no aggregator is attached.
        if status["Aggregator ID"] == "N/A" and not groups:
            _need(status["MII Status"] in {"up", "down"})
            ports[name] = {"status": status, "actor": None, "partner": None}
            continue
        _need(len(groups) == 2)
        _need(status["MII Status"] in {"up", "down"})
        details = []
        for group in groups:
            _need(set(group) == set(_ACTOR_KEYS if len(details) == 0 else _PARTNER_KEYS))
            numeric = set(group) - {"system mac address"}
            _need(all(group[k].isdigit() for k in numeric))
            mac = group["system mac address"].lower()
            _need(bool(re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac)))
            group["system mac address"] = mac
            details.append(group)
        ports[name] = {"status": status, "actor": details[0], "partner": details[1]}
    _need(len(ports) == 2)
    return {"meta": meta, "ports": ports}


def synchronized(
    local: str, peer: str, wanted: tuple[int, ...], *, paired=False, withdrawn=None
) -> bool:
    """Return true only for the requested, reciprocal forwarding members.

    Raises ValueError when either proc snapshot is malformed or inconsistent.
    Linux's proc file has no traffic counters; freshness is checked using
    aggregator membership and exact LACP state bits instead.
    """
    _need(type(wanted) is tuple and wanted in ((), (0,), (1,), (0, 1)))
    a, b = _parse(local), _parse(peer)
    _need(set(a["ports"]) == set(_LOCAL.values()))
    _need(set(b["ports"]) == set(_PEER.values()))
    ma, mb = a["meta"], b["meta"]
    _need(ma["MII Status"] == ("up" if wanted else "down"))
    _need(mb["MII Status"] in {"up", "down"})
    if wanted:
        _need(mb["MII Status"] == "up")
    for meta in (ma, mb):
        if wanted:
            _need(meta["Number of ports"] == str(len(wanted)))
            _need(meta["Aggregator ID"].isdigit() and int(meta["Aggregator ID"]) > 0)
        else:
            _need(meta["Number of ports"] == "0")
    inactive = []
    local_ids, peer_ids = set(), set()
    if wanted:
        _need(ma["Partner Mac Address"].lower() != mb["Partner Mac Address"].lower())
    for i in (0, 1):
        x, y = a["ports"][_LOCAL[i]], b["ports"][_PEER[i]]
        active = i in wanted
        if not active:
            _need(x["status"]["MII Status"] == "down")
            if paired:
                _need(y["status"]["MII Status"] == "down")
            for item in (x, y):
                if item["actor"] is None:
                    inactive.append("-")
                    continue
                state = int(item["actor"]["port state"])
                # Linux AD_MUX_ATTACHED can retain synchronization on an
                # attached port with collection and distribution disabled.
                # Only accept that case after confirming both carriers down.
                _need(0 <= state <= 255 and not (state & (0x30 if paired else 0x38)))
                inactive.append(str(state))
            continue
        _need(x["status"]["MII Status"] == "up" and y["status"]["MII Status"] == "up")
        _need(x["status"].get("Aggregator ID", "N/A") == ma["Aggregator ID"])
        _need(y["status"].get("Aggregator ID", "N/A") == mb["Aggregator ID"])
        xa, xp, ya, yp = x["actor"], x["partner"], y["actor"], y["partner"]
        _need(int(xa["port state"]) == 63 and int(xp["port state"]) == 63)
        _need(int(ya["port state"]) == 63 and int(yp["port state"]) == 63)
        _need(xa["system mac address"] == yp["system mac address"])
        _need(ya["system mac address"] == xp["system mac address"])
        _need(xa["system priority"] == yp["system priority"])
        _need(ya["system priority"] == xp["system priority"])
        _need(xa["port key"] == ma["Actor Key"] and xa["port key"] == yp["oper key"])
        _need(ya["port key"] == mb["Actor Key"] and ya["port key"] == xp["oper key"])
        _need(xp["oper key"] == ma["Partner Key"] and yp["oper key"] == mb["Partner Key"])
        _need(xa["system mac address"] == mb["Partner Mac Address"].lower())
        _need(ya["system mac address"] == ma["Partner Mac Address"].lower())
        _need(xa["port number"] == yp["port number"] and ya["port number"] == xp["port number"])
        _need(
            xa["port priority"] == yp["port priority"]
            and ya["port priority"] == xp["port priority"]
        )
        for actor, ids in ((xa, local_ids), (ya, peer_ids)):
            number = int(actor["port number"])
            _need(1 <= number <= 65535 and number not in ids)
            ids.add(number)
    if withdrawn is not None:
        withdrawn.extend(inactive)
    return True
