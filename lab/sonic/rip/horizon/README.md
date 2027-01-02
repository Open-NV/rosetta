# Which routes go back to a RIP partner?

The [first trial](../../../../fixtures/captures/sonic/rip/horizon/observations.json) swapped split horizon settings for IPv4 and IPv6 on Ethernet0. The [second trial](../../../../fixtures/captures/sonic/rip/horizon/remove/observations.json) tested removal of poison reverse. Read [the results and example commands](../../../../docs/frr-rip.md#check-what-goes-back-to-the-same-neighbor).

## Reproduce

Prepare the [pinned SONiC VS image](../../README.md) and install Rosetta in a development checkout. The runner creates one temporary container per command with networking disabled, half a CPU, a read-only root and 512 MiB of RAM. It creates two private Ethernet pairs inside the container and removes the guest at the end. The output paths must be new.

```sh
work=$(mktemp -d)
python -m lab.sonic.rip.horizon.run "$work/swap"
python -m lab.sonic.rip.horizon.run --remove-poison "$work/remove"
```

The [base file](base.cfg) selects Ethernet0 and Ethernet4 for each family, makes Ethernet4 passive and filters incoming advertisements on Ethernet0. The [guest](guest.py) starts Zebra, mgmtd, ripd and ripngd directly. The shipped RIP daemons are disabled. No switch boot, CONFIG_DB write or hardware forwarding test takes place.

| Direction on Ethernet0 | IPv4 | IPv6 |
|---|---|---|
| Route offered and permitted | `192.0.2.0/24` | `2001:db8:1::/64` |
| Route offered and denied | `198.18.0.0/24` | `2001:db8:11::/64` |
| Independent connected routes exported from Ethernet4 | `198.51.100.0/24`, `198.19.0.0/24` | `2001:db8:2::/64`, `2001:db8:22::/64` |

The [peer](peer.py) refreshes both permitted and denied routes. Each measurement counts at least three updates per family containing both usable connected routes. A zero in the stored metrics represents an absent prefix in such an update. It is never an on-wire RIP metric. The two route-table samples around each measurement use a bit mask of 5 for the two permitted routes. The mask must be zero before learning and after withdrawal. The two scoped configuration reads must agree.

Two early checks exposed assumptions in the lab. The IPv4 next hop can refer to the sender when a learned route is reflected. A daemon can also emit a no-change note while the other daemon applies an edit. The runner checks the route identity and the exact note, then checks configuration and updates independently. It does not treat the console response as a successful test.

Replay these observations offline with `python -m pytest -q tests/opennv/test_sonic_rip_horizon_lab.py`.
