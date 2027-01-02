# Test a configuration change in seconds

Run these commands from the [development checkout](project-guide.md#try-it-offline). They use saved configurations and never start a guest or connect to a device.

```sh
python -m pytest -q tests/opennv/test_common_*.py
python -m tools.replay_snippets --common --jobs 3
python -m tools.replay_snippets --common --platform nxos
python -m tools.replay_snippets --feature 'Domain and resolver' --feature 'DNS proxy and forwarding' --jobs 2
python -m tools.replay_snippets --feature 'Application optimization' --jobs 2
python -m tools.replay_snippets --platform iosxe --feature 'GRE and IP tunnels'
python -m tools.replay_snippets --feature 'Route maps' --feature 'IPv6 ACLs' --feature 'RIP and RIPng' --jobs 4
python -m tools.replay_snippets --feature 'Route reflection'
python -m tools.replay_snippets --feature NTP --jobs 4
python -m tools.replay_snippets --feature IS-IS --jobs 4
python -m pytest -q tests/opennv/test_isis_exchange.py
python -m tools.replay_snippets --platform vyos --feature 'Packet capture'
python -m tools.replay_snippets --platform iosxe --feature 'TLS inspection'
python -m tools.replay_snippets --feature 'Configuration transactions'
python -m tools.replay_snippets --feature 'MACsec policy' --feature 'MACsec forwarding' --jobs 4
python -m tools.replay_snippets --platform sonic --feature Telemetry --feature 'TLS and trust' --feature 'gNMI and OpenConfig'
python -m tools.replay_snippets --platform eos --feature Licensing --feature 'MACsec policy'
python -m tools.replay_snippets --feature 'Environmental alarms' --jobs 4
python -m tools.replay_snippets --feature DHCPv6 --jobs 4
python -m tools.replay_snippets --feature EIGRP
python -m tools.replay_snippets --platform sonic --feature 'IGP fast reroute'
python -m tools.replay_snippets --feature OSPFv3
python -m tools.replay_snippets --feature LLDP
python -m tools.replay_snippets --feature OSPFv2 --feature 'ECMP and hashing'
python -m tools.replay_snippets --feature ethernet-tracking
python -m tools.replay_snippets --feature mac-learning
python -m tools.replay_snippets --feature 'Port speed and duplex'
python -m tools.replay_snippets --feature NETCONF --feature 'Static routes'
python -m tools.replay_snippets --platform ios --platform iosxe --feature routing-static
python -m tools.replay_snippets --case-id ios-static-route --case-id ios-named-standard-acl
```

The route map, IPv6 ACL and RIP selection covered all eight platforms in 1.21 seconds on the development laptop. It checked 282 configurations, three examples that Rosetta can only inspect and five distribution examples. To check which spellings a switch accepts, [reuse one cEOS guest](../lab/README.md#reuse-one-arista-switch-for-several-checks) while SONiC runs its own examples.

The [VyOS capture check](vyos-monitor-traffic.md) replays 24 temporary commands. It reports these separately so a working capture command never counts as a saved router setting.

The [IOS XE tunnel examples](iosxe-eogre.md) include a six-tunnel configuration checked against two saved Catalyst 8000V reads. A local replay of 21 IOS XE GRE examples took 0.73 seconds.

The [MAC learning examples](mac-learning.md) cover IOS, standalone IOS XE, EOS and SONiC. A local replay of 32 saved examples took 0.68 seconds. Repeat the [parallel switch tests](../lab/eos/learning/README.md#repeat-the-check) to verify a change in device behavior.

Use `python -m tools.replay_snippets --all` to check every indexed configuration snippet in one run. For a faster check, use a feature name from the [inventory](../inventory/matrix.csv), a fixture label such as `routing-static`, a case ID or a platform. Repeat a filter to include several choices. Combining different filters narrows the selection. With no platform filter, Rosetta checks every platform that has a matching example. Missing examples in the inventory stay open.

Small selections run in one process. Larger ones use up to eight CPU cores automatically. Add `--jobs 1` to use a single worker, or choose a number from 1 to 8. The same option works with `python -m tools.case_review --check` for the [per-example report](../inventory/case-review.md) and `python tools/inventory.py --check` for the [inventory](../inventory/README.md). Docker is independent of this setting.

When only lab observations change, refresh the reports with `python tools/inventory.py --from-baselines` followed by `python tools/explorer.py`. This checks the saved example IDs and input hashes and reuses their last recorded results. It skips the parser. After changing code or examples, replay the affected cases and use the normal inventory command.

On the development laptop, `python -m tools.replay_snippets --feature OSPFv2 --feature 'ECMP and hashing' --jobs 1` checked 135 device snippets and 11 separate FRR snippets in 0.87 seconds. Two of the 135 supported inspection only. The [live routing tests](ospf-paths.md) check what the virtual routers actually install.

After an EOS-only change, `python -m tools.case_review --platform eos --jobs 1` refreshes the per-example results for EOS. Repeat `--platform` for other affected systems. The report reuses earlier results for unselected systems only if their input hashes, sources and feature assignments still agree. Use a full review for shared behavior changes. The full `--check` command always replays every example.

The runner also repeats the [separate checks](../inventory/qualification.md#examples-outside-normal-device-configuration) listed in the case review. For instance, it checks the saved checkpoint name and verifies that a pending SD-WAN change stays pending. These checks overlap the primary examples.

Matching [standalone FRR EIGRP files](sonic-frr-eigrp.md), [IS-IS backup paths](../lab/sonic/split/lfa/), [EOS session transcripts](eos-session.md) and [SONiC distribution examples](../inventory/qualification.md#sonic-distribution-examples) each have their own parser, renderer and result line. A mismatch in any group fails the run.

The runner reads the saved input and expected result once per collection. It checks the parser, the generated configuration and the structured data after parsing it again. It also checks recorded syntax and input fingerprints for research and hardware examples. Output includes counts and up to 12 mismatch IDs. Configuration values stay private.

| Result | Meaning |
| --- | --- |
| OK | The structured result and conversion matched expectations. |
| INSPECT-ONLY | The ordinary device parser recognizes the syntax only. A separate workflow may handle the example. |
| CANDIDATE-ONLY | An IOS XR editing session produced the expected candidate. |
| MISMATCH | The observed behavior changed. Review the case before updating its expected result. |

Exit status 0 means the saved expectations matched, 1 means a mismatch and 2 means the selection or inputs were invalid. Use [parallel lab batches](../lab/README.md#parallel-lab-batches) when you need to know what an OS actually accepts.
