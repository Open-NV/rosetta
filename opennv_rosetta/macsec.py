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


XR_CLEAR_PROTOCOLS = ("lacp", "lldp", "pause-frames")


def parse_transport(platform, command):
    """Read only explicit IOS XE WAN and Nexus link settings."""
    if platform == "iosxe":
        if command == "macsec":
            return {"wan-enabled": True}
        if command == "macsec dot1q-in-clear 1":
            return {"dot1q-in-clear": 1}
        if m := re.fullmatch(r"eapol eth-type 0[xX]([0-9a-fA-F]{4})", command):
            return {"eapol-ethertype": int(m[1], 16)}
        if m := re.fullmatch(r"eapol destination-address (\S+)", command):
            return {"eapol-destination": m[1].lower()}
    elif platform == "nxos" and (
        m := re.fullmatch(
            r"eapol mac-address (\S+)(?: ethertype 0[xX]([0-9a-fA-F]{3,4}))?", command
        )
    ):
        return {
            "eapol-destination": m[1].lower(),
            **({"eapol-ethertype": int(m[2], 16)} if m[2] else {}),
        }
    return None


def check_transport(cfg, parents_with_clear_tag):
    """Keep switch and router syntax distinct and check inherited VLAN restrictions."""
    name = cfg["name"]
    parent, sep, unit = name.partition(".")
    if parent.casefold() in parents_with_clear_tag and (
        "native-vlan" in cfg or cfg.get("dot1q", {}).get("native")
    ):
        raise ConfigError("IOS XE MACsec clear tags cannot use a native VLAN")
    if not (settings := cfg.get("macsec-transport")):
        return
    dest = settings.get("eapol-destination")
    if dest == "0000.0000.0000":
        raise ConfigError("Invalid EAPoL destination")
    if settings["profile"] == "nxos":
        check_binding_interface("nxos", name)
        if not dest or dest in {"bridge-group-address", "lldp-multicast-address"}:
            raise ConfigError("Expected a Nexus EAPoL destination")
        return
    if not XE_NETWORK_PORT.fullmatch(parent) or (
        sep and not re.fullmatch(r"[1-9][0-9]{0,4}", unit)
    ):
        raise ConfigError("Expected an IOS XE Ethernet WAN port")
    if sep and settings.keys() & {"dot1q-in-clear", "eapol-ethertype"}:
        raise ConfigError("IOS XE WAN tag and EtherType settings require the parent port")
    if cfg.get("macsec", {}).get("network-link") and settings.get("wan-enabled"):
        raise ConfigError("Conflicting MACsec port modes")


def transport_lines(platform, settings):
    if platform != settings["profile"]:
        raise ConfigError("MACsec transport settings require their original platform")
    dest = settings.get("eapol-destination")
    ethertype = settings.get("eapol-ethertype")
    if platform == "nxos":
        suffix = f" ethertype 0x{ethertype:04x}" if ethertype is not None else ""
        return [f" eapol mac-address {dest}{suffix}"]
    result = []
    if "dot1q-in-clear" in settings:
        result.append(" macsec dot1q-in-clear 1")
    if ethertype is not None:
        result.append(f" eapol eth-type 0x{ethertype:04X}")
    if dest is not None:
        result.append(f" eapol destination-address {dest}")
    return result


def exposure_reviews(config):
    """Flag settings whose effect depends on peer agreement or physical port capabilities."""
    reviews = set()
    if config.get("include-sci") is False:
        reviews.add("nxos-macsec-sci-omission-and-peer-review-required")
    if "confidentiality-offset-bytes" in config:
        reviews.add("macsec-offset-platform-and-peer-review-required")
        if config["confidentiality-offset-bytes"]:
            reviews.add("macsec-unencrypted-prefix-review-required")
    if "xr-vlan-tags-in-clear" in config:
        reviews.add("iosxr-macsec-visible-vlan-tags-review-required")
    for protocol in XR_CLEAR_PROTOCOLS:
        if config.get(f"xr-allow-{protocol}-in-clear"):
            reviews.add(f"iosxr-macsec-{protocol}-in-clear-review-required")
    return reviews


def transport_reviews(transport):
    reviews = set()
    if not transport:
        return reviews
    if "eapol-ethertype" in transport or "eapol-destination" in transport:
        reviews.add("macsec-eapol-transport-and-peer-review-required")
    if transport["profile"] == "nxos":
        reviews.add("nxos-macsec-eapol-port-scope-and-asic-review-required")
    else:
        reviews.add("iosxe-wan-macsec-physical-link-review-required")
        if "dot1q-in-clear" in transport:
            reviews.add("iosxe-macsec-visible-vlan-tag-and-parent-review-required")
    return reviews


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


BINDING_FIELDS = {
    "iosxe": {
        "policy",
        "key-chain",
        "fallback-key-chain",
        "access-control",
        "replay-window",
        "network-link",
    },
    "iosxe_sdwan": {
        "enabled",
        "policy",
        "dot1q-in-clear",
        "eapol-ethertype",
        "eapol-destination",
        "key-chain",
        "fallback-key-chain",
        "access-control",
        "replay-window",
    },
    "eos": {"policy"},
    "nxos": {"policy", "key-chain"},
    "iosxr": {"policy", "key-chain", "fallback-key-chain"},
}


def lines(platform, binding):
    if platform in BINDING_FIELDS and (unsupported := binding.keys() - BINDING_FIELDS[platform]):
        raise ConfigError(
            f"MACsec binding fields unavailable on {platform}: {', '.join(sorted(unsupported))}"
        )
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
    policy = binding.get("policy")
    if not policy and platform != "iosxe":
        raise ConfigError("MACsec binding requires an explicit policy on this platform")
    primary = binding.get("key-chain")
    fallback = binding.get("fallback-key-chain")
    if platform == "eos":
        return [f" mac security profile {policy}"]
    if platform == "iosxe":
        result = [f" mka policy {policy}"] if policy else []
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
    if platform == "iosxr":
        if m := re.fullmatch(r"vlan-tags-in-clear ([12])", line):
            return "xr-vlan-tags-in-clear", int(m[1])
        for protocol in XR_CLEAR_PROTOCOLS:
            if line == f"allow {protocol}-in-clear":
                return f"xr-allow-{protocol}-in-clear", True
    if platform in WINDOW_LIMITS:
        if m := re.fullmatch(r"conf-offset CONF-OFFSET-(0|30|50)", line):
            return "confidentiality-offset-bytes", int(m[1])
        if m := re.fullmatch(r"security-policy (must-secure|should-secure)", line):
            return "security-policy", m[1]
        if m := re.fullmatch(r"window-size ([0-9]{1,9})", line):
            if int(m[1]) > WINDOW_LIMITS[platform]:
                raise ConfigError("MACsec replay window outside platform profile")
            return "replay-window", int(m[1])
        if m := re.fullmatch(r"cipher-suite (GCM-AES-(?:XPN-)?(?:128|256))", line):
            return "cipher-suite", m[1]
    if platform == "nxos":
        if line in {"include-sci", "no include-sci"}:
            return "include-sci", line == "include-sci"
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
        if line in ("key retirement immediate", "no key retirement immediate"):
            return "eos-key-retirement-immediate", line == "key retirement immediate"
        if line in ("sci", "no sci"):
            return "eos-include-sci", line == "sci"
        if line in ("traffic unprotected allow", "no traffic unprotected allow"):
            return "eos-allow-unprotected", line == "traffic unprotected allow"
    raise ConfigError("Unknown MACsec policy setting")


def eos_global_setting(line):
    """Scope these settings to mac security, never to a particular key or port."""
    if line in {"no license", "default license"}:
        return "license-reset", line.split()[0]
    if line == "fips restrictions":
        return "fips-restrictions", True
    if line == "l2-protocol ethernet-flow-control encrypt":
        return "ethernet-flow-control", "encrypt"
    base = "eapol mac destination"
    if line in ("no " + base, "default " + base):
        return "eapol", {"reset": line.split()[0]}
    if line == base + " rx physical only":
        return "eapol", {"receive-physical-only": True}
    if match := re.fullmatch(
        r"eapol mac destination (tx )?((?:[a-fA-F0-9]{4}\.){2}[a-fA-F0-9]{4}|"
        r"(?:[a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2})( rx physical only)?",
        line,
    ):
        compact = re.sub("[.:]", "", match[2]).lower()
        if compact in {"000000000000", "ffffffffffff"} or (match[3] and not match[1]):
            raise ConfigError("Invalid EOS EAPoL destination or scope")
        data = {"destination": ":".join(re.findall("..", compact))}
        if match[1]:
            data["tx-keyword"] = True
        if match[3]:
            data["receive-physical-only"] = True
        return "eapol", data
    raise ConfigError("Unsupported EOS MAC security setting")


def eos_global_reviews(settings):
    issues = {"eos-macsec-switch-wide-settings-review-required"}
    if "license-reset" in settings:
        issues.add("eos-macsec-license-removal-review-required")
    if "fips-restrictions" in settings:
        issues.add("eos-macsec-fips-implementation-review-required")
    if "ethernet-flow-control" in settings:
        issues.add("eos-macsec-flow-control-frame-protection-unverified")
    if eapol := settings.get("eapol"):
        issues.add("eos-eapol-provider-path-and-peer-review-required")
        if eapol.get("tx-keyword") or eapol.get("receive-physical-only"):
            issues.add("eos-eapol-ceos-4-35-8m-syntax-rejected")
        if eapol.get("reset"):
            issues.add("eos-eapol-removal-readback-required")
    return issues


def eos_global_lines(settings):
    if "license-reset" in settings:
        if settings["license-reset"] not in ("no", "default"):
            raise ConfigError("Invalid EOS MACsec license removal form")
        yield settings["license-reset"] + " license"
    if settings.get("fips-restrictions"):
        yield "fips restrictions"
    if "ethernet-flow-control" in settings:
        yield "l2-protocol ethernet-flow-control encrypt"
    if eapol := settings.get("eapol"):
        cmd = "eapol mac destination"
        if "reset" in eapol:
            cmd = eapol["reset"] + " " + cmd
        if address := eapol.get("destination"):
            if eapol.get("tx-keyword"):
                cmd += " tx"
                address = ".".join(re.findall("....", address.replace(":", "")))
            cmd += " " + address
        if eapol.get("receive-physical-only"):
            cmd += " rx physical only"
        yield cmd


def validate_eos_global(settings):
    rebuilt = dict(eos_global_setting(line) for line in eos_global_lines(settings))
    if not rebuilt or rebuilt != settings:
        raise ConfigError("Invalid EOS MAC security settings")


def policy_lines(platform, policies, eos_global=None):
    if not policies and not eos_global:
        return []
    if platform not in HEADERS:
        raise ConfigError("Target has no MACsec policy renderer")
    result = ["mac security"] if platform == "eos" else []
    indent = " " if platform == "eos" else ""
    if eos_global:
        if platform != "eos":
            raise ConfigError("Switch-wide MAC security settings require EOS")
        result.extend(" " + line for line in eos_global_lines(eos_global))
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
        if "confidentiality-offset-bytes" in cfg:
            if platform not in {"nxos", "iosxr"}:
                raise ConfigError("Target has no numeric MACsec confidentiality offset")
            commands.append(f"conf-offset CONF-OFFSET-{cfg['confidentiality-offset-bytes']}")
        if "xr-vlan-tags-in-clear" in cfg or any(
            f"xr-allow-{p}-in-clear" in cfg for p in XR_CLEAR_PROTOCOLS
        ):
            if platform != "iosxr":
                raise ConfigError("IOS XR MACsec exceptions require IOS XR")
            if "xr-vlan-tags-in-clear" in cfg:
                commands.append(f"vlan-tags-in-clear {cfg['xr-vlan-tags-in-clear']}")
            for protocol in XR_CLEAR_PROTOCOLS:
                if cfg.get(f"xr-allow-{protocol}-in-clear"):
                    commands.append(f"allow {protocol}-in-clear")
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
        for field, command in (
            ("eos-allow-unprotected", "traffic unprotected allow"),
            ("eos-key-retirement-immediate", "key retirement immediate"),
            ("eos-include-sci", "sci"),
        ):
            if field in cfg:
                if platform != "eos":
                    raise ConfigError("EOS MACsec profile setting unavailable on target")
                commands.append(command if cfg[field] else "no " + command)
        if "include-sci" in cfg:
            if platform != "nxos":
                raise ConfigError("Unsupported explicit SCI setting")
            commands.append("include-sci" if cfg["include-sci"] else "no include-sci")
        result.extend(indent + " " + command for command in commands)
        result.append(indent + "!")
    if platform == "eos":
        result.append("!")
    return result
