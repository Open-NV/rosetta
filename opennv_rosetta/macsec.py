"""MACsec policy references only. Inline CAKs, CKNs and SAKs never enter this model."""

import re

from .model import ConfigError


def parse_binding(platform, command):
    if platform == "iosxe":
        for literal, name in (
            ("mka policy", "policy"),
            ("mka pre-shared-key key-chain", "key-chain"),
        ):
            if match := re.fullmatch(literal + r" (\S+)", command):
                return {name: match[1]}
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
    policy = binding["policy"]
    primary = binding.get("key-chain")
    fallback = binding.get("fallback-key-chain")
    if platform == "eos":
        return [f" mac security profile {policy}"]
    if platform == "iosxe":
        result = [f" mka policy {policy}"]
        if primary:
            result.append(f" mka pre-shared-key key-chain {primary}")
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
