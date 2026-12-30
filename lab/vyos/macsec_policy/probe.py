"""Read back a fixed VyOS policy without writing credentials to the serial console."""

import secrets
import shlex

if __package__:
    from lab.vyos.macsec import probe as base_probe
    from lab.vyos.macsec_recovery import probe as recovery
else:
    import base_probe
    import recovery


PREFIX = "set interfaces macsec macsec0 "
BASE = (
    "source-interface eth0",
    "address 192.0.2.1/30",
    "security cipher gcm-aes-128",
    "security encrypt",
    "security mka priority 10",
)
EXTRA = (
    "address 2001:db8:20::1/64",
    "description LAB-WAN",
    "mtu 1400",
    "security replay-window 64",
)
EDIT = "security mka priority 20"
FIELDS = tuple(PREFIX + field for field in BASE + (EDIT,) + EXTRA)
STAGES = {
    "initial": (0, 1, 2, 3, 4),
    "priority": (0, 1, 2, 3, 5),
    "extended": (0, 1, 2, 3, 5, 6, 7, 8, 9),
    "restored": (0, 1, 2, 3, 4),
}
CHANGES = {
    "priority": (PREFIX + EDIT,),
    "extended": tuple(PREFIX + field for field in EXTRA),
    "restored": (
        PREFIX + BASE[-1],
        "delete interfaces macsec macsec0 address 2001:db8:20::1/64",
        "delete interfaces macsec macsec0 description",
        "delete interfaces macsec macsec0 mtu",
        "delete interfaces macsec macsec0 security replay-window",
    ),
}
INIT = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
LAUNCH = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]


def select(lines):
    """Keep only indexes and single-quote positions of exact public commands."""
    known = {tuple(field.split()): i for i, field in enumerate(FIELDS)}
    selected = {}
    for line in lines:
        if not line.startswith("set interfaces macsec "):
            continue
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise ValueError("syntax") from None
        if words[:4] != ("set", "interfaces", "macsec", "macsec0"):
            raise ValueError("scope")
        if words[4:7] in (("security", "mka", "cak"), ("security", "mka", "ckn")):
            continue
        index = known.get(words)
        if index is None or index in selected or len(words) != len(line.split()):
            raise ValueError("selection")
        mask = 0
        for i, (word, raw) in enumerate(zip(words, line.split(), strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << i
            elif raw != word:
                raise ValueError("quoting")
        selected[index] = mask
    return selected


def vbash(runtime, lines):
    script = ("\n".join(INIT + lines) + "\n").encode("ascii")
    return base_probe._run(runtime, LAUNCH, "config", input_data=script, timeout=100)


def change(runtime, stage):
    lines = ["configure || exit 20", *(line + " || exit 21" for line in CHANGES[stage])]
    lines.extend(["commit || exit 22", "printf '\\nCOMMIT_COMPLETE\\n'", "exit"])
    if "COMMIT_COMPLETE" not in vbash(runtime, lines).splitlines():
        raise ValueError("commit")


def read(runtime):
    # Collect output inside the guest only. The caller cannot return native text.
    output = vbash(runtime, ["run show configuration commands"])
    if not any(line.startswith("set system ") for line in output.splitlines()):
        raise ValueError("empty")
    return select(output.splitlines())


def main():
    print("\nROSETTA_STARTED", flush=True)
    step = "preflight"
    try:
        runtime = base_probe.GuestRuntime()
        recovery._verify_preflight(runtime)
        step = "baseline"
        if read(runtime):
            raise ValueError("existing")
        print("MAC_POLICY baseline", flush=True)
        for stage, expected in STAGES.items():
            step = "commit"
            if stage == "initial":
                base_probe._config_vyos(runtime, secrets.token_hex(16), secrets.token_hex(32))
            else:
                change(runtime, stage)
            print("MAC_POLICY commit " + stage, flush=True)
            step = "read"
            observed = read(runtime)
            if observed:
                payload = ",".join(f"{i}:{mask}" for i, mask in observed.items())
                print(f"MAC_POLICY read {stage} {payload}", flush=True)
            if set(observed) != set(expected):
                raise ValueError("mismatch")
        print("MAC_POLICY complete", flush=True)
        return 0
    except Exception:
        print("MAC_POLICY fail " + step, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
