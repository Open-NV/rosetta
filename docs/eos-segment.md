# EOS segment routing and local repair

Use the existing IS-IS process, interface and BGP objects alongside `eos-segment`. The EOS extensions keep per-family repair policy under the owning process and place bindings under the same interface and BGP headers as their base configuration.

## What the examples cover

- [Arista IS-IS](https://www.arista.com/en/um-eos/eos-is-is) describes prefix, proxy and node SIDs plus per-level TI-LFA controls. A complete IS-IS process still needs a NET and the applicable address family. Specify the MPLS label block separately where the image supports it.
- [Traffic management](https://www.arista.com/en/um-eos/eos-traffic-management) covers policy endpoints and colors, binding SIDs, path preferences and label stacks. A stack is ordered. Repeated label values at different depths survive translation, as do explicit weights.
- [SRv6](https://www.arista.com/en/um-eos/eos-segment-routing-over-ipv6-srv6) and [RSVP-TE](https://www.arista.com/en/um-eos/eos-rsvp-te-overview) underpin the local address and RSVP activation examples. The modeled controls cover a small part of each service.
- [Arista's virtual router guide](https://www.arista.com/assets/data/pdf/user-manual/CloudEOS_vEOS_Router_Config_Guide.pdf#page=106) and the local readback cover BGP link-state activation. The SR-TE peer examples include address-family selection. Peer activation requires a corresponding neighbor definition for reference checks.

## Isolated cEOSarm 4.35.8M trials

Run `bash lab/eos/run.sh campaign-segment` after following the [lab setup](../lab/README.md). The runner uses the third manifest. Each historical manifest and its allowlisted result remain available for regression testing.

| Trial | Matched | Observation |
| --- | --- | --- |
| [1](../fixtures/captures/eos/segment/trial-1.json) | 10/12 | The harness did not recognize the policy and link-state submode prompts. |
| [2](../fixtures/captures/eos/segment/trial-2.json) | 9/12 | The additional weighted policy exposed another prompt mismatch. |
| [3](../fixtures/captures/eos/segment/trial-3.json) | 12/12 | The runner recognized the observed prompts and matched the expected commands under their exact parents. |

The first two trials measure harness failures. The final [combined projection](../fixtures/captures/eos/segment/expected.json) records the agreed configuration and typed model. The two IPv4 policy paths and BGP families must remain independent when rendered together.

Single-node configuration readback leaves label allocation, path computation, BGP-LS export, RSVP reservations, SRv6 forwarding and failure recovery unverified. Review the image, ASIC, available label space, adjacency topology, MTU and repair behavior before any change. All examples use synthetic lab identifiers.
