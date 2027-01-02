# Verify two VXLAN networks on one virtual switch

For BGP-learned MACs, see [the dynamic EVPN test](#learn-and-withdraw-mac-routes-over-bgp).

Use the [local cEOS setup](../README.md) with a licensed cEOSarm-lab 4.35.8M archive and Rosetta installed. Run either trial from the repository root. Each starts and removes one isolated guest. Both use the same three private Ethernet links inside the guest.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/eos/run.sh vxlan-traffic

export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/eos/run.sh vxlan-translated
```

The first trial uses [one remote switch address per VLAN](../../../examples/eos-vxlan-tenants.cfg). The second translates [static Nexus VXLAN settings](../../../examples/nxos-vxlan-static.cfg) to EOS, compares them to the [expected output](../../../examples/eos-vxlan-static.cfg) and verifies translation back to Nexus before adding local access ports, the uplink and IP routing.

Ethernet1 carries VXLAN. Ethernet2 and Ethernet3 carry untagged frames for VLANs 120 and 130. A Linux network namespace simulates the clients and remote tunnel endpoints. The MAC addresses are deliberately the same in both networks. Payload markers identify each expected delivery independently of the VLAN or tunnel header.

1. Send three broadcasts per client. Check the tunnel source, destination, VNI and exact frame for each copy.
2. Send three frames from each remote server. Check which access port receives them.
3. Send six probes on unmapped VNI 10140. Require zero delivered probes.
4. Reply from each client. In the second trial, the extra broadcast peer must receive no replies.

Each step waits two seconds for deliveries. An extra, duplicate, late, missing or misdirected test frame fails the run. The runner checks the same selected configuration again after traffic. Inspect `observed.cfg` and `exchange.json` under `$ROSETTA_CACHE_DIR/captures/<trial-name>/`. Keep full console logs private. See the [recorded results and limitations](../../../fixtures/captures/eos/vxlan-tenants/README.md).

## Learn and withdraw MAC routes over BGP

Use the same licensed image as above. Each command uses one fresh guest and removes it on exit.

```sh
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh evpn-traffic
ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh evpn-multiple
```

The [basic configuration](../../../examples/eos-evpn-tenants.cfg) imports and exports different targets on each VLAN. The [second configuration](../../../examples/eos-evpn-multiple.cfg) adds an import on VLAN 120 and an export on VLAN 130. Neither has static flood peers. Ethernet1 carries the BGP session and tunnels. The same two host MACs appear on both Ethernet2 and Ethernet3 access networks.

The [isolated peer](evpn_guest.py) negotiates L2VPN EVPN, sends MAC-only type 2 routes and verifies the switch's own advertisements. The [wire helper](evpn_wire.py) uses [multiprotocol BGP](https://www.rfc-editor.org/rfc/rfc4760.html), [EVPN MAC advertisements](https://www.rfc-editor.org/rfc/rfc7432.html#section-7.2), [VXLAN VNIs](https://www.rfc-editor.org/rfc/rfc8365.html) and the [encapsulation community](https://www.rfc-editor.org/rfc/rfc9012.html#section-4). Each round allows three seconds for updates before injecting frames and two seconds to collect the results. Compare [the recorded results](../../../fixtures/captures/eos/evpn-tenants/README.md) with the locally saved observed.cfg and exchange.json under the cache's captures directory. Keep the private session log outside the repository.
