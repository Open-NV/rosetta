"""Fixed VyOS VPN trials in a disposable guest. Only public command indexes leave it."""

import base64
import datetime as dt
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

WG = "set interfaces wireguard wg23 "
OV = "set interfaces openvpn vtun20 "
POOL = "set vpn ipsec remote-access pool "
INTERFACE = ("address 198.51.100.23/32", "disable")
PEER = ("port 51823", "peer LAB allowed-ips 192.0.2.0/25", "peer LAB allowed-ips 2001:db8:23::/64")
SERVER = (
    "mode server",
    "protocol udp",
    "local-port 1194",
    "server subnet 10.23.0.0/24",
    "server topology subnet",
    "tls certificate lab-server-cert",
    "tls ca-certificate lab-ca",
)
PUSH = ("server push-route 10.24.0.0/16", "server max-connections 8")
GROUPS = {
    "wg": (WG, INTERFACE),
    "peer": (WG, INTERFACE + PEER),
    "open": (OV, SERVER),
    "role": (OV, SERVER + ("tls role passive",)),
    "push": (OV, SERVER + PUSH),
    "prefix4": (POOL, ("CLIENT-4 prefix 198.51.100.0/25", "CLIENT-4 name-server 192.0.2.53")),
    "prefix6": (POOL, ("CLIENT-6 prefix 2001:db8:100::/64", "CLIENT-6 name-server 2001:db8::53")),
    "range4": (POOL, ("RANGE-4 range start 203.0.113.10", "RANGE-4 range stop 203.0.113.40")),
    "range6": (
        POOL,
        ("RANGE-6 range start 2001:db8:200::10", "RANGE-6 range stop 2001:db8:200::40"),
    ),
}
ROLE_PLAN = ("open", "role", "withauth", "restored")
SELECTIONS = {
    **GROUPS,
    "withauth": (OV, SERVER + ("tls role passive", "tls auth-key lab-control")),
    "restored": (OV, SERVER),
}
DEPENDS = {"peer": "wg", "role": "open", "push": "open", "withauth": "open", "restored": "withauth"}
LAUNCH = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
INIT = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]


def public(stage):
    prefix, options = SELECTIONS[stage]
    return [prefix + option for option in options]


def select(stage, lines):
    expected = {tuple(line.split()): i for i, line in enumerate(public(stage))}
    prefix = SELECTIONS[stage][0]
    scope = tuple(prefix.split())
    if prefix == POOL:
        scope += (SELECTIONS[stage][1][0].split()[0],)
    result = {}
    for line in lines:
        if not line.startswith(("set interfaces wireguard ", "set interfaces openvpn ", POOL)):
            continue
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise ValueError("malformed") from None
        if words[: len(scope)] != scope:
            continue
        if prefix == WG and (
            words[4:5] == ("private-key",) or words[4:7] == ("peer", "LAB", "public-key")
        ):
            continue
        i = expected.get(words)
        if i is None or i in result or len(line.split()) != len(words):
            raise ValueError("unexpected")
        mask = 0
        for pos, (raw, token) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + token + "'":
                mask |= 1 << pos
            elif raw != token:
                raise ValueError("quoting")
        result[i] = mask
    return result


def run(args, data=None):
    result = subprocess.run(
        args,
        input=data,
        stdin=subprocess.DEVNULL if data is None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if args == LAUNCH else subprocess.DEVNULL,
        timeout=100,
        check=False,
    )
    if result.returncode:
        raise ValueError("command")
    return result.stdout


def shell(lines):
    return run(LAUNCH, ("\n".join(INIT + lines) + "\n").encode("ascii")).decode("utf-8")


def isolation():
    if (
        os.geteuid() != 0
        or Path(__file__).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            line.split()[1:3] == ["/run", "tmpfs"]
            for line in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise ValueError("isolation")
    links = {
        row["ifname"]: row.get("address") for row in json.loads(run(["ip", "-j", "link", "show"]))
    }
    if links.get("eth0") != "52:54:00:12:34:56" or links.get("eth1") != "52:54:00:12:34:57":
        raise ValueError("interfaces")
    for family in ("-4", "-6"):
        for route in json.loads(run(["ip", family, "-j", "route", "show", "default"])):
            if route.get("type") not in {"unreachable", "prohibit", "blackhole", "throw"}:
                raise ValueError("route")


def credentials():
    # Use the same EC curve and PKCS8 encoding as the VyOS OpenVPN CLI tests.
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    now = dt.datetime.now(dt.timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    key = ec.generate_private_key(ec.SECP256R1())
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Rosetta disposable CA")])
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "vpn.example.invalid")])

    def cert(name, public_key, is_ca):
        builder = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(issuer)
            .public_key(public_key)
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(hours=1))
            .not_valid_after(now + dt.timedelta(days=2))
            .add_extension(x509.BasicConstraints(ca=is_ca, path_length=None), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), critical=False)
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
                critical=False,
            )
        )
        if not is_ca:
            builder = builder.add_extension(
                x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
            )
        return builder.sign(ca_key, hashes.SHA256()).public_bytes(serialization.Encoding.DER)

    def body(data):
        return base64.b64encode(data).decode("ascii")

    data = key.private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    return [
        "set pki ca lab-ca certificate " + body(cert(issuer, ca_key.public_key(), True)),
        "set pki certificate lab-server-cert certificate "
        + body(cert(subject, key.public_key(), False)),
        "set pki certificate lab-server-cert private key " + body(data),
    ]


def setup(stage):
    if stage == "open":
        return credentials()
    if stage == "withauth":
        encoded = run(["openvpn", "--genkey", "secret", "/dev/stdout"]).decode("ascii")
        key = "".join(line for line in encoded.splitlines() if line and line[0] not in "#-")
        if len(key) != 512 or len(bytes.fromhex(key)) != 256:
            raise ValueError("key")
        return [
            "set pki openvpn shared-secret lab-control key " + key,
            "set pki openvpn shared-secret lab-control version 1",
        ]
    if stage == "restored":
        return [
            "delete interfaces openvpn vtun20 tls role",
            "delete interfaces openvpn vtun20 tls auth-key",
            "delete pki openvpn shared-secret lab-control",
        ]
    if stage in {"wg", "peer"}:
        data = run(["wg", "genkey"])
        command = "private-key "
        if stage == "peer":
            data = run(["wg", "pubkey"], data)
            command = "peer LAB public-key "
        value = data.strip()
        if len(base64.b64decode(value, validate=True)) != 32:
            raise ValueError("key")
        return [WG + command + value.decode("ascii")]
    return []


def snapshot():
    lines = shell(["run show configuration commands"]).splitlines()
    if not any(line.startswith("set system ") for line in lines):
        raise ValueError("empty")
    return lines


def exercise(stage, *, remove_role=False, compare_role=False):
    step = "setup"
    try:
        commands = setup(stage)
        if remove_role:
            commands.append("delete interfaces openvpn vtun20 tls role")
        previous = DEPENDS.get(stage)
        commands += public(stage)[len(public(previous)) if previous else 0 :]
        step = "configure"
        lines = ["configure || exit 20"]
        lines.extend(line + " || { discard; exit 21; }" for line in commands)
        lines.extend(
            [
                "printf '\\nSET_OK\\n'",
                "commit || { discard; printf '\\nCOMMIT_FAILED\\n'; exit 0; }",
                "printf '\\nCOMMIT_OK\\n'",
                "exit",
            ]
        )
        status = shell(lines).splitlines()
        if "SET_OK" not in status:
            return step
        rejected = stage == "role" and any(
            'Cannot specify "tls role" in client-server mode' in line for line in status
        )
        failed = "COMMIT_OK" not in status or "COMMIT_FAILED" in status
        if not compare_role and (failed or rejected):
            return "role-rejected" if rejected else "commit"
        step = "read"
        observed = select(stage, snapshot())
        outcome = "match"
        if compare_role and set(observed) == set(range(len(SERVER))):
            outcome = "denied" if rejected else "unchanged"
        elif failed or rejected:
            return "commit"
        elif len(observed) != len(public(stage)):
            return "missing"
        return outcome + " " + ",".join(f"{i}:{mask}" for i, mask in observed.items())
    except Exception:
        return step


def main(*, role_only=False):
    print("\nROSETTA_STARTED", flush=True)
    try:
        isolation()
        initial = snapshot()
        if any(
            line.startswith(
                ("set interfaces wireguard ", "set interfaces openvpn ", POOL, "set pki ")
            )
            for line in initial
        ):
            raise ValueError("baseline")
        del initial
    except Exception:
        print("VPN_RESULT baseline-failed", flush=True)
        return 1
    print("VPN_RESULT baseline", flush=True)
    matched = set()
    for stage in ROLE_PLAN if role_only else GROUPS:
        if stage in DEPENDS and DEPENDS[stage] not in matched:
            outcome = "skipped"
        else:
            outcome = exercise(
                stage,
                remove_role=stage == "push" and "role" in matched,
                compare_role=role_only and stage == "role",
            )
        if outcome.startswith("match "):
            matched.add(stage)
        print(f"VPN_RESULT {stage} {outcome}", flush=True)
    print("VPN_RESULT complete", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(role_only=sys.argv[1:] == ["vpn-role"]))
