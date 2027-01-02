# What the virtual systems rejected

These checks help decide which examples to collect next. An error tells us about one command on one build. Keep the feature open until the target platform and release are known. A working alternative protocol has its own inventory entry.

## EOS

In the [saved cEOSarm-lab 4.35.8M session](../fixtures/captures/eos/applicability/observations.json), the switch accepted the VRRP address, OSPF router ID and route-map local preference. It rejected four commands.

| Feature | Rejected command | What remains open |
|---|---|---|
| HSRP | `standby 42 ip 192.0.2.42` and `standby version 2` | The second address command was skipped. Check for native HSRP on the target switch before attempting a failover test. [VRRP and VARP](https://www.arista.com/en/um-eos/eos-vrrp-and-varp) have separate behavior. |
| EIGRP | `router eigrp 64512` | A [migration example](https://www.arista.com/assets/data/pdf/Whitepapers/Network-Migrations-Derisking-Transformations-WP.pdf#page=7) alone cannot establish local EIGRP adjacency. Confirm a supported native process. |
| Routing Policy Language | `route-policy ROSETTA-APPLICABILITY` | The policy body was skipped after entry failed. [EOS route maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) require separate tests. |

Replay the recorded command results offline from the project root with `python lab/eos/applicability/probe.py --replay fixtures/captures/eos/applicability/observations.json`. For a fresh isolated trial, prepare the [licensed EOS image](../lab/eos/README.md) and run the same command without `--replay` or the file name. The switch was tested at its configuration prompt. No peers or traffic were involved.

## SONiC

The [packaged FRR syntax checker](../fixtures/captures/sonic/applicability/observations.json) in SONiC VS `master.1318746-cbd805516` returned an unknown-command error for each of two HSRP and two IOS XR route-policy files. The OSPF and route-map controls both passed. The [six files](../lab/sonic/applicability/cases.json) are tested independently. A failed file establishes that at least one command in that file was unknown.

With the [pinned SONiC VS image](../lab/sonic/campaign-wan-6.json) present locally, run `python lab/sonic/applicability/probe.py`. This uses the packaged `vtysh -C -f` in a disposable container with no network. It neither starts routing services nor changes CONFIG_DB. Check the target distribution for a supported native implementation or separate service.

## Replay both checks offline

```sh
python -m pytest -q tests/opennv/test_eos_applicability.py tests/opennv/test_sonic_applicability.py
```

For the remaining gaps, see [open questions](../inventory/common.md#open-questions). When contributing, include the exact platform, release, configuration mode and sanitized running configuration.
