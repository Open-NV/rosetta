# Arista EOS Ethernet MTU and link settings

**cEOSarm-lab 4.35.8M saved an IP MTU of 9216 bytes but enforced 9214.** Rosetta preserves 9216 so it can reproduce and compare the configuration. `rosetta check-device eos` reports `eos-ip-mtu-above-documented-limit` for values above 9214, even when a configuration readback matches.

Arista's [data transfer manual](https://www.arista.com/en/um-eos/eos-data-transfer) describes a routed IP MTU of 68 through 9214 bytes with a default of 1500. A Layer 2 frame also includes Ethernet overhead. A switchport's Ethernet MTU display cannot establish its routed IP MTU. Check the interface role, active value and peer. Rosetta also flags an IP MTU on an explicitly switched port and IPv6 addressing at or below 1280 for activation review.

## What crossed the switch

A [fresh isolated switch](../fixtures/captures/eos/mtu-path/trial-1/provenance.json) routed traffic between two detached virtual Ethernet ports. Ethernet2 retained a configured MTU of 9216 throughout. We changed Ethernet3 and restored its original setting. Rosetta compared the requested values with running configuration, the IP MTU reported by `show interfaces` and the [saved traffic results](../fixtures/captures/eos/mtu-path/trial-1/observations.json).

| Ethernet3 phase | Saved IP MTU | Reported IP MTU | Forwarded | Returned a smaller MTU |
|---|---:|---:|---:|---:|
| Initial | 9216 | 9214 | 24 | 3 |
| Reduced | 1492 | 1492 | 6 | 21 |
| Jumbo | 9000 | 9000 | 18 | 9 |
| Restored | 9216 | 9214 | 24 | 3 |

Each phase sent three IPv4 packets of each total length in bytes — 128, 1492, 1493, 1500, 1501, 9000, 9001, 9214 and 9216. All had Don't Fragment set. A forwarded packet had to match at the opposite port with its TTL reduced by one. Each oversized packet returned an ICMP fragmentation-needed message quoting the original probe and reporting the effective size. The [offline tests](../tests/opennv/test_eos_ethernet_limits.py) require the same outcomes before and after rollback.

These observations cover one software switch and one direction. The initial and restored settings put the same limit on both ports, so those checks do not isolate which port enforced it. Check the hardware, release, tagged frames, encapsulation overhead, both directions and IPv6 separately.

## Link timers and recovery

See [BPDU Guard timing and filter behavior](openconfig-stp.md#can-a-guarded-port-recover-automatically) for the separate cause timer, reset forms and measured frame delivery.

The first [configuration trial](../fixtures/captures/eos/ethernet-limits/trial-1.json) matched 15 of 16 exact requests. It missed the one-value delay command. The second guest showed why. The [Ethernet ports manual](https://www.arista.com/en/um-eos/eos-ethernet-ports) describes a single delay as applying to both transitions.

```text
interface Ethernet1
 link-debounce time 10000
```

The later guest returned the two values explicitly.

```text
interface Ethernet1
 link-debounce time 10000 10000
```

Rosetta keeps either spelling when writing the configuration. It treats them as equivalent when comparing a readback. A second value of zero still means zero. Delays are in milliseconds, with a range of 0 to 30000 for each direction.

| Setting | What to check |
|---|---|
| `links minimum 2` under a tracking group | Rosetta warns if the supplied group lacks two upstream members or has no downstream port. Check actual carrier and the intended shutdown scope. |
| `errdisable flap-setting cause link-flap max-flaps 15 time 30` | A threshold counts changes in a window measured in seconds. The documented ranges are 1–100 changes and 1–1800 seconds. |
| `errdisable recovery cause link-flap` | Decide whether a flapping port may return automatically. The explicit `no` form disables that cause. |
| `errdisable recovery interval 600` | The 30–86400 second interval applies to enabled causes without a more specific timer. The timer alone does not enable recovery. |

The [fixed inputs](../lab/eos/campaign/ethernet-limits-v1.json), [additional variations](../fixtures/research/eos.json) and [expected models](../fixtures/typed/eos.json) cover configured settings. Link failure timing, error-disable behavior and the effect on downstream carrier still need a controlled physical test.

## Replay

Run the saved cases without Docker.

```sh
python -m pytest -q tests/opennv/test_eos_ethernet_limits.py
```

For an authorized repeat, see the [cEOS lab instructions](../lab/eos/README.md#ethernet-limits-and-packet-sizes).
