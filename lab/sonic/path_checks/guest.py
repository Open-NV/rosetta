"""Fixed two-endpoint diagnostic trial inside an isolated SONiC VS container."""

import json
import os
import re
import subprocess
import time

ENDPOINTS = {4: ("192.0.2.1", "192.0.2.2", 30), 6: ("2001:db8::1", "2001:db8::2", 64)}
MTUS = (1500, 1400)
PING = ("ping", "-c", "3", "192.0.2.1")
TRACE = ("traceroute", "-m", "5", "192.0.2.1")


def execute(args):
    return subprocess.run(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env={"LC_ALL": "C", "PATH": "/usr/sbin:/usr/bin:/sbin:/bin"},
        timeout=10,
    )


def check(*args):
    result = execute(args)
    if result.returncode:
        raise RuntimeError("setup")
    return result.stdout


def evaluate(args, kind, mtu=None):
    try:
        result = execute(args)
    except FileNotFoundError:
        return "unavailable"
    except subprocess.TimeoutExpired:
        return "timeout"
    output = result.stdout
    if kind == "oversize":
        if (
            result.returncode
            and re.search(rf"(?i)local error: message too long, mtu(?:=|: ){mtu}\b", output)
            and "bytes from" not in output
        ):
            return "local-mtu-limit"
        return "unconfirmed"
    if result.returncode:
        return "nonzero"
    if kind == "trace":
        hop = re.search(r"(?m)^\s*1\s+(.+)$", output)
        address = re.escape(args[-1])
        if (
            hop
            and re.search(rf"(?:^|[\s(]){address}(?:[)\s]|$)", hop[1])
            and "!" not in hop[1]
            and " ms" in hop[1]
        ):
            return "one-hop"
        return "unconfirmed"
    count = args[args.index("-c") + 1]
    if re.search(
        rf"(?m)^{count} packets transmitted, {count} (?:packets )?received, 0% packet loss", output
    ):
        return "replies-" + count
    return "unconfirmed"


def measure():
    results = {}
    for family, (dst, _, _) in ENDPOINTS.items():
        args = PING if family == 4 else ("ping", "-6", "-c", "3", dst)
        results[f"ping{family}"] = evaluate(args, "ping")
        args = TRACE if family == 4 else ("traceroute", "-6", "-n", "-m", "5", dst)
        results[f"trace{family}"] = evaluate(args, "trace")
    # Some images ship a dedicated IPv6 executable only. Keep both outcomes.
    results["traceroute6"] = evaluate(("traceroute6", "-n", "-m", "5", ENDPOINTS[6][0]), "trace")
    for mtu in MTUS:
        check("ip", "link", "set", "Ethernet0", "mtu", str(mtu))
        (link,) = json.loads(check("ip", "-j", "link", "show", "dev", "Ethernet0"))
        if link["mtu"] != mtu:
            raise RuntimeError("mtu")
        for family, (dst, _, _) in ENDPOINTS.items():
            bound = mtu - (28 if family == 4 else 48)
            for delta in (0, 1):
                args = (
                    "ping",
                    f"-{family}",
                    "-n",
                    "-M",
                    "do",
                    "-c",
                    "1",
                    "-W",
                    "1",
                    "-s",
                    str(bound + delta),
                    dst,
                )
                results[f"ipv{family}-{mtu}-{bound + delta}"] = evaluate(
                    args, "oversize" if delta else "ping", mtu
                )
    return results


def check_links(links):
    # Docker Desktop exposes these disabled kernel tunnel devices even on network none.
    tunnels = {
        "tunl0",
        "gre0",
        "gretap0",
        "erspan0",
        "ip_vti0",
        "ip6_vti0",
        "sit0",
        "ip6tnl0",
        "ip6gre0",
    }
    active = {row["ifname"] for row in links if "UP" in row["flags"]}
    if active != {"lo"} or any(row["ifname"] not in tunnels | {"lo"} for row in links):
        raise RuntimeError("isolation")


def trial():
    check_links(json.loads(check("ip", "-j", "link", "show")))
    for flag in ("-4", "-6"):
        if json.loads(check("ip", flag, "-j", "route", "show", "default")):
            raise RuntimeError("route")
    child = subprocess.Popen(
        ["unshare", "--net", "sleep", "160"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(60):
            if child.poll() is not None:
                raise RuntimeError("peer")
            if os.readlink(f"/proc/{child.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("namespace")
        peer = ["nsenter", "-t", str(child.pid), "-n"]
        check("ip", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "pair0")
        check("ip", "link", "set", "pair0", "netns", str(child.pid))
        check(*peer, "ip", "link", "set", "lo", "up")
        for side, (prefix, dev) in enumerate((([], "Ethernet0"), (peer, "pair0"))):
            check(*prefix, "ip", "link", "set", dev, "addrgenmode", "none")
            check(*prefix, "ip", "link", "set", dev, "up")
            for family, addresses in ENDPOINTS.items():
                check(
                    *prefix,
                    "ip",
                    "address",
                    "add",
                    f"{addresses[1 - side]}/{addresses[2]}",
                    "dev",
                    dev,
                    *(["nodad"] if family == 6 else []),
                )
        return measure()
    finally:
        child.terminate()
        child.wait(timeout=4)


if __name__ == "__main__":
    try:
        print(json.dumps(trial(), sort_keys=True))
    except Exception:
        print('{"status":"incomplete"}')
