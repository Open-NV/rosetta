# EOS neighbor discovery, GRE, SNMP and standard IPv4 ACLs

Two fresh cEOSarm-lab 4.35.8M containers ran separately with one CPU and
Docker networking disabled. Each was removed after its trial. The archived
checks cover only selected lines in running configuration.

## Observations

The [interface and metadata plan](../lab/eos/campaign/access-edge-v1.json)
and [observed lines](../fixtures/captures/eos/access-edge/trial-1.json)
matched. EOS placed the IP address before other tunnel settings and
showed SNMP contact before location. The [regression test](../tests/opennv/test_eos_access_edge.py)
checks exact model equality for both reorderings and identical lines for
the timer.

| Case | Documented scope | Why it is bounded |
|---|---|---|
| `nd-timer-ethernet1` | EOS interface-level `ipv6 nd reachable-time` setting. | Does not configure an IPv6 address, RA interval, prefix, or peer. The case checks configuration retention only; it does not exercise ND. [Arista IPv6 manual](https://www.arista.com/en/um-eos/eos-ipv6). |
| `gre-tunnel-no-underlay` | EOS GRE tunnel interface mode, interface source, destination, and tunnel address. | Uses local Loopback10 and TEST-NET outer/inner addresses. No route to the remote endpoint, peer, or network attachment is configured. [Arista IPv4 manual](https://www.arista.com/en/um-eos/eos-ipv4). |
| `snmp-metadata-only` | SNMP location and contact metadata. | Omits community/user, host, trap, and notification settings. Arista’s EOS SNMP manual states agent operation is enabled by a community or user command; neither appears in this case. [Arista SNMP manual](https://www.arista.com/en/um-eos/eos-snmp). |

The [ACL plan](../lab/eos/campaign/standard-acl-v1.json) and its
[readback](../fixtures/captures/eos/standard-acl/trial-1.json)
match exactly. The list permits a documentation subnet and explicitly
denies other sources. It has no bindings. The runner requires the exact
`config-std-acl-EOS-PLAN-STD-ACL` prompt, following the
[Arista ACL guide](https://www.arista.com/en/um-eos/eos-acls-and-route-maps).
No packet filtering, counters or TCAM programming were tested.

## Reproduction

Prepare the image using the [cEOS lab guide](../lab/eos/README.md).
Run each command separately from the repository root and confirm the
owned guest has been removed before continuing.

```sh
bash lab/eos/run.sh campaign-access-edge
bash lab/eos/run.sh campaign-standard-acl
```

## Other feature prerequisites

| Requested area | Reason for omission |
|---|---|
| L3VPN | EOS BGP/MPLS L3VPN requires the multi-agent routing model and operational MPLS/underlay pieces for a complete service. A noninteractive case needs the runner to support the exact BGP VRF prompt and a complete safe route-target projection. This campaign does not claim L3VPN from a bare VRF/RD fragment. [Arista BGP/MPLS L3VPN guide](https://www.arista.com/en/um-eos/eos-bgpmpls-l3-vpn). |
| AAA method lists | Even a named method list changes authentication or authorization behavior. No AAA command is sent. |
| EOS extensions | EOS extension installation/execution can load user-supplied code. This is outside a configuration-only campaign. |
| Banners | EOS enters an interactive text-entry flow ending at `EOF`; the fixed runner does not model a banner-entry prompt. A banner also affects login/MOTD presentation, so it is unnecessary for the safe virtual feature objective. [Arista display attributes](https://www.arista.com/en/um-eos/eos-managing-display-attributes). |
| File services | EOS NFS mappings can cause remote filesystem access. No mount or remote file service is needed for configuration-only evidence. |
| Telemetry | Streaming telemetry or management APIs would introduce a listener or exporter. No service or listener is started. Local buffered syslog is not relabeled as telemetry. |
