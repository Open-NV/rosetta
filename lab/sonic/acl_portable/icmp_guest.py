"""Verify exact ICMPv6 selectors in the isolated SONiC VS databases."""

import hashlib
import json
import sys
from pathlib import Path

EXPECTED = "366648c83c91b9ee55afdade3ccc0d6877fe6180b1a0d115541ecf3922c8770a"


def run(plan):
    raw = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("unreviewed ICMPv6 plan")
    if not Path("/.dockerenv").is_file() or not Path("/dev/net/tun").is_char_device():
        raise RuntimeError("expected isolated TAP lab")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import guest
    import redis
    from swsscommon import swsscommon

    sock = "/var/run/redis/redis.sock"
    guest.wait_for(lambda: Path(sock).is_socket(), "redis", 75)

    def db(index):
        return redis.Redis(unix_socket_path=sock, db=index, decode_responses=True, socket_timeout=5)

    app, asic, counters, config, state = map(db, (0, 1, 2, 4, 6))
    guest.wait_for(lambda: counters.hlen("COUNTERS_PORT_NAME_MAP") == 32, "port map", 95)
    guest.wait_for(lambda: app.exists("PORT_TABLE:PortInitDone"), "ports", 30)
    entries = "ASIC_STATE:SAI_OBJECT_TYPE_ACL_ENTRY:*"
    guest.require(
        not config.keys("ACL_*|WEB*")
        and not state.keys("ACL_*|WEB*")
        and not asic.keys(entries)
        and config.exists("PORT|Ethernet0"),
        "dirty baseline",
    )
    cfg = swsscommon.ConfigDBConnector()
    cfg.connect()
    cfg.mod_entry("PORT", "Ethernet0", plan["PORT"]["Ethernet0"].copy())
    cfg.set_entry("ACL_TABLE", "WEB6", plan["ACL_TABLE"]["WEB6"].copy())
    guest.wait_for(
        lambda: state.hget("ACL_TABLE_TABLE|WEB6", "status") in {"Active", "Inactive"},
        "WEB6",
        30,
    )

    def observe():
        result = guest.observe(cfg, state, asic, plan)
        fields = ("IPV6_NEXT_HEADER", "ICMPV6_TYPE", "ICMPV6_CODE")
        matches = {}
        for key in asic.keys(entries):
            data = asic.hgetall(key)
            priority = data["SAI_ACL_ENTRY_ATTR_PRIORITY"]
            guest.require(priority not in matches, "duplicate priority")
            matches[priority] = {
                name: data["SAI_ACL_ENTRY_ATTR_FIELD_" + name]
                for name in fields
                if "SAI_ACL_ENTRY_ATTR_FIELD_" + name in data
            }
        result["header_matches"] = matches
        return result

    first = observe()
    for name in plan["ACL_RULE"]:
        cfg.set_entry("ACL_RULE", tuple(name.split("|")), None)
    guest.wait_for(
        lambda: (
            not state.keys("ACL_RULE_TABLE|WEB*")
            and not asic.keys(entries)
            and not config.keys("ACL_RULE|WEB*")
        ),
        "rule removal",
        25,
    )
    second = observe()
    guest.require(first == second, "different state after reinstall")
    second["repeat_matched"] = True
    return second


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1])), sort_keys=True))
