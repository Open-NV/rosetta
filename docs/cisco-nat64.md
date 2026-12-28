# Cisco stateful NAT64

Rosetta distinguishes the IPv6 synthesis prefix, an IPv6 source host,
and its translated IPv4 address. A source host inside the synthesis
prefix can cause packet drops. The IOS profiles reject that combination
for explicit static mappings. A permitted IPv6 ACL source that overlaps
the synthesis prefix triggers a review. The check includes broad permits
and does not evaluate earlier deny rules, routing or actual packet paths.

| Profile | Preserved intent | Qualification still needed |
|---|---|---|
| [IOS](../fixtures/research/ios.json) | Global prefix, named IPv4 ranges, IPv6 ACL mapping with or without overload, static binding and routed Ethernet activation | IOS image and feature set, DNS64 and packet paths |
| [Autonomous IOS XE](../fixtures/research/iosxe.json) | Same forms, plus a single matching VRF for prefix and overload with `match-in-vrf` | Confirm VRF support on the exact product and release |
| [Managed IOS XE](managed-iosxe-nat.md) | Service VPN pool, overload, enabled LAN interface, separate NAT66 settings | Manager preview, attachment and actual forwarding |
| [IOS XR](../fixtures/research/iosxr.json) | CGN service, preferred active location, stateful instance, optional prefix, ordered IPv4 pools and per-family ServiceApp references | VSM placement, routes, hardware capacity and commit sequence |

## Verify a candidate

From a checkout with the development dependencies installed, run the
[offline tests](../tests/opennv/test_nat64_integration.py) and inspect
the same input used by the isolated guest.

```sh
python -m pytest -q tests/opennv/test_nat64_integration.py
python - <<'PY'
from pathlib import Path
from opennv_rosetta import check_device, parse, translate

text = Path("lab/c8000v/nat64.cfg").read_text()
candidate = parse("iosxe", text)
assert parse("iosxe", translate("iosxe", candidate)) == candidate
print(check_device("iosxe", text).candidate)
PY
```

The [synthetic lab plan](../lab/c8000v/nat64.cfg) separates
`2001:db8:6100::/64` on the LAN from the synthesis prefix
`2001:db8:64::/96`. It assigns distinct addresses to the PAT pool
and static binding. The [suffix variant](../lab/c8000v/nat64-pool-variant.cfg)
isolates an older assumption about the IPv4 pool command. Rosetta
retains the original research case `iosxe-nat64-prefix` as an unsupported
input. Its negative test guards against silently discarding the suffix.

## Local Catalyst results

The [17.18.5 trials](../lab/c8000v/README.md#stateful-nat64-readback) include one
partial readback and two interrupted numbered-ACL attempts. On the first
boot 10 new settings matched, including both Ethernet activations, the
pool, overload rule and static binding. The permit did not match exactly,
and the separate pool suffix was rejected. Neither later boot supplied a
final readback. Verify the exact ACL, translation table and traffic before
drawing conclusions about this policy.

## Validation boundaries

- [Classic IOS 15M&T](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_nat/configuration/15-mt/nat-15-mt-book.pdf#page=123) and
  [IOS XE 17.x](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_iadnat-stateful-nat64.html) describe stateful translation.
  A routed Ethernet port cannot also carry a NAT44 role. Rosetta
  refuses shared NAT44 pool addresses and reports overlapping NAT64
  allocations for review. It preserves static host addresses separately
  from address pools.
- The XE guide's general restrictions and its dedicated VRF procedure
  differ. The latter describes one service context and excludes static
  one-to-one translation. The tagged example uses two subinterfaces in
  the same VRF. A successful round trip still requires platform review.
- The synthesis examples cover all six [RFC 6052 prefix lengths](https://www.rfc-editor.org/rfc/rfc6052.html#section-2.2).
  They test parsing boundaries. They do not establish support for every
  length on every image. A prefix with host bits set fails validation.
  Uppercase IPv6 input renders in canonical form.
- The [ASR 9000 CGv6 guide](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx/cgipv6-over-vsm.html) separates inside IPv6 and
  outside IPv4 service interfaces. The [command reference](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/cgnat/command/reference/b-cgnat-cr-asr9000/b-cgnat-cr-asr9000_chapter_01.html)
  defines a maximum of eight pools and the default prefix
  `64:ff9b::/96`. Omission stays implicit. Rosetta checks address families
  of referenced ServiceApp interfaces and rejects overlapping XR pool
  networks within an instance. NAT44 and NAT64 may coexist under different
  CGN service names. A shared service falls outside the supported model.
- Policy changes require complete subtree review. A missing IPv6 ACL,
  VRF, managed interface mapping or XR service interface is visible in
  closed-world checks. The tool never supplies the missing configuration.
  Changing profiles requires a new platform-specific candidate.

## Before rollout

Verify IPv6 routing, both IP families on the intended interfaces, DNS64
behavior, static and dynamic session selection, pool exhaustion, return
routing, MTU, ICMP errors, failover, timeouts and recovery. Record the
image, release, license, service hardware, topology and expected traffic
for each observation. No combination here establishes NPTv6 support.
See the [evidence ledger](../inventory/virtual-evidence.psv) for the
narrower Nexus IPv4 NAT, EOS MAP-T and PREF64, and SONiC IPv4 examples.
