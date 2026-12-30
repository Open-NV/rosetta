"""Exercise only the two synthetic ICMP filters on the guest-only Ethernet hub."""

import json
import os
import re
import select
import signal
import subprocess
import time
from pathlib import Path

PEERS = (("192.0.2.10", "192.0.2.1", 3), ("198.51.100.20", "198.51.100.1", 2))
NS = "rosetta-icmp"
FILE = Path("/tmp/rosetta-vyos-capture.pcap")
SLOTS = ("live-a", "live-b", "file-a", "file-b")
LAUNCH = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]


def command(slot):
    peer = PEERS[SLOTS.index(slot) % 2][0]
    save = f" save {FILE}" if slot.startswith("file-") else ""
    return f"monitor traffic interface eth0{save} filter 'icmp and host {peer}'"


def run(*argv):
    return subprocess.run(
        argv,
        check=True,
        timeout=12,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout


def preflight():
    if (
        os.geteuid() != 0
        or Path(__file__).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or os.path.lexists(FILE)
        or Path("/run/netns", NS).exists()
    ):
        raise ValueError("preflight")
    links = {
        item["ifname"]: item.get("address") for item in json.loads(run("ip", "-j", "link", "show"))
    }
    if (links.get("eth0"), links.get("eth1")) != ("52:54:00:12:34:56", "52:54:00:12:34:57"):
        raise ValueError("wiring")
    for family in ("-4", "-6"):
        for route in json.loads(run("ip", family, "-j", "route", "show", "default")):
            if route.get("type") not in {"unreachable", "prohibit", "blackhole", "throw"}:
                raise ValueError("route")


def configure():
    run("ip", "link", "set", "eth1", "netns", NS)
    run("ip", "-n", NS, "link", "set", "lo", "up")
    for peer, local, _ in PEERS:
        run("ip", "address", "add", local + "/24", "dev", "eth0")
        run("ip", "-n", NS, "address", "add", peer + "/24", "dev", "eth1")
    run("ip", "link", "set", "eth0", "up")
    run("ip", "-n", NS, "link", "set", "eth1", "up")


def traffic(warm=False):
    for peer, local, count in PEERS:
        n = "1" if warm else str(count)
        result = run(
            "ip",
            "netns",
            "exec",
            NS,
            "ping",
            "-n",
            "-c",
            n,
            "-i",
            "0.25",
            "-w",
            "5",
            "-I",
            peer,
            local,
        )
        if not re.search(
            rf"(?m)^{n} packets transmitted, {n} (?:packets )?received,", result.decode("ascii")
        ):
            raise ValueError("ping")


def stop_capture(root):
    # Follow only the child tree started by this probe. Do not signal other processes.
    parents = {}
    candidates = []
    for name in Path("/proc").iterdir():
        if not name.name.isdecimal():
            continue
        try:
            pid = int(name.name)
            fields = (name / "stat").read_text().rsplit(")", 1)[1].split()
            parents[pid] = int(fields[1])
            if (name / "comm").read_text().strip() == "tcpdump":
                candidates.append(pid)
        except (FileNotFoundError, ProcessLookupError):
            continue
    targets = []
    for pid in candidates:
        ancestor = pid
        while ancestor in parents and ancestor != root:
            ancestor = parents[ancestor]
        if ancestor == root:
            targets.append(pid)
    if len(targets) != 1:
        raise ValueError("capture process")
    os.kill(targets[0], signal.SIGINT)


def counts(buffer):
    def get(label):
        values = re.findall(rb"(?m)^([0-9]{1,4}) packets " + label + rb"\r*$", buffer)
        if len(values) != 1:
            raise ValueError("summary")
        return int(values[0])

    return get(b"captured"), get(b"dropped by kernel")


def verify_file(index):
    if not FILE.is_file() or FILE.is_symlink() or not 24 < FILE.stat().st_size <= 65536:
        raise ValueError("file")
    peer, local, n = PEERS[index]

    # Reduce the temporary file to counts inside the guest. Never print packet data.
    def packets(*expr):
        return len(run("tcpdump", "-nn", "-q", "-r", str(FILE), *expr).splitlines())

    return (
        packets() == 2 * n
        and packets("icmp", "and", "src", peer, "and", "dst", local) == n
        and packets("icmp", "and", "src", local, "and", "dst", peer) == n
    )


def observe(slot):
    phase = "launch"
    proc = None
    try:
        script = (
            "unset HISTFILE\nset +o history\nsource /opt/vyatta/etc/functions/script-template\nrun "
            + command(slot)
            + "\n"
        )
        proc = subprocess.Popen(
            LAUNCH,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        proc.stdin.write(script.encode("ascii"))
        proc.stdin.close()
        proc.stdin = None
        deadline = time.monotonic() + 20
        data = b""
        while b"listening on eth0" not in data:
            left = deadline - time.monotonic()
            if left <= 0 or len(data) > 16384 or not select.select([proc.stdout], [], [], left)[0]:
                return "timeout"
            chunk = os.read(proc.stdout.fileno(), 4096)
            if not chunk:
                return "returned"
            data += chunk
        phase = "traffic"
        time.sleep(0.5)
        traffic()
        time.sleep(1.4)
        phase = "stop"
        stop_capture(proc.pid)
        rest, _ = proc.communicate(timeout=12)
        phase = "summary"
        seen, dropped = counts(data + rest)
        if seen > 99 or dropped > 99:
            return phase
        index = SLOTS.index(slot) % 2
        if slot.startswith("file-"):
            phase = "file"
            if not verify_file(index):
                return phase
        elif os.path.lexists(FILE):
            return "file"
        return f"counts 3 2 {seen} {dropped}"
    except Exception:
        return phase
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        if os.path.lexists(FILE):
            FILE.unlink()


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = False
    step = "preflight"
    try:
        preflight()
        step = "setup"
        run("ip", "netns", "add", NS)
        created = True
        configure()
        step = "warmup"
        traffic(warm=True)
        print("MONITOR ready", flush=True)
        step = "monitor"
        for slot in SLOTS:
            result = observe(slot)
            print(f"MONITOR {slot} {result}", flush=True)
            if result in {"stop", "timeout", "traffic", "launch"}:
                raise ValueError("unconfirmed stop")
        step = "cleanup"
        run("ip", "netns", "del", NS)
        created = False
        if os.path.lexists(FILE) or Path("/run/netns", NS).exists():
            raise ValueError("cleanup")
        print("MONITOR cleaned", flush=True)
        return 0
    except Exception:
        print("MONITOR fail " + step, flush=True)
        return 1
    finally:
        if created:
            try:
                run("ip", "netns", "del", NS)
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
