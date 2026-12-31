"""MACsec policy settings and interface references. Inline CAKs, CKNs and SAKs never enter this model."""

import re

from .model import ConfigError

MANAGED_FLAGS = {
    "delay-protection",
    "confidentiality-offset",
    "include-icv-indicator",
    "use-updated-eth-header",
}


XE_NETWORK_PORT = re.compile(
    r"(?i)(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}",
    re.ASCII,
)


def check_xe_fallback(name, binding):
    if "fallback-key-chain" in binding and not XE_NETWORK_PORT.fullmatch(name):
        raise ConfigError("IOS XE fallback requires a physical Ethernet network port")


MANAGED_PORT = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)"
    r"(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){0,3}"
)


MANAGED_DESTINATIONS = {"bridge-group-address", "broadcast-address", "lldp-multicast-address"}


def check_managed_binding(name, binding):
    check_binding_interface("iosxe_sdwan", name)
    if "." in name and set(binding) - {"replay-window", "eapol-destination"}:
        raise ConfigError("Unsupported managed XE subinterface MACsec field")
    if "eapol-destination" in binding:
        target = binding["eapol-destination"]
        if target not in MANAGED_DESTINATIONS and (
            not re.fullmatch(r"[0-9a-f]{4}(?:\.[0-9a-f]{4}){2}", target)
            or target == "0000.0000.0000"
        ):
            raise ConfigError("Invalid managed XE EAPoL destination")
    if "eapol-ethertype" in binding and not 1536 <= binding["eapol-ethertype"] <= 65535:
        raise ConfigError("Invalid Ethernet II protocol type")


def check_binding_interface(platform, name):
    """Keep Nexus and managed XE MACsec bindings on physical Ethernet ports."""
    if platform == "iosxe_sdwan":
        parent, separator, unit = name.partition(".")
        if not MANAGED_PORT.fullmatch(parent) or (
            separator and not re.fullmatch(r"[1-9][0-9]{0,4}", unit)
        ):
            raise ConfigError("Expected managed XE Ethernet MACsec port")
    if platform == "nxos" and not re.fullmatch(
        r"(?:eth|ethernet)[1-9][0-9]{0,3}/[1-9][0-9]{0,3}(?:/[1-9][0-9]{0,3})?",
        name,
        re.ASCII | re.IGNORECASE,
    ):
        raise ConfigError("NX-OS MACsec requires a physical Ethernet member or parent port")


def parse_binding(platform, command):
    if platform == "iosxe_sdwan":
        if m := re.fullmatch(r"eapol eth-type 0[xX]([0-9a-fA-F]{4})", command):
            return {"eapol-ethertype": int(m[1], 16)}
        if m := re.fullmatch(r"eapol destination-address (\S+)", command):
            return {"eapol-destination": m[1].lower()}
        if command == "macsec":
            return {"enabled": True}
        if command == "macsec dot1q-in-clear 1":
            return {"dot1q-in-clear": 1}
        if m := re.fullmatch(r"mka policy (\S+)", command):
            return {"policy": m[1]}
        if m := re.fullmatch(
            r"mka pre-shared-key key-chain (\S+)(?: fallback-key-chain (\S+))?", command
        ):
            return {"key-chain": m[1], **({"fallback-key-chain": m[2]} if m[2] else {})}
        if m := re.fullmatch(r"macsec access-control (must-secure|should-secure)", command):
            return {"access-control": m[1]}
    if platform in {"iosxe", "iosxe_sdwan"} and (
        m := re.fullmatch(r"macsec replay-protection window-size ([0-9]{1,10})", command)
    ):
        return {"replay-window": int(m[1])}
    if platform == "iosxe":
        if m := re.fullmatch(r"mka policy (\S+)", command):
            return {"policy": m[1]}
        if m := re.fullmatch(
            r"mka pre-shared-key key-chain (\S+)(?: fallback key-chain (\S+))?", command
        ):
            return {"key-chain": m[1], **({"fallback-key-chain": m[2]} if m[2] else {})}
        if m := re.fullmatch(r"macsec access-control (must-secure|should-secure)", command):
            return {"access-control": m[1]}
        if command == "macsec network-link":
            return {"network-link": True}
    if platform == "nxos" and (
        match := re.fullmatch(r"macsec keychain (\S+) policy (\S+)", command)
    ):
        return {"key-chain": match[1], "policy": match[2]}
    if platform == "iosxr" and (
        match := re.fullmatch(
            r"macsec psk-keychain (\S+)(?: fallback-key-chain (\S+))? policy (\S+)", command
        )
    ):
        binding = {"key-chain": match[1], "policy": match[3]}
        if match[2]:
            binding["fallback-key-chain"] = match[2]
        return binding
    if platform == "eos" and (match := re.fullmatch(r"mac security profile (\S+)", command)):
        return {"policy": match[1]}
    return None


def lines(platform, binding):
    if platform == "iosxe_sdwan":
        result = []
        if binding.get("enabled"):
            result.append(" macsec")
        if "policy" in binding:
            result.append(" mka policy " + binding["policy"])
        if "dot1q-in-clear" in binding:
            result.append(" macsec dot1q-in-clear 1")
        if "eapol-ethertype" in binding:
            result.append(f" eapol eth-type 0x{binding['eapol-ethertype']:04X}")
        if "eapol-destination" in binding:
            result.append(" eapol destination-address " + binding["eapol-destination"])
        if primary := binding.get("key-chain"):
            fallback = (
                " fallback-key-chain " + binding["fallback-key-chain"]
                if "fallback-key-chain" in binding
                else ""
            )
            result.append(f" mka pre-shared-key key-chain {primary}{fallback}")
        if "access-control" in binding:
            result.append(" macsec access-control " + binding["access-control"])
        if "replay-window" in binding:
            result.append(f" macsec replay-protection window-size {binding['replay-window']}")
        return result
    policy = binding["policy"]
    primary = binding.get("key-chain")
    fallback = binding.get("fallback-key-chain")
    if platform == "eos":
        return [f" mac security profile {policy}"]
    if platform == "iosxe":
        result = [f" mka policy {policy}"]
        if primary:
            extra = f" fallback key-chain {fallback}" if fallback else ""
            result.append(f" mka pre-shared-key key-chain {primary}{extra}")
        if "access-control" in binding:
            result.append(" macsec access-control " + binding["access-control"])
        if "replay-window" in binding:
            result.append(f" macsec replay-protection window-size {binding['replay-window']}")
        if binding.get("network-link"):
            result.append(" macsec network-link")
        return result
    if not primary:
        raise ConfigError("MACsec binding requires a named key chain on this platform")
    if platform == "nxos":
        return [f" macsec keychain {primary} policy {policy}"]
    if platform == "iosxr":
        extra = f" fallback-key-chain {fallback}" if fallback else ""
        return [f" macsec psk-keychain {primary}{extra} policy {policy}"]
    raise ConfigError("No MACsec binding renderer for this platform")


HEADERS = {
    "iosxe": "mka policy",
    "iosxe_sdwan": "mka policy",
    "iosxr": "macsec-policy",
    "nxos": "macsec policy",
    "eos": "profile",
}
PRIORITY = {
    "iosxe": "key-server priority",
    "iosxe_sdwan": "key-server priority",
    "iosxr": "key-server-priority",
    "nxos": "key-server-priority",
    "eos": "mka key-server priority",
}
EOS_CIPHER = {"aes128-gcm-xpn": "GCM-AES-XPN-128", "aes256-gcm-xpn": "GCM-AES-XPN-256"}
WINDOW_LIMITS = {"nxos": 596000000, "iosxr": 1024}


def policy_header(platform, line):
    if platform in HEADERS and (m := re.fullmatch(HEADERS[platform] + r" (\S+)", line)):
        return m[1]
    return None


def policy_setting(platform, line):
    """One policy property. Key material and implicit device defaults are excluded."""
    if m := re.fullmatch(PRIORITY[platform] + r" ([0-9]{1,3})", line):
        return "key-server-priority", int(m[1])
    if platform in WINDOW_LIMITS:
        if m := re.fullmatch(r"security-policy (must-secure|should-secure)", line):
            return "security-policy", m[1]
        if m := re.fullmatch(r"window-size ([0-9]{1,9})", line):
            if int(m[1]) > WINDOW_LIMITS[platform]:
                raise ConfigError("MACsec replay window outside platform profile")
            return "replay-window", int(m[1])
        if m := re.fullmatch(r"cipher-suite (GCM-AES-(?:XPN-)?(?:128|256))", line):
            return "cipher-suite", m[1]
    if platform == "nxos":
        if line == "include-sci":
            return "include-sci", True
        if m := re.fullmatch(r"cipher-suite enforce-peer (\S+(?: \S+){0,3})", line):
            return "allowed-peer-cipher", m[1].split()
    if platform == "iosxe_sdwan":
        if m := re.fullmatch(r"sak-rekey interval ([0-9]{1,5})", line):
            return "sak-rekey-interval", int(m[1])
        if line.removeprefix("no ") in MANAGED_FLAGS:
            return line.removeprefix("no "), not line.startswith("no ")
    if platform in {"iosxe", "iosxe_sdwan"} and (
        m := re.fullmatch(r"macsec-cipher-suite (gcm-aes-(?:xpn-)?(?:128|256))", line)
    ):
        return "cipher-suite", m[1].upper()
    if platform == "eos":
        if (m := re.fullmatch(r"cipher (\S+)", line)) and m[1] in EOS_CIPHER:
            return "cipher-suite", EOS_CIPHER[m[1]]
        if m := re.fullmatch(r"mka session rekey-period ([0-9]{1,6})", line):
            return "eos-mka-rekey-period", int(m[1])
        if m := re.fullmatch(r"replay protection window ([0-9]{1,10})", line):
            return "replay-window", int(m[1])
        if line == "replay protection disabled":
            return "eos-replay-disabled", True
    raise ConfigError("Unknown MACsec policy setting")


def policy_lines(platform, policies):
    if not policies:
        return []
    if platform not in HEADERS:
        raise ConfigError("Target has no MACsec policy renderer")
    result = ["mac security"] if platform == "eos" else []
    indent = " " if platform == "eos" else ""
    for row in policies:
        cfg = row["config"]
        result.append(f"{indent}{HEADERS[platform]} {row['name']}")
        commands = []
        if cipher := cfg.get("cipher-suite"):
            if platform == "eos":
                reverse = {v: k for k, v in EOS_CIPHER.items()}
                if cipher not in reverse:
                    raise ConfigError("Unsupported EOS cipher")
                commands.append("cipher " + reverse[cipher])
            elif platform in {"iosxe", "iosxe_sdwan"}:
                commands.append("macsec-cipher-suite " + cipher.lower())
            else:
                commands.append("cipher-suite " + cipher)
        if (MANAGED_FLAGS | {"sak-rekey-interval"}) & cfg.keys():
            if platform != "iosxe_sdwan":
                raise ConfigError("Managed MACsec policy requires the managed target")
            for flag in sorted(MANAGED_FLAGS & cfg.keys()):
                commands.append(("" if cfg[flag] else "no ") + flag)
            if "sak-rekey-interval" in cfg:
                commands.append(f"sak-rekey interval {cfg['sak-rekey-interval']}")
        if allowed := cfg.get("allowed-peer-cipher"):
            if platform != "nxos":
                raise ConfigError("Target cannot enforce the peer cipher list")
            commands.append("cipher-suite enforce-peer " + " ".join(allowed))
        if "key-server-priority" in cfg:
            commands.append(f"{PRIORITY[platform]} {cfg['key-server-priority']}")
        if "eos-mka-rekey-period" in cfg or "eos-replay-disabled" in cfg:
            if platform != "eos":
                raise ConfigError("EOS MACsec profile settings require EOS")
            if "eos-mka-rekey-period" in cfg:
                commands.append(f"mka session rekey-period {cfg['eos-mka-rekey-period']}")
            if cfg.get("eos-replay-disabled"):
                commands.append("replay protection disabled")
        if "security-policy" in cfg:
            if platform not in WINDOW_LIMITS:
                raise ConfigError("Security policy unavailable at policy scope")
            commands.append("security-policy " + cfg["security-policy"])
        if "replay-window" in cfg:
            if platform == "eos":
                commands.append(f"replay protection window {cfg['replay-window']}")
            elif platform in WINDOW_LIMITS and cfg["replay-window"] <= WINDOW_LIMITS[platform]:
                commands.append(f"window-size {cfg['replay-window']}")
            else:
                raise ConfigError("MACsec policy replay window unavailable on target")
        if "include-sci" in cfg:
            if platform != "nxos" or not cfg["include-sci"]:
                raise ConfigError("Unsupported explicit SCI setting")
            commands.append("include-sci")
        result.extend(indent + " " + command for command in commands)
        result.append(indent + "!")
    if platform == "eos":
        result.append("!")
    return result
