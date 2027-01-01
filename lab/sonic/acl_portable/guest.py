"""Read back one fixed pair of synthetic named ACLs inside the disposable VS guest."""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

EXPECTED = "7afb04aca5f0248a6466cd040f4ffe8c0356bd1904efbe8f86098c20ab241e42"


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def wait_for(fn, label, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if fn():
            return
        time.sleep(0.25)
    raise RuntimeError(label)


def command(*args, data=None, timeout=25):
    return subprocess.run(
        args, check=True, capture_output=True, text=True, timeout=timeout, input=data
    ).stdout


def run(plan):
    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    require(hashlib.sha256(canonical).hexdigest() == EXPECTED, "unapproved ACL plan")
    require(
        set(plan) == {"ACL_TABLE", "ACL_RULE", "PORT"}
        and set(plan["ACL_TABLE"]) == {"WEB4", "WEB6"}
        and len(plan["ACL_RULE"]) == 6
        and set(plan["PORT"]) == {"Ethernet0"},
        "unexpected ACL objects",
    )

    import redis
    from swsscommon import swsscommon

    sock = "/var/run/redis/redis.sock"
    wait_for(lambda: Path(sock).is_socket(), "redis", 75)

    def db(index):
        return redis.Redis(unix_socket_path=sock, db=index, decode_responses=True, socket_timeout=5)

    app, asic, counters, config, state = map(db, (0, 1, 2, 4, 6))
    wait_for(lambda: counters.hlen("COUNTERS_PORT_NAME_MAP") == 32, "port map", 95)
    if not Path("/dev/net/tun").is_char_device():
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
    require(
        not config.keys("ACL_*|WEB*")
        and not state.keys("ACL_*|WEB*")
        and not asic.keys("ASIC_STATE:SAI_OBJECT_TYPE_ACL_ENTRY:*"),
        "dirty ACL baseline",
    )
    require(config.exists("PORT|Ethernet0"), "port config")

    cfg = swsscommon.ConfigDBConnector()
    cfg.connect()
    cfg.mod_entry("PORT", "Ethernet0", plan["PORT"]["Ethernet0"].copy())
    for name, fields in plan["ACL_TABLE"].items():
        cfg.set_entry("ACL_TABLE", name, fields.copy())
    wait_for(
        lambda: all(
            state.hget("ACL_TABLE_TABLE|" + name, "status") in {"Active", "Inactive"}
            for name in plan["ACL_TABLE"]
        ),
        "table programming",
        30,
    )

    def clear():
        for name in plan["ACL_RULE"]:
            cfg.set_entry("ACL_RULE", tuple(name.split("|")), None)
        wait_for(
            lambda: (
                not state.keys("ACL_RULE_TABLE|WEB*")
                and not asic.keys("ASIC_STATE:SAI_OBJECT_TYPE_ACL_ENTRY:*")
                and not config.keys("ACL_RULE|WEB*")
            ),
            "ACL removal",
            20,
        )

    # Compare only priority assignments, keeping tables, packet selectors
    # and actions fixed. Remove each set before installing its successor.
    from copy import deepcopy

    high = deepcopy(plan)
    for name, rule in high["ACL_RULE"].items():
        rule["priority"] = str(65536 - int(name.rsplit("_", 1)[1]))
    before = observe(cfg, state, asic, high)
    clear()
    result = observe(cfg, state, asic, plan)
    clear()
    again = observe(cfg, state, asic, plan)
    require(result == again, "inconsistent repeated installation")
    result["repeat_matched"] = True
    result["high_priority_comparison"] = before
    return result


def observe(cfg, state, asic, plan):
    for name, fields in plan["ACL_RULE"].items():
        cfg.set_entry("ACL_RULE", tuple(name.split("|")), fields.copy())

    table_names = sorted(plan["ACL_TABLE"])
    rule_names = sorted(plan["ACL_RULE"])

    def statuses():
        table_rows = {
            key.removeprefix("ACL_TABLE_TABLE|"): state.hgetall(key)
            for key in sorted(state.keys("ACL_TABLE_TABLE|WEB*"))
        }
        rule_rows = {
            key.removeprefix("ACL_RULE_TABLE|"): state.hgetall(key)
            for key in sorted(state.keys("ACL_RULE_TABLE|WEB*"))
        }
        return table_rows, rule_rows

    def ready():
        tables, rules = statuses()
        return (
            set(tables) == set(table_names)
            and set(rules) == set(rule_names)
            and all(row.get("status") in {"Active", "Inactive"} for row in tables.values())
            and all(row.get("status") in {"Active", "Inactive"} for row in rules.values())
        )

    wait_for(ready, "ACL state rows", 18)
    time.sleep(1)
    require(ready(), "unstable ACL state")

    readback = {
        "ACL_TABLE": {name: cfg.get_entry("ACL_TABLE", name) for name in table_names},
        "ACL_RULE": {
            name: cfg.get_entry("ACL_RULE", tuple(name.split("|"))) for name in rule_names
        },
    }
    require(readback == {key: plan[key] for key in ("ACL_TABLE", "ACL_RULE")}, "CONFIG_DB drift")
    table_state, rule_state = statuses()
    require(
        cfg.get_entry("PORT", "Ethernet0").get("description") == "ROSETTA-ACL", "port description"
    )
    entries = [asic.hgetall(k) for k in asic.keys("ASIC_STATE:SAI_OBJECT_TYPE_ACL_ENTRY:*")]
    programmed = sorted(
        [
            {
                "priority": int(e["SAI_ACL_ENTRY_ATTR_PRIORITY"]),
                "action": e.get("SAI_ACL_ENTRY_ATTR_ACTION_PACKET_ACTION"),
                "selectors": sorted(
                    k.removeprefix("SAI_ACL_ENTRY_ATTR_FIELD_")
                    for k in e
                    if k.startswith("SAI_ACL_ENTRY_ATTR_FIELD_")
                ),
            }
            for e in entries
        ],
        key=lambda r: (r["priority"], r["selectors"]),
    )

    def count(kind):
        return len(asic.keys("ASIC_STATE:SAI_OBJECT_TYPE_" + kind + ":*"))

    return {
        "config_readback": readback,
        "entries": programmed,
        "port_description_matched": True,
        "state_db": {"tables": table_state, "rules": rule_state},
        "asic_counts": {
            "ACL_TABLE": count("ACL_TABLE"),
            "ACL_ENTRY": count("ACL_ENTRY"),
            "ACL_TABLE_GROUP_MEMBER": count("ACL_TABLE_GROUP_MEMBER"),
            "ACL_COUNTER": count("ACL_COUNTER"),
        },
        "forwarding_tested": False,
    }


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1])), sort_keys=True))
