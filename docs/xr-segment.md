# IOS XR segment routing

The `xr-segment` profile models a small IOS XR segment-routing subset. It covers IS-IS IPv4 and IPv6 SR-MPLS activation, one global SRGB, SRv6 locator name and prefix, named explicit MPLS label segment lists, and SR-TE policies with one explicit or dynamic candidate path. Dynamic paths can request PCEP. Policies may also carry one explicit MPLS binding SID.

Cisco documents binding SIDs and policy stitching in the [Cisco 8000 IOS XR 7.9.x segment-routing guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/79x/b-segment-routing-cg-cisco8000-79x.pdf#page=155). The native policy command is `binding-sid mpls <label>`. Cisco's examples allocate explicit policy binding SIDs from the SRLB and use a remote policy's binding SID as an MPLS segment in another policy's explicit path. The model checks the usable MPLS label range and rejects duplicate local binding SID values.

Other references cover IS-IS SR-MPLS activation in the [Cisco 8000 IS-IS guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-segment-routing-for-is-is-protocol.html), the [global-block chapter](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/25xx/configuration/guide/b-segment-routing-cg-cisco8000-25xx/configuring-sr-global-block-and-sr-local-block.html), SRv6 locator configuration in the [Cisco 8000 SRv6 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/SRv6/srv6-config-guide-cisco8000/enable-traffic-steering-with-srv6-locators/configure-srv6-locators.html), and policy structure in Cisco's [8000 SR-TE guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/segment-routing/711x/configuration/guide/b-segment-routing-cg-cisco8000-711x.pdf#page=170).

The projection checks canonical IP values, locator prefixes no longer than /64, SRGB bounds, unique policy identities and binding SIDs, unique segment-list names, and unique MPLS label indexes. SR-TE follows the nested `segment-routing` then `traffic-eng` hierarchy. Explicit candidates reference a named segment list whose entries are indexed MPLS labels. Binding SID labels must be between 16 and 1,048,575. IS-IS commands outside the modeled address-family activation remain owned by the existing IS-IS profile. The device check always reports that label allocation, forwarding resources, underlay reachability and policy behavior need review.

## Assumptions and limitations

The Cisco references span product families and releases. This is a portable subset, not a claim that every command is available on every XR platform. IS-IS topology, wide metrics, MPLS forwarding, SID advertisement, SRv6 behavior allocation, path computation, policy steering, affinity, bandwidth constraints, multiple candidate paths and RSVP-TE are not modeled. Dynamic paths may include the documented PCEP request, but PCE reachability, session setup and path installation are external. The schema detects duplicate binding SID values within one device but cannot prove the label is reserved in the SRLB or collision-free against device state that is not modeled.

Run focused checks with the repository virtual environment from this export.

```sh
PYTHONPATH=. PATH="$PWD/../../../.venv/bin:$PATH" python -m pytest tests/opennv/test_xr_segment.py
PYTHONPATH=. PATH="$PWD/../../../.venv/bin:$PATH" pyang -p opennv_rosetta/yang opennv_rosetta/yang/opennv-rosetta.yang
PYTHONPATH=. PATH="$PWD/../../../.venv/bin:$PATH" ruff check opennv_rosetta/xr_segment.py tests/opennv/test_xr_segment.py
```
