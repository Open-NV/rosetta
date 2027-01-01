# IS-IS between Arista EOS and SONiC FRR

Rosetta converts an [IOS XE configuration](../../../examples/isis/iosxe-loopback.cfg) to OpenConfig and then to EOS. The lab compares the generated settings with a fixed command list before applying anything. Global IP routing is a separate lab prerequisite. The Cisco input is a file.

| Setting | Arista cEOSarm 4.35.8M | FRR 10.7.1 in SONiC VS |
| --- | --- | --- |
| Point-to-point Ethernet | Ethernet1, 192.0.2.101/30 | Ethernet0, 192.0.2.102/30 |
| Passive Loopback0 | 198.51.100.1/32 | 203.0.113.1/32 |
| Local IS-IS name | EOS-ISIS-LAB | LAB |
| System ID | 0000.0000.0101 | 0000.0000.0102 |
| Level 2 link cost | 45 initially | 30 |

The [FRR configuration](frr.cfg) is separate from SONiC CONFIG_DB. The test starts the routing processes inside SONiC VS `master.1318746-cbd805516` and assigns addresses to Linux interfaces. It does not test normal SONiC switch startup, hardware forwarding or a vendor distribution's configuration service.

## What happened

The [saved results](../../../fixtures/captures/extranet/isis/observations.json) show the cost of reaching the other router's loopback in each direction. The Ethernet neighbor stayed up during withdrawal. The EOS loopback kept its address throughout.

| Step | Cost on EOS | Cost on FRR | Check from FRR |
| --- | --- | --- | --- |
| Before linking the guests | No route | No route | Unreachable |
| Exchange routes | 55 | 40 | 3 of 3 replies |
| Raise the EOS link cost to 65 | 75 | 40 | 3 of 3 replies |
| [Remove IS-IS activation from the EOS loopback](../../../fixtures/captures/extranet/isis/withdrawn.cfg) | 75 | No route | Unreachable |
| Restore the advertisement | 75 | 40 | 3 of 3 replies |
| Restore the original link cost | 55 | 40 | 3 of 3 replies |

The positive checks sent echo requests from 203.0.113.1 to 198.51.100.1. The negative checks asked the Linux kernel to look up that path from the same source. These are tests between the routers themselves. Traffic between hosts behind them, persistence after restart and physical interfaces need separate tests.

An [earlier run](../../../fixtures/captures/extranet/isis/early.json) caught two problems. EOS retained `isis passive` after removing `isis enable`. Rosetta now preserves both the passive setting and the absence of activation. Also, the first routing table sample still showed cost 75 after the configuration had returned to 45. The runner now waits for the learned cost to change as well. Only the successful repeat counts as a verified rollback.

## Run it

From a [development checkout](../../../docs/project-guide.md#try-it-offline), replay the recorded settings, routing tables and packet counts locally.

```sh
python -m pytest -q tests/opennv/test_isis_exchange.py
```

To repeat the live exchange, prepare the [EOS](../../eos/README.md) and [SONiC VS](../../sonic/README.md) images first.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/eos/run.sh isis-exchange
```

Both guests use Docker's `none` network. A private [Ethernet link](../link.py) carries only the two lab systems' Level 2 IS-IS messages, address resolution on the handoff and one pair of echo endpoints. No host network interface participates. The runner removes both guests after the trial. Keep the private session log out of source control.

See the [Cisco IOS XE routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf#page=2379), [Arista IS-IS commands](https://www.arista.com/en/um-eos/eos-is-is) and [FRR IS-IS commands](https://docs.frrouting.org/en/latest/isisd.html) for the original syntax.
