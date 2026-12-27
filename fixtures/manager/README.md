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
