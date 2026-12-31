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

    require(Path("/dev/net/tun").is_char_device(), "no virtual links")
    wait_for(lambda: counters.hlen("COUNTERS_PORT_NAME_MAP") == 32, "port map", 95)
    wait_for(lambda: app.exists("PORT_TABLE:PortInitDone"), "port initialization", 30)
    cfg = swsscommon.ConfigDBConnector()
    cfg.connect()
    ports = {p: counters.hget("COUNTERS_PORT_NAME_MAP", p) for p in plan["ports"]}
    require(all(ports.values()), "port identities")
    for port, fields in plan["ports"].items():
        cfg.mod_entry("PORT", port, fields.copy())

    def operation():
        return {p: app.hget("PORT_TABLE:" + p, "oper_status") for p in ports}

    for status in ("down", "up"):
        for peer in range(1, 5):
            command("ip", "link", "set", "peer" + str(peer), status)
        time.sleep(1)
    wait_for(lambda: set(operation().values()) == {"up"}, "front-panel carrier", 35)

    def ingress():
        return {
            p: asic.hget("ASIC_STATE:SAI_OBJECT_TYPE_PORT:" + oid, "SAI_PORT_ATTR_INGRESS_ACL")
            for p, oid in ports.items()
        }

    def empty():
        return not (
            config.keys("ACL_*|CLIENT*")
            or state.keys("ACL_*|CLIENT*")
            or objects("ACL_ENTRY")
            or objects("ACL_TABLE_GROUP_MEMBER")
        ) and all(value in (None, "oid:0x0") for value in ingress().values())

    require(empty(), "dirty baseline")
    steps = []
    for ident, native in plan["cases"].items():
        (name,) = native["ACL_TABLE"]
        fields = native["ACL_TABLE"][name]
        rules = native["ACL_RULE"]
        cfg.set_entry("ACL_TABLE", name, fields.copy())
        status_key = "ACL_TABLE_TABLE|" + name
        wait_for(
            lambda: (
                state.hget(status_key, "status") == "Active"
                and len(objects("ACL_TABLE_GROUP_MEMBER")) == len(fields["ports"])
            ),
            ident + " attachment",
        )
        for key, rule in rules.items():
            cfg.set_entry("ACL_RULE", tuple(key.split("|")), rule.copy())

        def statuses():
            return {k: state.hget("ACL_RULE_TABLE|" + k, "status") for k in rules}

        def ready():
            values = list(statuses().values())
            return set(values) <= {"Active", "Inactive"} and len(
                objects("ACL_ENTRY")
            ) == values.count("Active")

        wait_for(ready, ident + " rules")
        time.sleep(0.5)
        require(ready(), ident + " unstable")
        readback = {
            "ACL_TABLE": {name: cfg.get_entry("ACL_TABLE", name)},
            "ACL_RULE": {key: cfg.get_entry("ACL_RULE", tuple(key.split("|"))) for key in rules},
        }
        require(readback == native, ident + " CONFIG_DB drift")
        members = objects("ACL_TABLE_GROUP_MEMBER")
        installed = {v["ACL_TABLE_ID"] for v in members.values()}
        tables = objects("ACL_TABLE")
        step = {
            "id": ident,
            "readback": readback,
            "table_status": state.hget(status_key, "status"),
            "rule_status": statuses(),
            "oper": operation(),
            "ingress": ingress(),
            "members": members,
            "stages": {t: tables[t]["ACL_STAGE"] for t in installed},
            "entries": objects("ACL_ENTRY"),
        }
        for key in rules:
            cfg.set_entry("ACL_RULE", tuple(key.split("|")), None)
        wait_for(
            lambda: not objects("ACL_ENTRY") and not state.keys("ACL_RULE_TABLE|CLIENT*"),
            ident + " rule removal",
        )
        cfg.set_entry("ACL_TABLE", name, None)
        wait_for(lambda: empty() and installed.isdisjoint(objects("ACL_TABLE")), ident + " detach")
        step["removed"] = True
        steps.append(step)
    log = Path("/var/log/syslog")
    messages = log.read_text(errors="replace").lower() if log.is_file() else ""
    return {
        "ports": ports,
        "steps": steps,
        "log_checked": bool(messages),
        "startup_version_warning": any(
            "version" in line and "required" in line for line in messages.splitlines()
        ),
        "reboot_backend_warning": any(
            "rebootbackend" in line and ("fail" in line or "error" in line)
            for line in messages.splitlines()
        ),
    }


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1])), sort_keys=True))
