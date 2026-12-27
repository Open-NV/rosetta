"""Run four fixed database-only probes in a disposable SONiC VS instance."""

import json
import os
import secrets
import subprocess
import sys
import tempfile


def cases():
    """Public synthetic inputs. Never use the serialized research placeholders."""
    result = {}
    for name, cipher, priority, flags in (
        ("base", "GCM-AES-128", "64", {}),
        ("sci", "GCM-AES-128", "64", {"enable_replay_protect": "true", "send_sci": "true"}),
        (
            "window",
            "GCM-AES-256",
            "32",
            {"enable_replay_protect": "true", "replay_window": "128", "send_sci": "false"},
        ),
        (
            "xpn",
            "GCM-AES-XPN-256",
            "128",
            {"rekey_period": "3600", "enable_replay_protect": "false", "send_sci": "true"},
        ),
    ):
        result[name] = {
            "MACSEC_PROFILE": {
                "LAB_PROFILE": {
                    "priority": priority,
                    "cipher_suite": cipher,
                    "policy": "security",
                    **flags,
                }
            },
            "PORT": {"Ethernet0": {"macsec": "LAB_PROFILE"}},
        }
    return result


def command(*args):
    result = subprocess.run(
        list(args),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=18,
        check=True,
    )
    return result.stdout


def compare_case(public, execute=command, directory="/dev/shm"):
    # Shape-only disposable fields for the pinned YANG lengths. These are
    # never passed to an MKA daemon or treated as usable protected keys.
    synthetic = json.loads(json.dumps(public))
    profile = synthetic["MACSEC_PROFILE"]["LAB_PROFILE"]
    profile["primary_cak"] = secrets.token_hex(
        33 if profile["cipher_suite"].endswith("128") else 65
    )
    profile["primary_ckn"] = secrets.token_hex(16)
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=directory) as file:
        json.dump(synthetic, file)
        file.flush()
        execute("sonic-cfggen", "-j", file.name, "--write-to-db")
    current = json.loads(execute("sonic-cfggen", "-d", "--print-data"))
    return all(current.get(table) == rows for table, rows in synthetic.items())


def run():
    if os.environ.get("ROSETTA_SONIC_DISPOSABLE") != "isolated-config-db":
        raise RuntimeError("Refusing direct host execution")
    redis = ("redis-cli", "-s", "/var/run/redis/redis.sock", "-n", "4")
    flags = []
    try:
        for case in cases().values():
            if (
                command(*redis, "FLUSHDB").strip() != b"OK"
                or command(*redis, "SET", "CONFIG_DB_INITIALIZED", "1").strip() != b"OK"
            ):
                raise RuntimeError("Database reset failed")
            flags.append("1" if compare_case(case) else "0")
    finally:
        if command(*redis, "FLUSHDB").strip() != b"OK":
            raise RuntimeError("Database cleanup failed")
    return "".join(flags)


if __name__ == "__main__":
    try:
        outcome = run()
    except Exception:
        print("Database probe incomplete.", file=sys.stderr)
        raise SystemExit(1) from None
    print(outcome)
