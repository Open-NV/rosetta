"""Verify VyOS CDP interoperability from the second, private Ethernet port."""

import subprocess
import time

if __package__:
    from lab.discovery import exchange
    from lab.vyos.pref64 import probe as fixed
else:
    import exchange
    import fixed

PORT = "set service lldp interface eth0"
CDP = "set service lldp legacy-protocols cdp"
STEPS = ("plain", "version2", "version1", "removed")


MED = """set interfaces ethernet eth0 address 192.0.2.45/24
set service lldp management-address 192.0.2.45
set service lldp interface eth0 location coordinate-based latitude 12.125N
set service lldp interface eth0 location coordinate-based longitude 21.0125E
set service lldp interface eth0 location coordinate-based altitude 12
set service lldp interface eth0 location coordinate-based datum NAD83
"""


def apply(commands):
    script = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in commands),
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    text = fixed.run(
        ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"],
        "configure",
        stdin=("\n".join(script) + "\n").encode("ascii"),
        timeout=100,
    )
    if "ROSETTA_COMMITTED" not in text:
        raise fixed.Failed("commit")


def classify(initial, current):
    """Classify only allowlisted differences. Never report general device settings."""
    expected = [*initial, tuple(PORT.split())]
    extra = {
        "clean": [],
        "empty-parent": [tuple(CDP.split()[:-1])],
        "still-enabled": [tuple(CDP.split())],
    }
    for reason, rows in extra.items():
        if sorted(current) == sorted(expected + rows):
            return reason
    return "other"


def final_options(initial, status):
    commands = MED.splitlines()
    if status == "empty-parent":
        commands.insert(0, "delete service lldp legacy-protocols")
    elif status != "clean":
        return "skipped"
    apply(commands)
    baseline = [r for r in initial if r != ("set", "interfaces", "ethernet", "eth0")]
    expected = baseline + fixed.rows(MED)
    returned = fixed.read_config()
    if sorted(expected) == sorted(returned):
        return "exact"
    if sorted(returned) == sorted(initial + fixed.rows(MED)):
        return "with-port-parent"
    return "changed"


def run():
    initial = fixed.verify_preflight(paired=True)
    if any(row[:3] == ("set", "service", "lldp") for row in initial):
        raise fixed.Failed("baseline")
    fixed.run(["ip", "link", "set", "dev", "eth1", "up"], "interfaces")
    for name in STEPS:
        enabled = name in ("version1", "version2")
        if name != "version1":
            line = {"plain": PORT, "version2": CDP, "removed": CDP.replace("set ", "delete ", 1)}[
                name
            ]
            apply([line])
            state = classify(initial, fixed.read_config())
            if name == "removed":
                print("CDP_RESTORE", state, flush=True)
            elif state != ("still-enabled" if enabled else "clean"):
                raise fixed.Failed("readback")
            else:
                print(f"CDP_CONFIG {name}", flush=True)
            time.sleep(3)
        obs = exchange.observe(
            "eth0",
            "eth1",
            bytes.fromhex("525400123456"),
            1 if name == "version1" else 2,
            expiry=enabled,
        )
        fields = [
            obs[phase][key] for phase in ("before", "after") for key in ("lldp", "v1", "v2", "hold")
        ]
        fields.extend(
            [int(obs["learned"]), obs.get("age_seconds", 0), int(obs.get("still_present", False))]
        )
        print("CDP_SAMPLE", name, ",".join(map(str, fields)), flush=True)

    print("CDP_OPTIONS", final_options(initial, state), flush=True)


def main():
    print("\nROSETTA_STARTED", flush=True)
    try:
        run()
    except fixed.Failed as exc:
        error = exc.reason
    except subprocess.SubprocessError:
        error = "control"
    except OSError:
        error = "socket"
    except ValueError:
        error = "observation"
    except Exception:
        error = "internal"
    else:
        print("CDP_DONE", flush=True)
        return 0
    print("CDP_FAILED", error, flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
