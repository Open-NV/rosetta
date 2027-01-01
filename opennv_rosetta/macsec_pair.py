"""Offline comparison of two explicitly configured MACsec link endpoints."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .macsec import (
    MANAGED_PORT,
    XE_NETWORK_PORT,
    XR_CLEAR_PROTOCOLS,
    eos_global_reviews,
    exposure_reviews,
    transport_reviews,
)
from .model import ROOT, ConfigError
from .parsers import parse
from .render import translate

SUPPORTED_PROFILES = {"iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos", "sonic"}


@dataclass(frozen=True)
class MacsecPairResult:
    """Value-free pair comparison output."""

    passed_pair_checks: bool
    issues: tuple[str, ...]
    reviews: tuple[str, ...]


@dataclass(frozen=True)
class _Endpoint:
    profile: str
    policies: tuple[dict, ...]
    bindings: tuple[dict, ...]


def _endpoint(profile: str, text: str) -> _Endpoint:
    candidate = parse(profile, text)
    rendered = translate(profile, candidate)
    if parse(profile, rendered) != candidate:
        raise ConfigError("MACsec candidate changed during profile round trip")
    device = candidate[ROOT]
    if profile == "vyos":
        configs = {
            row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
        }
        # Keep the logical interface and its Ethernet parent separate. The
        # parent may be absent in a fragment or administratively disabled.
        attached = []
        for cfg in configs.values():
            if settings := cfg.get("vyos-macsec"):
                parent = settings["source-interface"]
                attached.append(
                    {
                        "interface": parent,
                        "config": configs.get(parent, {}),
                        "logical": cfg,
                        "macsec": settings,
                    }
                )
        return _Endpoint(profile, (), tuple(attached))
    policies = tuple(device.get("macsec", {}).get("policy", []))
    if profile == "sonic":
        policies = tuple(
            {"name": p["name"], "config": p} for p in device.get("sonic-macsec-profile", [])
        )
    key = "managed-macsec" if profile == "iosxe_sdwan" else "macsec"
    bindings = tuple(
        {
            "interface": row["name"],
            "config": row["config"],
            "macsec": {**row["config"].get(key, {}), **row["config"].get("macsec-transport", {})},
        }
        for row in device.get("interfaces", {}).get("interface", [])
        if key in row["config"] or row["config"].get("macsec-transport", {}).get("wan-enabled")
    )
    if profile == "eos":
        ports = {r["name"]: r["config"] for r in device.get("interfaces", {}).get("interface", [])}
        for binding in bindings:
            # The switch-wide EAPoL destination applies to each EOS binding.
            settings = device.get("macsec", {}).get("eos-global", {})
            if settings:
                binding["eos-global"] = settings
                if address := settings.get("eapol", {}).get("destination"):
                    binding["macsec"]["eapol-destination"] = address
            parent, sep, unit = binding["interface"].partition(".")
            if sep and re.fullmatch(r"[1-9][0-9]*", unit):
                binding["parent"] = ports.get(parent, {})
                binding["interface"] = parent
    return _Endpoint(profile, policies, bindings)


def _policy_for(endpoint: _Endpoint, binding: dict) -> dict | None:
    if endpoint.profile == "vyos":
        settings = binding["macsec"]
        public = {}
        if "cipher" in settings:
            public["cipher-suite"] = settings["cipher"].upper()
        if "mka-priority" in settings:
            public["key-server-priority"] = settings["mka-priority"]
        return public
    name = binding["macsec"].get("policy")
    local = next((row["config"] for row in endpoint.policies if row["name"] == name), None)
    if endpoint.profile == "sonic" and local is not None and "priority" in local:
        return {**local, "key-server-priority": local["priority"]}
    return local


def _failure_policy(endpoint: _Endpoint, policy: dict) -> str | None:
    if endpoint.profile in {"nxos", "iosxr"}:
        return policy.get("security-policy")
    # IOS XE expresses the explicit access-control setting at interface scope.
    return endpoint.bindings[0]["macsec"].get("access-control") if endpoint.bindings else None


def _replay_window(endpoint: _Endpoint, policy: dict, binding: dict) -> int | None:
    if "replay-window" in policy:
        return policy["replay-window"]
    return binding["macsec"].get("replay-window")


def _is_physical_attachment(profile: str, name: str) -> bool:
    if profile == "iosxe":
        return bool(XE_NETWORK_PORT.fullmatch(name))
    if profile == "iosxe_sdwan":
        return bool(MANAGED_PORT.fullmatch(name))
    patterns = {
        "sonic": r"Ethernet[0-9]+",
        "vyos": r"(?:eth|lan)(?:0|[1-9][0-9]*)",
        "eos": r"(?i)(?:Ethernet|Et)[1-9][0-9]*(?:/[0-9]+){0,2}",
        "nxos": r"(?i)(?:Ethernet|Eth)[0-9]+(?:/[0-9]+){1,2}",
        "iosxr": r"(?i)(?:GigabitEthernet|TenGigE|TwentyFiveGigE|FortyGigE|HundredGigE|FourHundredGigE)[0-9]+(?:/[0-9]+){0,3}",
    }
    return bool(re.fullmatch(patterns[profile], name, re.ASCII))


def check_macsec_pair(
    left_profile: str,
    left_text: str,
    right_profile: str,
    right_text: str,
) -> MacsecPairResult:
    """Compare explicit MACsec metadata for Ethernet endpoints, including EOS VLANs.

    Policy/key-chain names are local identifiers and are never compared across
    devices. No key material is modeled or read. Missing cipher or priority evidence blocks a pass.
    Other omitted controls remain explicit reviews.
    """
    issues: set[str] = set()
    reviews: set[str] = {"key-material-and-keychain-provisioning-review-required"}
    endpoints = []
    for side, profile, text in (
        ("left", left_profile, left_text),
        ("right", right_profile, right_text),
    ):
        if (
            not isinstance(profile, str)
            or profile not in SUPPORTED_PROFILES
            or not isinstance(text, str)
        ):
            issues.add(f"{side}-profile-unsupported")
            continue
        try:
            endpoint = _endpoint(profile, text)
        except (ConfigError, TypeError, ValueError, KeyError, IndexError, RecursionError):
            issues.add(f"{side}-configuration-invalid")
            continue
        if len(endpoint.bindings) != 1:
            issues.add(f"{side}-attachment-count-invalid")
            continue
        binding = endpoint.bindings[0]
        if not _is_physical_attachment(profile, binding["interface"]):
            issues.add(f"{side}-attachment-not-physical")
            continue
        if "parent" in binding:
            parent = binding["parent"]
            tag = binding["config"].get("dot1q", {})
            if parent.get("routed") is not True or parent.get("enabled") is False:
                issues.add(f"{side}-eos-macsec-parent-missing-routed-mode-or-shutdown")
            elif "enabled" not in parent:
                reviews.add(f"{side}-eos-parent-state-not-explicit")
            if set(tag) != {"outer-id"}:
                issues.add(f"{side}-eos-macsec-single-vlan-required")
            else:
                binding["vlan"] = tag["outer-id"]
            reviews.add(f"{side}-eos-vlan-macsec-platform-and-tag-review-required")
            reviews.add("eos-tagged-macsec-ceos-4-35-8m-rejection-review-required")
        if profile == "iosxe_sdwan" and binding["config"].get("channel-group"):
            issues.add(f"{side}-managed-macsec-channel-group-scope-unsupported")
            continue
        if binding["config"].get("enabled") is False:
            issues.add(f"{side}-attachment-shutdown")
            continue
        transport = binding["config"].get("macsec-transport", {})
        reviews.update(f"{side}-{code}" for code in transport_reviews(transport))
        if profile == "iosxe":
            if not (binding["macsec"].get("network-link") or transport.get("wan-enabled")):
                issues.add(f"{side}-network-link-not-explicit")
            if not binding["macsec"].get("key-chain"):
                issues.add(f"{side}-psk-chain-not-explicit")
            if "fallback-key-chain" in binding["macsec"]:
                reviews.add(f"{side}-fallback-eligibility-and-key-lifetime-review-required")
        if profile == "iosxe_sdwan":
            reviews.add(f"{side}-manager-preview-and-ethernet-transport-review-required")
            settings = binding["macsec"]
            if settings.get("enabled") is not True:
                issues.add(f"{side}-macsec-not-explicitly-enabled")
            if not settings.get("key-chain"):
                issues.add(f"{side}-managed-key-chain-reference-absent")
            if settings.get("access-control") != "must-secure":
                issues.add(f"{side}-must-secure-not-explicit")
            if settings.get("replay-window") == 0:
                reviews.add(f"{side}-managed-replay-window-zero-review-required")
            if settings.keys() & {"eapol-destination", "eapol-ethertype"}:
                reviews.add(f"{side}-eapol-mapping-review-required")
            if "dot1q-in-clear" in settings:
                reviews.add(f"{side}-clear-vlan-tag-review-required")
        if profile == "vyos":
            if not binding["config"]:
                issues.add(f"{side}-source-interface-unresolved")
            if binding["logical"].get("enabled") is False:
                issues.add(f"{side}-logical-interface-shutdown")
            settings = binding["macsec"]
            if settings.keys() & {
                "mka-cak-template",
                "mka-cak-256-template",
                "static-tx-template",
                "static-tx-256-template",
            }:
                issues.add(f"{side}-macsec-template-only")
            if "static-peer" in settings:
                issues.add(f"{side}-static-peer-outside-mka-profile")
            if settings.get("encrypt") is not True:
                issues.add(f"{side}-encryption-not-enabled")
        policy = _policy_for(endpoint, binding)
        if policy is None:
            issues.add(f"{side}-local-policy-reference-unresolved")
            continue
        reviews.update(f"{side}-{code}" for code in exposure_reviews(policy))
        if binding["macsec"].get("key-chain"):
            reviews.add(f"{side}-key-chain-material-not-modeled")
        elif profile == "sonic":
            reviews.add(f"{side}-sonic-template-provisioning-required")
            if policy.get("policy") != "security":
                issues.add(
                    f"{side}-encryption-not-enabled"
                    if "policy" in policy
                    else f"{side}-encryption-not-explicit"
                )
            if policy.get("enable-replay-protect") is not True:
                reviews.add(f"{side}-replay-protection-not-explicitly-enabled")
        elif profile == "eos":
            reviews.add(f"{side}-profile-key-source-review-required")
            if "eos-global" in binding:
                reviews.update(
                    f"{side}-{code}" for code in eos_global_reviews(binding["eos-global"])
                )
            if "eos-key-retirement-immediate" in policy:
                reviews.add(f"{side}-eos-macsec-key-retirement-and-election-review-required")
            if policy.get("eos-allow-unprotected"):
                reviews.add(f"{side}-eos-macsec-unprotected-traffic-allowed")
            if policy.get("eos-replay-disabled"):
                reviews.add(f"{side}-eos-replay-protection-disabled")
        elif profile == "vyos":
            reviews.add(f"{side}-external-mka-provisioning-review-required")
            reviews.add(f"{side}-logical-interface-traffic-selection-review-required")
        else:
            reviews.add(f"{side}-key-chain-reference-absent")
        if "enabled" not in binding["config"]:
            reviews.add(f"{side}-interface-state-not-explicit")
        endpoints.append((side, endpoint, binding, policy))

    if len(endpoints) != 2:
        return MacsecPairResult(False, tuple(sorted(issues)), tuple(sorted(reviews)))

    left, right = endpoints
    if ("vlan" in left[2]) != ("vlan" in right[2]):
        issues.add("macsec-different-attachment-scopes")
    elif left[2].get("vlan") != right[2].get("vlan"):
        issues.add("macsec-vlan-tag-mismatch")
    if left_profile != right_profile:
        reviews.add("cross-platform-interoperability-review-required")
    if left_profile == right_profile == "iosxe_sdwan":
        _compare_managed_policy(left[3], right[3], issues, reviews)
    if left_profile == right_profile == "eos":
        permissions = [item[3].get("eos-allow-unprotected") for item in endpoints]
        if None in permissions:
            reviews.add("failure-policy-not-explicit-on-both")
        elif permissions[0] != permissions[1]:
            issues.add("eos-unprotected-fallback-mismatch")
        sci = [item[3].get("eos-include-sci") for item in endpoints]
        if sci[0] != sci[1]:
            reviews.add(
                "eos-sci-not-explicit-on-both" if None in sci else "eos-sci-differs-by-direction"
            )
        periods = [item[3].get("eos-mka-rekey-period") for item in endpoints]
        if periods[0] != periods[1]:
            reviews.add(
                "eos-mka-rekey-period-not-explicit-on-both"
                if None in periods
                else "eos-mka-rekey-period-differs"
            )
    # A configured cipher or NX-OS allowed-peer list is explicit evidence.
    # Compare the intersection without assuming defaults or a negotiated result.
    left_ciphers = _cipher_options(left[3])
    right_ciphers = _cipher_options(right[3])
    common_ciphers = None
    if left_ciphers is None or right_ciphers is None:
        reviews.add("cipher-suite-not-explicit")
    else:
        common_ciphers = left_ciphers & right_ciphers
        if not common_ciphers:
            issues.add("cipher-suite-mismatch")

    left_priority = left[3].get("key-server-priority")
    right_priority = right[3].get("key-server-priority")
    if left_priority is None or right_priority is None:
        reviews.add("key-server-priority-not-explicit-on-both")
    elif left_priority == right_priority:
        issues.add("key-server-priority-not-distinct")

    if (left_profile, right_profile) != ("eos", "eos"):
        left_failure = _failure_policy(left[1], left[3])
        right_failure = _failure_policy(right[1], right[3])
        if left_failure is None or right_failure is None:
            reviews.add("failure-policy-not-explicit-on-both")
        elif left_failure != right_failure:
            issues.add("failure-policy-mismatch")

    left_window = _replay_window(left[1], left[3], left[2])
    right_window = _replay_window(right[1], right[3], right[2])
    if left_window is None or right_window is None:
        reviews.add("replay-window-not-explicit-on-both")
    elif left_window != right_window:
        # Replay windows are receive-side policy. A difference is not proof of
        # a negotiation failure, but needs explicit asymmetric-link review.
        reviews.add("replay-window-differs-by-direction")

    fallback = [
        "fallback-key-chain" in item[2]["macsec"] or item[3].get("fallback") is True
        for item in endpoints
    ]
    if any(fallback) and not all(fallback):
        reviews.add("fallback-key-coverage-asymmetric")

    types = [item[2]["macsec"].get("eapol-ethertype") for item in endpoints]
    if types[0] != types[1]:
        if None in types:
            reviews.add("eapol-ethertype-not-explicit-on-both")
        else:
            issues.add("eapol-ethertype-mismatch")
    destinations = [
        re.sub("[.:-]", "", address).lower()
        if (address := item[2]["macsec"].get("eapol-destination"))
        else None
        for item in endpoints
    ]
    if destinations[0] != destinations[1]:
        # Each destination describes the local transmitter. A different peer
        # address may be intentional, especially with unicast or a carrier.
        if None in destinations:
            reviews.add("eapol-destination-not-explicit-on-both")
        else:
            reviews.add("eapol-destination-differs-by-direction")
    visible_tags = [
        binding["macsec"].get("dot1q-in-clear", policy.get("xr-vlan-tags-in-clear"))
        for _, _, binding, policy in endpoints
    ]
    if visible_tags[0] != visible_tags[1]:
        issues.add("macsec-clear-tag-policy-mismatch")
    offsets = [item[3].get("confidentiality-offset-bytes") for item in endpoints]
    if offsets[0] != offsets[1]:
        if None in offsets:
            reviews.add("macsec-offset-bytes-not-explicit-on-both")
        else:
            issues.add("macsec-offset-bytes-mismatch")
    # A local clear-control exception is directional. Do not infer a matching
    # requirement on another device or assume authorization from a cipher match.
    for protocol in XR_CLEAR_PROTOCOLS:
        field = f"xr-allow-{protocol}-in-clear"
        if left[3].get(field) != right[3].get(field):
            reviews.add(f"macsec-{protocol}-clear-exception-asymmetric")
    if any(item[2]["macsec"].get("network-link") for item in endpoints):
        reviews.add("link-role-semantics-review-required")

    if common_ciphers is not None and len(common_ciphers) > 1:
        reviews.add("cipher-intersection-has-multiple-options")

    blocking_reviews = {
        # Matching fallback permissions do not guarantee a protected link.
        "left-eos-macsec-unprotected-traffic-allowed",
        "right-eos-macsec-unprotected-traffic-allowed",
        "cipher-suite-not-explicit",
        "key-server-priority-not-explicit-on-both",
        "macsec-offset-bytes-not-explicit-on-both",
    }
    passed = not issues and not blocking_reviews.intersection(reviews)
    return MacsecPairResult(passed, tuple(sorted(issues)), tuple(sorted(reviews)))


def _compare_managed_policy(left: dict, right: dict, issues: set[str], reviews: set[str]) -> None:
    """Compare explicit managed policy leaves without assuming controller defaults."""
    for field in ("confidentiality-offset", "include-icv-indicator", "use-updated-eth-header"):
        has_left = field in left
        has_right = field in right
        if has_left and has_right:
            if left[field] != right[field]:
                issues.add(f"managed-policy-{field}-mismatch")
        elif has_left != has_right:
            reviews.add(f"managed-policy-{field}-not-explicit-on-both")

    for field in ("delay-protection", "sak-rekey-interval"):
        has_left = field in left
        has_right = field in right
        if has_left and has_right:
            if left[field] != right[field]:
                reviews.add(f"managed-directional-policy-{field}-differs")
        elif has_left != has_right:
            reviews.add(f"managed-directional-policy-{field}-not-explicit-on-both")


def _cipher_options(policy: dict) -> set[str] | None:
    if suite := policy.get("cipher-suite"):
        return {suite}
    if allowed := policy.get("allowed-peer-cipher"):
        return set(allowed)
    return None
