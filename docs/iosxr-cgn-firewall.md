# IOS XR firewall checks for NAT44 on the ASR 9000

Rosetta can read and recreate two settings that protect traffic passing through carrier-grade NAT (CGN). Each setting belongs to one inside VRF. **These examples have passed offline checks only.** We need an ASR 9000 with a supported Virtualized Services Module (VSM) to confirm how the router handles traffic.

## What the commands mean

```text
service cgn LAB-CGN
 service-type nat44 LAB-NAT
  inside-vrf LAB-IN
   filter-policy
   firewall protocol tcp
    sequence-check 10
```

- [TCP sequence checking](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=30) compares an incoming TCP segment with the sequence numbers tracked for the session. [Cisco's procedure](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=54) shows a window of `10` and gives a range from `0` through `1073725440`. Rosetta preserves [the command without a number](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=132) separately from an explicit zero.
- [Return filtering](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=56) checks the remote address and port. Adding `ignore-port` allows the remote port to change. Rosetta flags this difference for review.

The example assumes the service, routing and address pool already exist. Rosetta reports a missing mapping when the fragment omits it. If a mapping is supplied, it must include both the outside VRF and pool. An optional `outsideServiceApp` belongs to that mapping. The [combined example](../fixtures/hardware/iosxr.json) draws on [Cisco's service mappings](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=133) and separate firewall examples. Its behavior on a device remains unverified.

## What Rosetta saves

The example produces this entry under `nat44 / cgn-service / vrf-map` in the [OpenNV model](../opennv_rosetta/yang/opennv-rosetta.yang).

```json
{
  "inside-vrf": "LAB-IN",
  "filter-policy": "address-and-port",
  "tcp-sequence-check": { "difference-window": 10 }
}
```

An empty `tcp-sequence-check` object means the bare command was present. Omission leaves that setting unspecified. Rosetta only emits these settings for IOS XR. The examples cover NAT44 sessions only. General zone policies, [traffic to local applications](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/app-hosting/b-application-hosting-configuration-guide-asr9000/access-the-networking-stack.html) and other service modules need separate checks.

## How to help verify the examples

1. On an isolated lab system, confirm the IOS XR release, VSM support, service application, inside and outside VRFs, pool and return routes. Keep a copy of the lab baseline.
2. Try the [six cases](../fixtures/hardware/iosxr.json) individually. Compare the committed configuration with the example, especially the bare, zero and maximum windows. The boundary values are test inputs.
3. Use a controlled Ethernet session in each VRF. Compare delivery with the translation entries and [NAT44 counters](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/cgnat/configuration/guide/b-cgnat-cg-asr9k-26xx.pdf#page=30). Check replies from the original endpoint and from a different port on the same host. Confirm the results stay separate across VRFs. Restore the baseline after each case.
4. [Contribute a sanitized example](../CONTRIBUTING.md#share-a-production-example) with the model, module, release, expected behavior and result. Keep captures and full device configurations private.
