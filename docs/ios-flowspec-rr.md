# Classic IOS FlowSpec route reflector

The classic `ios` projection covers only the IOS 15S BGP FlowSpec route-reflector form. Cisco's [IOS Release 15S configuration guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/configuration/15-s/irg-15-s-book/flowspec-route-reflection.pdf) states that IOS 15.5(S) supports FlowSpec only on a route reflector. It documents IPv4, IPv6, VPNv4 and VPNv6 FlowSpec AFs, neighbor activation, and `neighbor ... route-reflector-client`. This implementation intentionally models only IPv4/IPv6 iBGP client activation. It leaves out VPN families, match components, validation controls, actions, or eBGP clients.

The offline fixture uses this client configuration.

```text
router bgp 64512
 neighbor 192.0.2.2 remote-as 64512
 address-family ipv4 flowspec
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 route-reflector-client
 exit-address-family
```

The explicit same-AS check constrains this projection to iBGP. Each modeled client must have a BGP neighbor declaration, a matching local AS, and both activation and route-reflector-client settings inside the FlowSpec AF. The AF itself is retained as a global row. Round-trip checks cover IPv4 and IPv6. Incomplete AFs, eBGP peers, multicast peers, malformed extras, missing parent declarations and profile substitution are rejected.

The vectors are synthetic and have no device readback. Cisco instructs users to confirm platform and image support in Feature Navigator and release notes. IOS 15.5(S) alone does not imply every SKU supports the feature. A future qualification run should use a specifically supported classic IOS 15S router/image. No action-bearing or packet-filtering policy is included.

Focused offline tests:

```sh
PYTHONPATH="$PWD" ../../../.venv/bin/python -m pytest tests/opennv/test_ios_flowspec_rr.py
```
