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


def change(initial, commands, enabled):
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
    expected = [*initial, tuple(PORT.split())]
    if enabled:
        expected.append(tuple(CDP.split()))
    if sorted(fixed.read_config()) != sorted(expected):
        raise fixed.Failed("readback")
    time.sleep(3)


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
            change(initial, [line], enabled)
            print(f"CDP_CONFIG {name}", flush=True)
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
