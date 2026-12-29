# Autonomous IOS XE Ethernet over GRE

The [16 independent examples](../fixtures/supplements/iosxe-eogre.json) model an Ethernet payload inside GRE. Each row carries the native fragment and the expected [YANG data](../opennv_rosetta/yang/opennv-iosxe-eogre.yang). These are service-provider tunnel fragments. They do not establish GENEVE termination, generic GRETAP interoperability, an access concentrator service or managed IOS XE eligibility.

The [Cisco IOS XE routing guide](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-routing/b-ip-routing/m_ir-eogre.html) describes a virtual MAC address, an IPv4 address learned via DHCP or supplied explicitly, a source address or interface, IPv4 or IPv6 transport, a GRE key and a single client VLAN. The [ASR 1000 service-provider example](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iwag/configuration/xe-16/IWAG_Config_Guide_BookMap/spwifi-eogre.html) gives a deployment context. Product, role and release still matter.

| Independent choice | Values covered |
|---|---|
| Transport | IPv4, IPv6 |
| Source | Explicit address in the transport family, Loopback2 |
| Client address | Explicit IPv4 address with dotted netmask, DHCP |
| Virtual MAC | Explicit locally administered unicast address, omitted |

The example VLAN and tunnel number sometimes coincide for readability. The model keeps them independent. The GRE key is a numeric identifier. A key alone provides no confidentiality. A valid fragment does not confirm the source exists, a lease can be acquired, or the router can forward the traffic.

## Offline replay

From a checkout with Rosetta installed, extract one example into a new directory. The two commands return the model and its canonical CLI.

```sh
work=$(mktemp -d)
python3 -c 'import json,sys;sys.stdout.write(json.load(open("fixtures/supplements/iosxe-eogre.json"))["cases"][0]["native"])' > "$work/tunnel.cfg"
rosetta parse-iosxe-eogre "$work/tunnel.cfg" > "$work/tunnel.json"
rosetta translate-iosxe-eogre "$work/tunnel.json" > "$work/roundtrip.cfg"
cmp "$work/tunnel.cfg" "$work/roundtrip.cfg"
```

The [parser](../opennv_rosetta/iosxe_eogre.py) requires one tunnel and explicit source, mode, key, VLAN and address assignment. The accepted subset uses tunnel IDs 1–65535, loopback IDs 0–65535, keys 1–4294967295 and VLAN IDs 1–4094. These bounds are offline assumptions. Verify target limits and reserved VLANs separately. The renderer orders source before mode and uses canonical names. Omission of the virtual MAC does not invent a default. The ordinary device parser must reject this subset to prevent treating Ethernet encapsulation as routed GRE.

## Isolated image experiment

The [fixed plan](../lab/c8000v/eogre.psv) uses static and DHCP tunnel addresses, locally owned loopbacks and both transport families. [Serial tests](../tests/opennv/test_c8000v_eogre.py) bind six exact fragments to this plan. The [launcher](../lab/c8000v/README.md) requires a locally licensed disk and an isolated host with no other network OS guest. Build the modified runner before requesting `bash lab/c8000v/run.sh eogre`. Use an empty external `ROSETTA_CACHE_DIR` for each trial. A build or simulated console gives no image evidence.

The [selector](../lab/c8000v/run-c8000v-eogre.exp) requires an empty target baseline. It collects only command IDs, outcomes and two exact presence bits per entry. The [replay](../lab/c8000v/replay_eogre.py) identifies a tunnel as matched only if every chosen line appeared twice under the intended interface. Missing lines can reflect omitted defaults, normalization or a different implementation. Check the native readback before diagnosing rejection. The test has no DHCP server or remote tunnel endpoint.

In a suitable isolated topology, check the actual encapsulation and source, the remote lookup, key and VLAN separation, tagged frame size and delivery. Change one parameter on one peer at a time, verify the loss is confined to that client, then restore the original value and check recovery. Repeat after a reload on the exact planned release.
