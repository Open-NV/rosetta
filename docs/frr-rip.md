# Optional FRR RIP and RIPng configuration files

Use this adapter to parse a self-contained FRR fragment, check partner filters and render a normalized copy. It runs offline. The caller controls where the file is stored and whether to deploy it.

## Convert a routing file to JSON and back

Run these commands from the repository root to convert [an FRR file](examples/extranet-sonic/frr.conf) to [Rosetta’s YANG model](../opennv_rosetta/yang/opennv-sonic-frr-rip.yang) and back.

```sh
rosetta parse-sonic-frr-rip docs/examples/extranet-sonic/frr.conf > partner.json
rosetta translate-sonic-frr-rip partner.json
```

The JSON root is `opennv-sonic-frr-rip:rip-config`. It contains the prefix lists and protocol settings. Use the same commands with [this dual-stack example](../lab/sonic/rip/guard/range.cfg) for IPv4 and IPv6 together. The output belongs in a separately managed FRR file. Verify who owns that file and whether the switch will keep it after a restart.

For a complete IPv4 partner comparison, [supply the port configuration and FRR file separately](ethernet-wan.md#sonic-with-a-separate-frr-file).

## Keep the switch connected to FRR

SONiC uses a connection from FRR's routing service, Zebra, to send routes to the switch. A route can work in Linux even when that connection is down. Check the [restart and packet results](../lab/sonic/rip/startup/README.md#packet-delivery-and-switch-programming) before using a combined routing file.

The [sample file](examples/extranet-sonic/frr-with-fpm.conf) includes the two forwarding plane manager (FPM) commands from [this virtual switch build](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/platform/vs/docker-sonic-vs/frr/zebra.conf). Use it to check what survives conversion. It is a fragment. Keep the target's own startup settings and confirm which service loads them.

```sh
rosetta parse-sonic-frr-rip docs/examples/extranet-sonic/frr-with-fpm.conf > partner-fpm.json
rosetta translate-sonic-frr-rip partner-fpm.json
```

The optional `fpm` object stores a configured address, an optional port (1–65535) and the [Zebra options](https://docs.frrouting.org/en/latest/zebra.html) `use-next-hop-groups` and `use-route-replace`. An explicit `no fpm address` sets `enabled` to false. Omitting a setting leaves it unspecified. Include the same global commands in each fragment you compare. A missing or changed option appears as `startup-fpm-different` or `running-fpm-different`.

## Check RIP after a restart

A saved file can match the plan even when RIP never starts. [Our SONiC VS restart test](../lab/sonic/rip/startup/README.md) caught this on both an untagged port and VLAN 217. In the [follow-up test](../lab/sonic/rip/startup/README.md#static-route-control), the static route appeared in both routing tables while RIP stayed inactive.

For a switch that uses a separate FRR file, collect the following evidence from the same switch and boot. Keep the files private.

- Save the intended RIP settings and their prefix lists as `expected.cfg`.
- Copy the corresponding sections from the saved FRR file into `saved.cfg`.
- Save the same sections from `vtysh -c 'show running-config'` in `active.cfg`. Include every relevant rule and binding, even unexpected ones.
- Save the single line from `vtysh -c 'show daemons'` in `daemons.txt`. If a command fails, do not reuse old output.

```sh
rosetta check-sonic-frr-rip expected.cfg \
  --startup saved.cfg --running active.cfg --daemons daemons.txt
```

For this SONiC VS profile, `zebra` and `mgmtd` must respond, plus `ripd` for IPv4 and `ripngd` for IPv6. Rosetta compares networks, versions, timers, passive interfaces, filter bindings and prefix rules. It reports differences without printing your addresses or names. A zero exit code means the supplied evidence agrees. Exit 1 means a check failed, including empty or unsupported observations. Exit 2 means an unreadable file or invalid intended configuration. Verify routing and traffic separately.

Try the command offline with a [lab configuration](../lab/sonic/rip/partner/partner-a.cfg) and its [recorded running configuration](../fixtures/captures/sonic/rip/partner/partner-a.cfg). This example uses the intended file as the saved file and simulates the daemon response.

```sh
expected=lab/sonic/rip/partner/partner-a.cfg
daemons=$(mktemp)
printf '%s\n' 'zebra mgmtd ripd ripngd' > "$daemons"
rosetta check-sonic-frr-rip "$expected" --startup "$expected" \
  --running fixtures/captures/sonic/rip/partner/partner-a.cfg --daemons "$daemons"
rm "$daemons"
```

## Identify who creates the routing file

Rosetta preserves two optional [SONiC metadata fields](examples/extranet-sonic/split-unified.json). The [routing mode](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-device_metadata.yang#L82-L93) identifies the intended source and layout.

| `docker_routing_config_mode` | Source | Files |
| --- | --- | --- |
| `separated` | Generated from CONFIG_DB | One per daemon |
| `unified` | Generated from CONFIG_DB | One integrated file |
| `split` | Supplied separately | One per daemon |
| `split-unified` | Supplied separately | One integrated file |

The [management flag](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-device_metadata.yang#L152-L157) `frr_mgmt_framework_config` selects the management framework (`"true"`) or `bgpcfgd` (`"false"`). Rosetta preserves missing fields. Check which services actually ran on the target build before relying on these settings.

## Use the Python adapter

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
- Explicitly sequenced IPv4 and IPv6 [prefix lists](https://docs.frrouting.org/en/latest/filter.html) with permit or deny and interface-scoped `distribute-list prefix` filters. Use `ge` to set the shortest matching prefix length and `le` for the longest. For example, `192.0.0.0/16 ge 24 le 26` matches /24, /25 and /26 prefixes inside that /16. The renderer puts `ge` before `le`. Without either modifier a rule matches the exact prefix.

Unsupported commands raise an error. Examples include authentication, route maps, redistribution, VRFs and per-interface version overrides.

## Check what goes back to the same neighbor

The [example file](examples/extranet-sonic/horizon.conf) sets poison reverse for IPv4 and disables split horizon for IPv6 on Ethernet0. This contrast is a lab case. Review any setting that could send a usable route back to its source.

```sh
work=$(mktemp -d)
rosetta parse-sonic-frr-rip docs/examples/extranet-sonic/horizon.conf > "$work/modes.json"
rosetta translate-sonic-frr-rip "$work/modes.json" > "$work/modes.conf"
diff -u docs/examples/extranet-sonic/horizon.conf "$work/modes.conf"
```

The [JSON example](examples/extranet-sonic/horizon.json) keeps a separate mode per interface and family. Use a matching interface `network` statement under each protocol. A missing setting, `enabled`, `disabled` and `poisoned-reverse` remain distinct. The extranet checker flags a disabled setting or poison reverse for partner review.

The lab used the [FRR IPv4](https://docs.frrouting.org/en/stable-10.7/ripd.html) and [RIPng](https://docs.frrouting.org/en/stable-10.7/ripngd.html) commands. Each row below represents observed route updates in one isolated SONiC VS guest.

| Stage | IPv4 learned prefix | IPv6 learned prefix |
|---|---|---|
| Default | Omitted in 3 updates | Omitted in 3 updates |
| Poison reverse on IPv4, split horizon off on IPv6 | Metric 16 in 4 updates | Metric 2 in 3 updates |
| Swap the two settings | Metric 2 in 3 updates | Metric 16 in 3 updates |
| Explicitly restore normal split horizon | Omitted in 4 updates | Omitted in 3 updates |

The last two positive commands disappeared from the running configuration. Both address families resumed suppressing the learned route. See [the experiment](../lab/sonic/rip/horizon/) and [all 26 observations](../fixtures/captures/sonic/rip/horizon/observations.json). The test ran the packaged routing daemons directly. Normal switch startup, persistence and data traffic remain separate checks.

### Removing poison reverse can change IPv6 behavior

In a [second run](../fixtures/captures/sonic/rip/horizon/remove/observations.json), we first enabled poison reverse on both families. Then we sent the following commands on Ethernet0.

```text
interface Ethernet0
 no ip rip split-horizon poisoned-reverse
 no ipv6 ripng split-horizon poisoned-reverse
```

The partner's IPv4 prefix disappeared from the updates. **The IPv6 prefix came back at metric 2.** The switch kept `no ipv6 ripng split-horizon` in its running configuration. These results agree with the [IPv4 command implementation](https://github.com/FRRouting/frr/blob/stable/10.7/ripd/rip_cli.c#L647-L665) and [IPv6 implementation](https://github.com/FRRouting/frr/blob/stable/10.7/ripngd/ripng_cli.c#L440-L460) in FRR 10.7. Rosetta retains the full negative form as `negated-poison-reverse` so the distinction survives translation.

In this build, the ordinary positive commands `ip rip split-horizon` and `ipv6 ripng split-horizon` restored suppression for both families. The second run recorded 25 complete updates. The [saved-state check](#check-rip-after-a-restart) reports changes in either file as `startup-split-horizon-different` or `running-split-horizon-different`. It compares what was explicitly saved. Review omitted defaults in the context of the actual daemon release.

## Filter direction and passive Ethernet

A passive port can still receive routes. [Four filter trials](../lab/sonic/rip/guard/README.md) checked IPv4 and IPv6 separately, both together and a pair of prefix length ranges. The switch learned none of the four offered routes when both inbound lists denied all prefixes.

The [partner trials](../lab/sonic/rip/partner/README.md#asymmetric-filters-and-passive-peer-links)
vary import and export independently and make Ethernet0 passive in IPv4,
IPv6 or both. The [regression tests](../tests/opennv/test_sonic_partner_directions.py)
reject a swapped route set, a single unexpected prefix and incomplete
observations. They replay sanitized readbacks without starting a guest.

## Evidence boundary

In a [separate syntax test](../fixtures/captures/sonic/rip/fpm-syntax.json), the FRR shell accepted [nine FPM examples](../lab/sonic/rip/fpm-cases.json) including the combined partner fragment. It rejected two out-of-range ports and a missing `port` keyword. To repeat that test alone with the pinned image and no other network guest running, run `python -m lab.sonic.rip.probe --fpm`. It starts no routing services.

The [regression tests](../tests/opennv/test_frr_rip.py) compare all [14 cases](../lab/sonic/rip/cases.json) with the [SONiC VS syntax results](../fixtures/captures/sonic/rip/vtysh.json). The packaged FRR shell accepted five IPv4 and five IPv6 fragments and rejected two malformed tails and two zero update timers. Those checks used Ethernet0 and Ethernet4. The combined partner example is an offline variation.

See [SONiC distributions](rip.md#sonic-distributions) for D-Link product support and the separate community image evidence.

The image had both daemons disabled. The [VTY shell](https://docs.frrouting.org/en/latest/vtysh.html) syntax check did not start either daemon. The [two live partner trials](../lab/sonic/rip/partner/) started the packaged daemons directly. Each trial compared typed input with running configuration and checked RIPv2 and RIPng import, export and withdrawal. The [startup test](../lab/sonic/rip/startup/README.md) found the files after a restart, but RIP stayed stopped. Native RIP configuration through SONiC CONFIG_DB and data traffic remain unverified.
