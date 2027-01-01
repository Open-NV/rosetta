# Autonomous IOS XE Ethernet over GRE

Rosetta reads and writes Ethernet over GRE (EoGRE) alongside ordinary routed GRE on standalone Cisco IOS XE. For example, this [router configuration](../fixtures/supplements/iosxe-eogre-status/router.cfg) has six Ethernet tunnels and three source interfaces. You can try it without starting a router.

```sh
samples=fixtures/supplements/iosxe-eogre-status
work=$(mktemp -d)
rosetta parse iosxe "$samples/router.cfg" > "$work/router.json"
rosetta translate iosxe "$work/router.json" > "$work/router.cfg"
rosetta check-iosxe-eogre "$work/router.cfg" --status "$samples/tunnel125.txt"
```

The last command finds Tunnel125 in the router configuration. It checks the interface and line state, client address, outer source, transport, key, VLAN and configured virtual MAC. The source is Loopback2, so Rosetta looks up that interface's IPv4 address. Try [Tunnel128](../fixtures/supplements/iosxe-eogre-status/tunnel128.txt) for IPv6 transport and a key on its own line.

**What the result means.** A zero exit code means the selected settings agree. A mismatch or missing evidence returns 1. Invalid input returns 2. The report lists problems without printing the input values. A DHCP client still needs a lease check. A matching sample cannot establish peer reachability or delivery of Ethernet frames.

The router example reconstructs commands from [trial 6](../fixtures/captures/iosxe/c8000v-eogre/trial-6/projection.txt). Each of its 37 settings appeared in both running configuration reads. The three status samples are synthetic examples based on the [Cisco show interface examples](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ir-eogre.html). To check your own output, provide one saved `show interface Tunnel<number>` response starting with the interface header and a supported configuration that includes the source interface.

## What the model covers

The [16 independent examples](../fixtures/supplements/iosxe-eogre.json) model an Ethernet payload inside GRE. Each row carries the native fragment and the expected [YANG data](../opennv_rosetta/yang/opennv-iosxe-eogre.yang). These are service-provider tunnel fragments. They do not establish GENEVE termination, generic GRETAP interoperability, an access concentrator service or managed IOS XE eligibility.

The [Cisco IOS XE routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ir-eogre.html) describes a virtual MAC address, an IPv4 address learned via DHCP or supplied explicitly, a source address or interface, IPv4 or IPv6 transport, a GRE key and a single client VLAN. The [ASR 1000 service-provider example](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iwag/configuration/xe-16/IWAG_Config_Guide_BookMap/spwifi-eogre.html) gives a deployment context. Product, role and release still matter.

| Independent choice | Values covered |
|---|---|
| Transport | IPv4, IPv6 |
| Source | IPv4 or IPv6 address, Loopback, GigabitEthernet or TenGigabitEthernet |
| Client address | Explicit IPv4 address with dotted netmask, DHCP |
| Virtual MAC | Explicit locally administered unicast address, omitted |

The example VLAN and tunnel number sometimes coincide for readability. The model keeps them independent. The GRE key is a numeric identifier. A key alone provides no confidentiality. A valid fragment does not confirm the source exists, a lease can be acquired, or the router can forward the traffic.

## Replay the examples

```sh
python -m tools.replay_snippets --platform iosxe --feature 'GRE and IP tunnels'
```

The [device examples](../fixtures/research/iosxe.json) include all 16 combinations with their source interfaces, two Ethernet uplinks, the six-tunnel router and a router with both Ethernet and routed GRE. The Ethernet source examples are documentation-based. Check the port name and forwarding behavior on your release. Device checks flag missing or ambiguous address owners, shutdown sources, incompatible address families and overlapping tunnel settings.

Rosetta stores the Ethernet settings under `iosxe-eogre` and the client address on the interface. The separate [routed tunnel model](gre-tunnels.md) uses `ip-tunnel`. Export to standard OpenConfig or another OS stops if it would lose an Ethernet tunnel.

## Replay a single fragment

From a checkout with Rosetta installed, extract one example into a new directory. The two commands return the model and its canonical CLI.

```sh
work=$(mktemp -d)
python3 -c 'import json,sys;sys.stdout.write(json.load(open("fixtures/supplements/iosxe-eogre.json"))["cases"][0]["native"])' > "$work/tunnel.cfg"
rosetta parse-iosxe-eogre "$work/tunnel.cfg" > "$work/tunnel.json"
rosetta translate-iosxe-eogre "$work/tunnel.json" > "$work/roundtrip.cfg"
cmp "$work/tunnel.cfg" "$work/roundtrip.cfg"
```

The [parser](../opennv_rosetta/iosxe_eogre.py) requires one tunnel and explicit source, mode, key, VLAN and address assignment. The accepted subset uses tunnel IDs 1–65535, loopback IDs 0–65535, keys 1–4294967295 and VLAN IDs 1–4094. These bounds are offline assumptions. Verify target limits and reserved VLANs separately. The renderer orders source before mode and uses canonical names. Omission of the virtual MAC does not invent a default.

## Repeatable variation checks

Run `python -I tools/eogre_variants.py` with the installed wheel to generate independent configurations across every VLAN from 1 to 4094. The [generator](../tools/eogre_variants.py) varies the tunnel ID, key, address family and input spelling, then checks the expected model and canonical text. For each VLAN it also requires the parser to reject a second client VLAN, a routed GRE mode and a second tunnel header. These cases exercise the offline model and make no simultaneous tunnel capacity claim.

## Isolated image experiment

The [fixed plan](../lab/c8000v/eogre.psv) uses static and DHCP tunnel addresses, locally owned loopbacks and both transport families. [Serial tests](../tests/opennv/test_c8000v_eogre.py) bind six exact fragments to this plan. The [launcher](../lab/c8000v/README.md) requires a locally licensed disk. To schedule it alongside a SONiC test, preview the [parallel batch](../lab/README.md#parallel-lab-batches) with `python -m lab.batch --iosxe eogre --sonic-ospf-paths --plan`. Remove `--plan` to run the guests. The runner counts a setting as passed only when it appears under the right interface in both reads. To run the Catalyst test alone, use `bash lab/c8000v/run.sh eogre` with an empty external `ROSETTA_CACHE_DIR`.

The [selector](../lab/c8000v/run-c8000v-eogre.exp) requires an empty target baseline. It collects only command IDs, outcomes and two exact presence bits per entry. The [replay](../lab/c8000v/replay_eogre.py) identifies a tunnel as matched only if every chosen line appeared twice under the intended interface. Missing lines can reflect omitted defaults, normalization or a different implementation. Check the native readback before diagnosing rejection. The test has no DHCP server or remote tunnel endpoint.

In a suitable isolated topology, check the actual encapsulation and source, the remote lookup, key and VLAN separation, tagged frame size and delivery. Change one parameter on one peer at a time, verify the loss is confined to that client, then restore the original value and check recovery. Repeat after a reload on the exact planned release.

## Catalyst 8000V 17.18.05 observations

**All 37 selected settings matched in two reads on the [sixth trial](../fixtures/captures/iosxe/c8000v-eogre/trial-6/provenance.json).** The [observations](../fixtures/captures/iosxe/c8000v-eogre/trial-6/projection.txt) cover six tunnels and three loopbacks. The six trials used separate guests, one at a time. Each new guest started from the same disk image and used the same fixed plan.

The [first trial](../fixtures/captures/iosxe/c8000v-eogre/trial-1/provenance.json) returned an interface prompt for each of 37 commands. Thirty-two lines matched in both scans, including four underlay settings. On Tunnel125 the virtual MAC matched twice, while its five other settings appeared only in the second scan. The [selected readbacks](../fixtures/captures/iosxe/c8000v-eogre/trial-1/projection.txt) cannot distinguish a serial capture omission from changing device state. Retain this case as incomplete.

| Tunnel | Transport source | Client address | Virtual MAC | Matched twice in trial 1 | Matched twice in trial 6 |
|---|---|---|---|---:|---:|
| 120 | IPv4 literal | Static | Omitted | 5 of 5 | 5 of 5 |
| 125 | IPv4 Loopback2 | Static | Explicit | 1 of 6 | 6 of 6 |
| 126 | IPv4 Loopback2 | DHCP | Omitted | 5 of 5 | 5 of 5 |
| 128 | IPv6 literal | Static | Omitted | 5 of 5 | 5 of 5 |
| 133 | IPv6 Loopback2 | Static | Explicit | 6 of 6 | 6 of 6 |
| 135 | IPv6 Loopback2 | DHCP | Explicit | 6 of 6 | 6 of 6 |

In the [second trial](../fixtures/captures/iosxe/c8000v-eogre/trial-2/provenance.json), the reader rejected a malformed baseline before the underlay or tunnel plan started. Its [fixed stage code](../fixtures/captures/iosxe/c8000v-eogre/trial-2/stage.txt) preserves that failure. The [third trial](../fixtures/captures/iosxe/c8000v-eogre/trial-3/provenance.json) required a configuration byte count and stopped on unexpected text before the frame. Again the target plan did not start.

The [fourth trial](../fixtures/captures/iosxe/c8000v-eogre/trial-4/provenance.json) also stopped before the commands, this time with a [section-filtered query](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/fundamentals/command/Cisco_IOS_Configuration_Fundamentals_Command_Reference/show_through_show_fm_summary.html). The section reader requires both existing GigabitEthernet interfaces, plus all nine configured parent interfaces after applying the plan. The [fifth trial](../fixtures/captures/iosxe/c8000v-eogre/trial-5/provenance.json) processed 104 startup lines before its query and confirmed the baseline Ethernet ports. All 37 commands returned the expected prompt. Each of three filtered responses omitted at least one required parent header. No readback credit is assigned to those responses.

The sixth reader keeps the startup wait and returns to a full scan. It requires the fixed hostname, both pre-existing Ethernet ports and the configuration end marker. It also requires every target parent after applying the plan. It discards incomplete selections and starts a fresh read, with at most three attempts per step. It never combines lines from separate responses.

[Regression tests](../tests/opennv/test_c8000v_eogre_observations.py) reconstruct only the complete selections using fixed plan order. These are running-configuration checks on an autonomous virtual router. They do not qualify DHCP leases, throughput, persistence or a physical ASR.
