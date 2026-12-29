# Saved Manager preview checks

These are synthetic **response bodies** for the [Cisco Catalyst SD-WAN
Manager configuration group preview operation](https://developer.cisco.com/docs/sdwan/get-config-group-device-configuration-preview/).
The 26.1 operation is a POST to
`/dataservice/v1/config-group/{configGroupId}/device/{deviceId}/preview`.
The API specifies strings for `existingConfig` and `newConfig` and optional
`unsupportedParcels`. Its example also contains `unsupportedFeatureTypes`
and `iOSConfigDeployFailure`. The reader recognizes both variants. It rejects
other fields so a new controller diagnostic cannot pass unnoticed.

The candidate CLI comes from [managed XE research](../research/iosxe_sdwan.json).
[Regression tests](../../tests/opennv/test_manager.py) specify each outcome
independently. No controller, secrets, hardware or commercial image are
needed for these examples.

```sh
rosetta audit-preview fixtures/manager/service-vpn.json
rosetta audit-preview fixtures/manager/unsupported-parcel.json
```

The first command reports `different` and exits 0. The second reports an
unsupported parcel and exits 1. An invalid response envelope exits 2.
A change that removes an entire service VPN also reports `different`.
A successful offline check means only that both configurations can be
represented and there are no recognized Manager errors in the response.
It does not approve the change. An absent baseline is reported separately.
Unknown native statements and context-dependent stanzas require review.
Only counts, statuses and locations are returned. Keep real responses
private and outside the repository.

A release qualification still requires preview on the actual target,
inspection of variable expansion and ownership, independent review of
changes, a reversible attachment in an isolated fabric, and comparison
of the effective configuration and control/data-plane state after rollback.

## Ethernet WAN changes

Each pair uses the same synthetic device identity. These examples exercise the saved response reader and make no claim of a submitted template or device readback.

| Files | Expected offline outcome |
|---|---|
| [RIPv2 service VPN](rip-service-network.json) and [passive interface](rip-passive.json) | Different. Check selected VPN, interface ownership and received routes independently. |
| [Disable ICMP redirects](icmp-redirect-disable.json) and [omit the interface setting](icmp-redirect-omitted.json) | Different in each case. The address is unchanged. |
| [Disable IPv6 routing](ipv6-forwarding-disable.json) and [omit the global command](ipv6-forwarding-omitted.json) | Different. Omission alone cannot establish the effective default. |
| [Named BGP limit](bgp-named-limit.json) and [misplaced limit](bgp-named-limit-outside-af.json) | Different for the qualified address family, unsupported in global router mode. [Group membership](../../docs/managed-bgp-limits.md) remains unresolved. |
| [Add a uRPF line](urpf-cli-addon.json) and [omit a pre-existing line](urpf-cli-omitted.json) | Unsupported proposal and unsupported baseline respectively. [Controller delivery](../../docs/urpf.md#managed-cedge-boundary) is unverified in both cases. |
| [Add managed RIPng](ripng-partner.json) and [change its offset](ripng-offset.json) | Different in each case. The [qualified CLI](../../docs/rip.md) uses the instance name `sdwan`. Verify VPN definitions, Ethernet port membership and route policy separately. |
| [Invalid proposed name](ripng-invalid-instance.json) and [invalid existing name](ripng-invalid-existing.json) | Unsupported proposal and unsupported existing configuration respectively. The custom instance name remains available on autonomous XE. |
| [Omit VRF mode](ripng-missing-mode.json) | The preview lacks the explicit enablement required by Rosetta for service VPNs. |
| [Enable two IPv6 service VPNs](ripng-vpn-scope.json) | The whole input round-trips. The RIPng process depends on a separate global mode command so the per-stanza audit blocks automatic comparison. |
