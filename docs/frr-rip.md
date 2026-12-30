# Optional FRR RIP and RIPng configuration files

Use this adapter to parse a self-contained FRR fragment, check partner filters and render a normalized copy. It runs offline. The caller controls where the file is stored and whether to deploy it.

```python
from pathlib import Path
from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip

source = Path("lab/sonic/rip/dual-stack-partner.cfg")
typed = parse_frr_rip(source.read_text())
normalized = render_frr_rip(typed)
assert parse_frr_rip(normalized) == typed
```

The [dual-stack example](../lab/sonic/rip/dual-stack-partner.cfg) uses the same prefix-list names for two address families. Each filter must reference a list in its own family and an interface explicitly enabled in its router section. Every list must be used. The adapter rejects conflicting filters in one direction and preserves entry order. It makes no prediction about which routes a peer will accept.

## Accepted forms

- [RIP](https://docs.frrouting.org/en/latest/ripd.html) with explicit `version 2` and [RIPng](https://docs.frrouting.org/en/latest/ripngd.html).
- Canonical network prefixes or Ethernet interface names for `network`. The adapter accepts numbered `Ethernet`, `PortChannel`, `eth` and `bond` interfaces up to 15 characters including an optional VLAN suffix from 1 through 4094. A passive interface must appear in the same section's network selectors.
- `timers basic` in update, timeout and garbage-collection order. The adapter uses the documented RIPng range of 1 through 65535 seconds for both families. This shared range is an assumption.
- Explicitly sequenced IPv4 and IPv6 [prefix lists](https://docs.frrouting.org/en/latest/filter.html) with permit or deny and interface-scoped `distribute-list prefix` filters.

Unsupported commands raise an error. Examples include authentication, route maps, redistribution, VRFs, more-specific prefix modifiers and per-interface version overrides.

## Filter direction and passive Ethernet

The [partner trials](../lab/sonic/rip/partner/README.md#asymmetric-filters-and-passive-peer-links)
vary import and export independently and make Ethernet0 passive in IPv4,
IPv6 or both. The [regression tests](../tests/opennv/test_sonic_partner_directions.py)
reject a swapped route set, a single unexpected prefix and incomplete
observations. They replay sanitized readbacks without starting a guest.

## Evidence boundary

The [regression tests](../tests/opennv/test_frr_rip.py) compare all [14 cases](../lab/sonic/rip/cases.json) with the [SONiC VS syntax results](../fixtures/captures/sonic/rip/vtysh.json). The packaged FRR shell accepted five IPv4 and five IPv6 fragments and rejected two malformed tails and two zero update timers. Those checks used Ethernet0 and Ethernet4. The combined partner example is an offline variation.

See [SONiC distributions](rip.md#sonic-distributions) for D-Link product support and the separate community image evidence.

The image had both daemons disabled. The [VTY shell](https://docs.frrouting.org/en/latest/vtysh.html) syntax check did not start either daemon. The [two live partner trials](../lab/sonic/rip/partner/) started the packaged daemons directly. Each trial compared typed input with running configuration and checked RIPv2 and RIPng import, export and withdrawal. Native SONiC CONFIG_DB support, normal daemon activation, persistence and data traffic remain unverified.
