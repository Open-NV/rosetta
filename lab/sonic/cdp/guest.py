"""Private SONiC VS discovery test. No external interfaces or host data."""

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

BINARY = "/usr/sbin/lldpd"
START = "/usr/sbin/lldpd -d -I Ethernet[0-9]*,eth0 -C eth0"
MAC = bytes.fromhex("020000002600")
STEPS = ("plain", "version2", "version1", "removed")


def require(ok):
    if not ok:
        raise ValueError("Unexpected discovery lab state")


def launch(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True, timeout=10).stdout


def preflight():
    require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").is_file())
    require(os.statvfs("/").f_flag & os.ST_RDONLY)
    links = json.loads(launch("ip", "-j", "link", "show"))
    require({r["ifname"] for r in links if "UP" in r["flags"]} == {"lo"})
    for family in ("-4", "-6"):
        require(not json.loads(launch("ip", family, "-j", "route", "show", "default")))
    supervisor = Path("/etc/supervisor/conf.d/supervisord.conf").read_text()
    require(
        [line for line in supervisor.splitlines() if line.startswith("command=" + BINARY + " ")]
        == ["command=" + START]
    )
    version = launch(BINARY, "-vv")
    require(version.startswith("lldpd 1.0.16\n") and "CDP" in version)
    sources = [
        BINARY,
        "/usr/bin/lldpmgrd",
        "/usr/local/yang-models/sonic-lldp.yang",
        "/usr/share/sonic/templates/lldpd.conf.j2",
        "/usr/share/sonic/templates/lldpdSysDescr.conf.j2",
    ]
    return {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in sources}


def render(settings):
    # Supply the same synthetic metadata for the baseline and each LLDP variation.
    config = {"DEVICE_METADATA": {"localhost": {"hostname": "sonic-lab", "hwsku": "Lab"}}}
    require(set(settings) <= {"LLDP"})
    return launch(
        "sonic-cfggen",
        "-a",
        json.dumps({**config, **settings, "namespace_id": ""}),
        "-t",
        "/usr/share/sonic/templates/lldpd.conf.j2",
        "-y",
        "/etc/sonic/sonic_version.yml",
        "-t",
        "/usr/share/sonic/templates/lldpdSysDescr.conf.j2",
    )


def measure(result, exchange, inputs):
    result["sources"] = preflight()
    result["phase"] = "templates"
    baseline = render({})
    require(
        baseline.startswith(
            "configure system hostname sonic-lab\nconfigure lldp portidsubtype ifname\npause\n"
        )
    )
    result["template_matches_baseline"] = {
        key: render(value) == baseline for key, value in inputs.items()
    }
    # Load only the baseline. Shorten LLDP intervals to fit the observation window.
    config = Path("/tmp/lab.conf")
    config.write_text(baseline + "\nconfigure lldp tx-interval 2\nconfigure lldp tx-hold 3\n")
    launch("ip", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "peer0")
    for n, name in enumerate(("Ethernet0", "peer0")):
        launch("ip", "link", "set", name, "address", f"02:00:00:00:26:0{n}", "up")
    Path("/run/lldpd").mkdir(exist_ok=True)
    for stage in STEPS:
        result["phase"] = stage
        enabled = stage in ("version1", "version2")
        version = 1 if stage == "version1" else 2
        args = [*START.split(), "-d", "-k", "-i", "-O", str(config)]
        if enabled:
            args.append("-c")
        daemon = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
        )
        try:
            time.sleep(2)
            require(daemon.poll() is None)
            exchange.control("resume")
            time.sleep(1)
            require(
                "lldp.Ethernet0.chassis.name=sonic-lab" in exchange.control("show", "interfaces")
            )
            result["observations"][stage] = exchange.observe(
                "Ethernet0", "peer0", MAC, version, expiry=enabled
            )
            require(daemon.poll() is None)
        finally:
            if daemon.poll() is None:
                daemon.terminate()
            _, warnings = daemon.communicate(timeout=6)
            result["monitor_root"][stage] = b"monitor running as root" in warnings
    result["phase"] = "complete"


def main():
    result = {"phase": "preflight", "observations": {}, "monitor_root": {}}
    try:
        for path, text in zip(("cdp.py", "exchange.py"), sys.argv[1:3], strict=True):
            with (Path("/tmp") / path).open("x", encoding="ascii") as f:
                f.write(text)
        sys.path.insert(0, "/tmp")
        import exchange

        measure(result, exchange, json.loads(sys.argv[3]))
    except Exception as exc:
        result["error"] = type(exc).__name__
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        result["error_line"] = tb.tb_lineno
        result["function"] = tb.tb_frame.f_code.co_name
    print(json.dumps(result))


if __name__ == "__main__":
    main()
