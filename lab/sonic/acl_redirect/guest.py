"""Fixed SONiC VS trial. Only the disposable guest runs this program."""

import json
import subprocess
import sys
import time
from pathlib import Path


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def wait_for(fn, label, timeout=18):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if fn():
            return
        time.sleep(0.25)
    raise RuntimeError(label)


def command(*args, data=None):
    return subprocess.run(
        args, check=True, capture_output=True, input=data, text=True, timeout=22
    ).stdout


ADDRESSES = {
    "Ethernet4": ("192.0.2.1", "2001:db8:1::1"),
    "Ethernet8": ("192.0.2.5", "2001:db8:2::1"),
}
ETH = ["Ethernet0", "Ethernet4", "Ethernet8", "Ethernet12"]
TABLES = ("EXTRANET4", "EXTRANET6")


def run(plan):
    import redis
    from swsscommon import swsscommon

    sock = "/var/run/redis/redis.sock"
    wait_for(lambda: Path(sock).is_socket(), "redis", 75)

    def db(index):
        return redis.Redis(unix_socket_path=sock, db=index, decode_responses=True, socket_timeout=5)

    app, asic, counters, config, state = map(db, (0, 1, 2, 4, 6))

    def objects(kind):
        prefix = "ASIC_STATE:SAI_OBJECT_TYPE_" + kind + ":"
        marker = "SAI_" + kind + "_ATTR_"
        return {
            k[len(prefix) :]: {f.removeprefix(marker): v for f, v in asic.hgetall(k).items()}
            for k in sorted(asic.keys(prefix + "*"))
        }

    linked = Path("/dev/net/tun").is_char_device()
    wait_for(lambda: counters.hlen("COUNTERS_PORT_NAME_MAP") == 32, "port map", 95)
    require(not config.keys("ACL_*|EXTRANET*") and not objects("ACL_ENTRY"), "dirty baseline")
    if not linked:
        command(
            "ip",
            "-batch",
            "-",
            data="".join(
                f"link add Ethernet{i} type dummy\nlink set Ethernet{i} up\n"
                for i in range(0, 128, 4)
            ),
        )
    wait_for(lambda: app.exists("PORT_TABLE:PortInitDone"), "port initialization", 30)
    cfg = swsscommon.ConfigDBConnector()
    cfg.connect()
    Path("/tmp/links.json").write_text(json.dumps(plan["interfaces"]))
    command("sonic-cfggen", "-j", "/tmp/links.json", "--write-to-db")
    wait_for(
        lambda: all(
            state.hget("INTERFACE_TABLE|" + k, "state") == "ok"
            for k in plan["interfaces"]["INTERFACE"]
            if "|" in k
        ),
        "interface initialization",
        40,
    )
    ports = {p: counters.hget("COUNTERS_PORT_NAME_MAP", p) for p in ETH}
    require(all(ports.values()), "port identities")

    def operation():
        return {p: app.hget("PORT_TABLE:" + p, "oper_status") for p in ETH}

    def carrier(peer, status):
        command("ip", "link", "set", "peer" + str(peer), status)

    if linked:
        for peer in range(1, 5):
            carrier(peer, "down")
        time.sleep(1)
        for peer in range(1, 5):
            carrier(peer, "up")
        wait_for(lambda: set(operation().values()) == {"up"}, "front-panel carrier", 30)

    def neighbors(port, present):
        for ip in ADDRESSES[port]:
            tail = (
                [
                    "lladdr",
                    "02:00:00:12:34:01" if port == "Ethernet4" else "02:00:00:12:34:05",
                    "nud",
                    "permanent",
                ]
                if present
                else []
            )
            command("ip", "neigh", "replace" if present else "del", ip, "dev", port, *tail)
        wait_for(
            lambda: all(
                bool(app.exists("NEIGH_TABLE:" + port + ":" + ip)) == present
                for ip in ADDRESSES[port]
            ),
            "application neighbor state",
        )
        if present:
            wait_for(
                lambda: set(ADDRESSES[port]) <= {x["IP"] for x in objects("NEXT_HOP").values()},
                "next hop creation",
            )

    def acl_status():
        return {
            k.split("|", 1)[1]: state.hget(k, "status")
            for k in sorted(state.keys("ACL_RULE_TABLE|EXTRANET*"))
        }

    def clear():
        for t in TABLES:
            for name in ("PARTNER", "DENY"):
                cfg.set_entry("ACL_RULE", (t, name), None)
        wait_for(
            lambda: (
                not acl_status()
                and not objects("ACL_ENTRY")
                and not config.keys("ACL_RULE|EXTRANET*")
            ),
            "rule removal",
        )

    snapshots = []
    policies = plan["policies"]
    tables = policies["single"]["ACL_TABLE"]
    for k, v in tables.items():
        cfg.set_entry("ACL_TABLE", k, v.copy())
    wait_for(
        lambda: (
            all(state.hget("ACL_TABLE_TABLE|" + t, "status") == "Active" for t in TABLES)
            and len(objects("ACL_TABLE_GROUP_MEMBER")) == 2
        ),
        "table attachment",
        30,
    )

    def collect(label, case, *, install=True, settle=1):
        native = policies[case]
        require(native["ACL_TABLE"] == tables, "binding mismatch")
        if install:
            clear()
            for k, v in native["ACL_RULE"].items():
                cfg.set_entry("ACL_RULE", tuple(k.split("|")), v.copy())

        def ready():
            status = acl_status()
            return (
                set(status) == set(native["ACL_RULE"])
                and set(status.values()) <= {"Active", "Inactive"}
                and len(objects("ACL_ENTRY")) == list(status.values()).count("Active")
            )

        wait_for(ready, "rule processing")
        time.sleep(settle)
        require(ready(), "unstable status")
        readback = {
            "ACL_TABLE": {name: cfg.get_entry("ACL_TABLE", name) for name in TABLES},
            "ACL_RULE": {
                name: cfg.get_entry("ACL_RULE", tuple(name.split("|")))
                for name in native["ACL_RULE"]
            },
        }
        require(readback == native, "CONFIG_DB drift")
        snapshots.append(
            {
                "step": label,
                "case": case,
                "readback": readback,
                "rule_status": acl_status(),
                "neighbors": sorted(
                    k
                    for k in app.keys("NEIGH_TABLE:*")
                    if k.startswith(("NEIGH_TABLE:Ethernet4:", "NEIGH_TABLE:Ethernet8:"))
                    and k.split(":", 2)[2] in sum(ADDRESSES.values(), ())
                ),
                "entries": objects("ACL_ENTRY"),
                "ranges": objects("ACL_RANGE"),
                "next_hops": objects("NEXT_HOP"),
                "groups": objects("NEXT_HOP_GROUP_MEMBER"),
                "oper": operation(),
            }
        )

    def ingress():
        return {
            p: asic.hget("ASIC_STATE:SAI_OBJECT_TYPE_PORT:" + oid, "SAI_PORT_ATTR_INGRESS_ACL")
            for p, oid in ports.items()
        }

    binding = ingress()
    members = objects("ACL_TABLE_GROUP_MEMBER")
    tables_installed = sorted(v["ACL_TABLE_ID"] for v in members.values())
    report = {
        "ports": ports,
        "ingress": binding,
        "members": members,
        "oper": {p: app.hget("PORT_TABLE:" + p, "oper_status") for p in ETH},
        "stages": {t: objects("ACL_TABLE")[t]["ACL_STAGE"] for t in tables_installed},
        "routed_ports": {
            oid: fields["PORT_ID"]
            for oid, fields in objects("ROUTER_INTERFACE").items()
            if fields.get("PORT_ID") in ports.values()
        },
        "table_status": {t: state.hget("ACL_TABLE_TABLE|" + t, "status") for t in TABLES},
        "steps": snapshots,
    }
    collect("before-neighbors", "single")
    neighbors("Ethernet4", True)
    collect("neighbors-learned", "single", install=False, settle=4)
    collect("rules-reapplied", "single")
    neighbors("Ethernet4", False)
    collect("neighbors-removed", "single", install=False, settle=3)
    neighbors("Ethernet4", True)
    collect("neighbors-restored", "single", install=False)
    neighbors("Ethernet8", True)
    for case in ("resolved", "compat", "port", "compat-protocol", "service", "group", "datagram"):
        collect(case, case)
        if linked and case == "group":
            for status in ("down", "up"):
                carrier(2, status)
                wait_for(lambda: operation()["Ethernet4"] == status, "group member change")
                collect("group-member-" + status, case, install=False, settle=3)
    require(
        ingress() == binding and members == objects("ACL_TABLE_GROUP_MEMBER"), "binding changed"
    )
    clear()
    for t in TABLES:
        cfg.set_entry("ACL_TABLE", t, None)
    wait_for(
        lambda: (
            not state.keys("ACL_*|EXTRANET*")
            and not config.keys("ACL_*|EXTRANET*")
            and not objects("ACL_ENTRY")
            and not objects("ACL_TABLE_GROUP_MEMBER")
            and not set(tables_installed).intersection(objects("ACL_TABLE"))
        ),
        "table removal",
    )
    report["removed"] = {
        "rules": len(objects("ACL_ENTRY")),
        "bindings": len(objects("ACL_TABLE_GROUP_MEMBER")),
        "config": len(config.keys("ACL_*|EXTRANET*")),
        "status": len(state.keys("ACL_*|EXTRANET*")),
        "tables": len(set(tables_installed).intersection(objects("ACL_TABLE"))),
        "ingress": ingress(),
    }
    return report


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1])), sort_keys=True))
