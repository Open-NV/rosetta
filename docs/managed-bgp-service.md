# cEdge service-VRF BGP redistribution

Rosetta represents IOS XE Catalyst SD-WAN service-side BGP using the existing `routing.bgp.vrf-afi-safi` list. This projection adds IPv4 service-VRF redistribution for connected, OMP, and static sources. Connected and static sources have independent optional route-map leaves. OMP retains its existing leaves. The feature is scoped to cEdge IPv4 service VPNs; autonomous IOS/XE and IPv6 families reject connected/static redistribution here.

```text
router bgp 64520
 address-family ipv4 unicast vrf 10
  redistribute connected route-map CONNECTED-TO-BGP
  redistribute omp route-map OMP-TO-BGP
  redistribute static route-map STATIC-TO-BGP
 exit-address-family
```

Cisco's IOS XE Catalyst SD-WAN qualified BGP command reference lists `omp`, `static`, and `connected` as redistribution sources and shows them under an IPv4 unicast VRF BGP address family. It separately qualifies `redistribute omp [route-map <name>]` beginning in 17.2.1r. Cisco's current CLI template guide includes connected and static redistribution with route-map examples, and current service-VRF HA guidance includes connected redistribution with route-map. Route-map names are checked against the route maps in the candidate using Rosetta's existing `bgp-route-map` reference check.

- [Cisco IOS XE Catalyst SD-WAN Qualified BGP Command Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html)
- [Cisco IOS XE Catalyst SD-WAN CLI templates](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/cc-device-mgmt/ctrl-comp-device-mgmt/cli-templates-for-cisco-ios-xe-catalyst-sd-wan-devices.html)
- [Cisco Configure the resilient data plane](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/high-availability/high-availability-guide/resilientdataplane/configure-the-resilient-data-plane.html)

The parser rejects duplicate source commands and rejects route-map-bearing connected/static forms outside the supported cEdge IPv4 service-VRF scope. A route-map field requires the matching source to be enabled. Other redistribution protocols and options, including NAT redistribution, remain outside this extension. Parse/render round trips and reference checks verify representation only; they do not establish Manager acceptance, device deployment, learned routes, or forwarding behavior.
