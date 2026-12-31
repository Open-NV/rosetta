"""Save one translated IOS XE policy, withdraw routes, restart cEOS and repeat."""

import hashlib
import json
import re
import select
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignError
from lab.eos.cli_session import CliPty
from lab.eos.ipv6 import datagrams, invoke, prepare, session
from lab.eos.vlan_path.probe import verify
from lab.eos.vlan_restart.probe import restart, started
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

SOURCE = Path(__file__).resolve().parents[3] / "examples/iosxe-bgp-ipv6-filters.cfg"
EXPECTED = "cbf8c91d38de5fdbc06ded4bf4810e70b7cf6ce8bb0415fcf329a034d97276da"
LINKS = [
    *session.STEPS[:10],
    ("interface Ethernet2", "interface"),
    ("no switchport", "interface"),
    ("ipv6 address 2001:db8:2::1/64", "interface"),
    ("exit", "global"),
]
NETWORKS = ["network " + prefix for prefix in (session.ALLOWED_OUT, session.DENIED_OUT)]
TESTER = "rosetta-ingress"


def candidate():
    data = to_openconfig(parse("iosxe", SOURCE.read_text()), platform="iosxe")
    rendered = translate("eos", from_openconfig(data, platform="eos"))
    if hashlib.sha256(rendered.encode()).hexdigest() != EXPECTED:
        raise CampaignError("Unexpected filter translation")
    if to_openconfig(parse("eos", rendered), platform="eos") != data:
        raise CampaignError("Translated policy changed meaning")
    return data, rendered


def plan(rendered):
    if hashlib.sha256(rendered.encode()).hexdigest() != EXPECTED:
        raise CampaignError("Only the reviewed IPv6 lab translation is allowed")
    yield from LINKS
    mode = "global"
    for line in rendered.splitlines():
        if line == "!":
            continue
        if line == line.strip():
            if mode != "global":
                yield "exit", "global"
            if line.startswith("ipv6 prefix-list "):
                mode = "ipv6-pfx"
            elif line.startswith("route-map "):
                mode = "route-map"
            elif line == "router bgp 64512":
                mode = "bgp"
            else:
                raise CampaignError("Unexpected policy section")
        if line.strip() == "address-family ipv6":
            mode = "bgp-af"
        yield line.strip(), mode
    for network in NETWORKS:
        yield network, "bgp-af"
    yield "end", "exec"


def model(raw):
    # EOS may reorder named prefix lists. Preserve rule order within each list and map.
    parsed = parse("eos", raw)
    for groups in parsed[ROOT].get("routing-policy", {}).values():
        groups.sort(key=lambda group: group["name"])
    return parsed


def peer_config(rendered, withdrawn):
    expected = rendered.removesuffix("!\n")
    return expected + "".join("  " + cmd + "\n" for cmd in NETWORKS[int(withdrawn) :]) + "!\n"


def extract(raw, rendered, withdrawn):
    expected = peer_config(rendered, withdrawn)
    permitted = {line.strip() for line in expected.splitlines()}
    selected = []
    active = False
    for line in raw.splitlines():
        cmd = line.strip()
        if not cmd or cmd.startswith("!"):
            continue
        if cmd == line:
            active = cmd.startswith(("ipv6 prefix-list ", "route-map ", "router bgp "))
        if active:
            if cmd not in permitted:
                raise CampaignError("Unexpected command in policy readback")
            selected.append(line.rstrip())
    selected = "\n".join(selected) + "\n!\n"
    if model(selected) != model(expected):
        raise CampaignError("Filter or network changed scope")
    return selected


def configure(cid, rendered):
    with closing(CliPty(cid)) as cli:
        prompt, _ = cli.wait_prompt(timeout=90)
        if not re.fullmatch(r"[A-Za-z0-9_.:-]+#", prompt):
            raise CampaignError("Expected privileged CLI")
        cli.command("terminal length 0", "exec", prompt[:-1])
        status = cli.command("show interfaces status", "exec", prompt[:-1])
        if sorted(re.findall(r"(?m)^\s*Et(?:hernet)?([12])\s", status)) != ["1", "2"]:
            raise CampaignError("Expected two lab ports")
        cli.command("configure", "global", prompt[:-1])
        for cmd, mode in plan(rendered):
            for attempt in range(7):
                try:
                    cli.command(cmd, mode, session.HOSTNAME)
                    break
                except RuntimeError as exc:
                    if (
                        cmd not in {"ip routing", "ipv6 unicast-routing"}
                        or "unavailable command" not in str(exc).lower()
                        or attempt == 6
                    ):
                        raise
                    time.sleep(15)
        extract(cli.command("show running-config", "exec", session.HOSTNAME), rendered, False)
        cli.command("copy running-config startup-config", "exec", session.HOSTNAME)


def observe(cid, path, rendered, withdrawn):
    with closing(CliPty(cid)) as cli:
        name = invoke.checked_prompt(cli, timeout=30)
        for view in ("running", "startup"):
            raw = cli.command("show " + view + "-config", "exec", name)
            if "hostname " + session.HOSTNAME not in raw.splitlines():
                raise CampaignError("The configuration did not retain the IPv6 lab hostname")
            scoped = extract(raw, rendered, withdrawn and view == "running")
            suffix = "-withdrawn" if withdrawn else ""
            (path / f"{view}{suffix}.cfg").write_text(scoped)
        return name == session.HOSTNAME


def await_restore(cid, directory, rendered):
    # The version command can become available before EOS finishes loading startup-config.
    history = []
    deadline = time.monotonic() + 150
    for attempt in range(25):
        verify(cid)
        sample = {}
        for view in ("startup", "running"):
            try:
                reply = subprocess.run(
                    ["docker", "exec", cid, "Cli", "-p", "15", "-c", "show " + view + "-config"],
                    timeout=25,
                    capture_output=True,
                    text=True,
                )
            except subprocess.TimeoutExpired:
                # Discard partial output. Both views must match in a single attempt.
                sample[view + "_responded"] = False
                break
            sample[view + "_hostname"] = "hostname " + session.HOSTNAME in reply.stdout.splitlines()
            try:
                extract(reply.stdout, rendered, False)
                sample[view + "_filters"] = reply.returncode == 0
            except (CampaignError, ConfigError):
                sample[view + "_filters"] = False
        history.append(sample)
        (directory / "readiness.json").write_text(json.dumps(history, indent=2) + "\n")
        if all(sample.values()):
            return
        if time.monotonic() >= deadline:
            break
        if attempt < 24:
            time.sleep(4)
    raise CampaignError("Did not observe saved IPv6 settings and hostname after restart")


def endpoints(cid):
    prepare.prepare(cid)
    for args in (
        ("netns", "add", TESTER),
        ("link", "set", "labacl0", "netns", TESTER),
        ("-n", TESTER, "link", "set", "labacl0", "up"),
        ("-n", TESTER, "-6", "addr", "add", datagrams.SOURCE + "/64", "dev", "labacl0", "nodad"),
        (
            "-n",
            TESTER,
            "-6",
            "route",
            "add",
            "2001:db8::/32",
            "via",
            "2001:db8:2::1",
            "dev",
            "labacl0",
        ),
        *[
            (
                "-n",
                prepare.NAMESPACE,
                "-6",
                "addr",
                "add",
                datagrams.TARGETS[label] + "/128",
                "dev",
                "lo",
                "nodad",
            )
            for label in ("accepted", "denied")
        ],
    ):
        subprocess.run(
            ["docker", "exec", cid, "ip", *args], check=True, capture_output=True, timeout=8
        )


def check_sender(cid, directory):
    # A veth may carry a partial UDP checksum to a software switch. Compare
    # the same direct peer destination before and after sender-side checksums.
    receiver = invoke.verify_namespace(cid)
    tester = ["ip", "netns", "exec", TESTER]

    def read(launcher, *args):
        proc = subprocess.run(
            ["docker", "exec", cid, *launcher, *args],
            text=True,
            capture_output=True,
            check=True,
            timeout=8,
        )
        return proc.stdout

    def checksums():
        raw = read(tester, "ethtool", "-k", "labacl0")
        match = re.search(r"(?m)^tx-checksumming: (on|off)\b", raw)
        if not match:
            raise CampaignError("No sender checksum setting")
        return match[1]

    def errors():
        raw = read(receiver, "cat", "/proc/net/snmp6")
        return int(dict(line.split() for line in raw.splitlines())["Udp6InCsumErrors"])

    readings = {}
    for condition in ("initial", "software"):
        if condition == "software":
            read(tester, "ethtool", "-K", "labacl0", "tx", "off")
        tx = checksums()
        prior = errors()
        delivered = traffic(cid, "control")["connected"]
        readings[condition] = {
            "tx_offload": tx,
            "received": delivered,
            "bad_checksums": errors() - prior,
        }
        (directory / "sender.json").write_text(json.dumps(readings, indent=2) + "\n")
    if readings["software"]["tx_offload"] != "off":
        raise CampaignError("Sender offload did not change")


def traffic(cid, stage):
    verify(cid)
    receiver = invoke.verify_namespace(cid)
    sender = [
        TESTER if word == prepare.NAMESPACE else word.replace("/" + prepare.NAMESPACE, "/" + TESTER)
        for word in receiver
    ]
    source = Path(datagrams.__file__).read_text()
    command = ["docker", "exec", cid]
    with subprocess.Popen(
        [*command, *receiver, "python3", "-c", source, "receive", stage],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as worker:
        if (
            not select.select([worker.stdout], [], [], 7)[0]
            or worker.stdout.readline().strip() != "ready"
        ):
            raise CampaignError("Peer could not listen for the transit probes")
        subprocess.run(
            [*command, *sender, "python3", "-c", source, "send", stage],
            timeout=6,
            check=True,
            capture_output=True,
        )
        out, _ = worker.communicate(timeout=8)
        if worker.returncode:
            raise CampaignError("IPv6 transit probe verification failed")
        return json.loads(out)


def passed(counts, active):
    return counts == {
        "connected": datagrams.COUNT,
        "accepted": datagrams.COUNT if active else 0,
        "denied": 0,
    }


def run(cid, root):
    if not re.fullmatch("[0-9a-f]{64}", cid) or (root / "progress.json").exists():
        raise CampaignError("Expected a new isolated guest")
    verify(cid)
    data, rendered = candidate()
    (root / "openconfig.json").write_text(json.dumps(data, indent=2) + "\n")
    (root / "translated.cfg").write_text(rendered)
    (root / "submitted.txt").write_text("".join(cmd + "\n" for cmd, _ in plan(rendered)))
    results = {"boot": [], "prompt_matches_hostname": {}, "traffic": {}, "complete": False}

    def save():
        (root / "progress.json").write_text(json.dumps(results, indent=2) + "\n")

    save()
    for stage, removed in (("before", "removed"), ("restored", "removed-again")):
        directory = root / stage
        directory.mkdir(mode=0o700)
        if stage == "before":
            configure(cid, rendered)
        else:
            # Drop only the two endpoints we created on the first boot. Their
            # namespace names can survive a restart even when the links do not.
            verify(cid)
            for namespace in (TESTER, prepare.NAMESPACE):
                subprocess.run(
                    ["docker", "exec", cid, "ip", "netns", "delete", namespace],
                    check=True,
                    capture_output=True,
                    timeout=10,
                )
            restart(cid)
        results["boot"].append(started(cid).decode("ascii"))
        save()
        if stage == "restored":
            await_restore(cid, directory, rendered)
        results["prompt_matches_hostname"][stage] = observe(cid, directory, rendered, False)
        save()
        endpoints(cid)
        check_sender(cid, directory)

        def measure(active):
            label = stage if active else removed
            results["traffic"][label] = traffic(cid, label)
            save()

        invoke.run(cid, directory, measure=measure)
        results["prompt_matches_hostname"][removed] = observe(cid, directory, rendered, True)
        save()
        verify(cid)
    results["complete"] = True
    save()
    if not all(
        passed(results["traffic"][stage], stage in {"before", "restored"})
        for stage in ("before", "removed", "restored", "removed-again")
    ):
        raise CampaignError("Transit results did not match the expected route changes")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
